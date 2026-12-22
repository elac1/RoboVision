from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user, get_media_user
from app.core.config import settings
from app.core.database import get_db
from app.models import Dataset, Experiment, User
from app.schemas.dataset import DatasetOut, DatasetPage, DatasetUpdate
from app.services.serializers import serialize_dataset
from app.services.storage import (
    UploadTooLargeError,
    relative_to_storage,
    resolve_stored_path,
    safe_extension,
    save_upload,
)
from app.services.video_io import ensure_browser_preview, mime_type_for, probe_video

router = APIRouter(prefix="/datasets", tags=["数据集"])


def _dataset_query():
    return select(Dataset).options(
        selectinload(Dataset.uploader),
        selectinload(Dataset.experiments),
    )


def _get_dataset_or_404(db: Session, dataset_id: int) -> Dataset:
    dataset = db.scalar(_dataset_query().where(Dataset.id == dataset_id))
    if dataset is None:
        raise HTTPException(status_code=404, detail="数据集不存在")
    return dataset


def _check_owner_or_admin(dataset: Dataset, user: User) -> None:
    if dataset.uploaded_by != user.id and user.role != "admin":
        raise HTTPException(status_code=403, detail="只能操作自己上传的数据集")


def _preview_path_for(dataset: Dataset) -> Path:
    """Browser-preview cache location for a dataset's uploaded file."""
    return settings.preview_dir / f"{Path(dataset.file_path).stem}.preview.mp4"


@router.get("", response_model=DatasetPage)
def list_datasets(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    keyword: str | None = Query(default=None, max_length=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DatasetPage:
    conditions = []
    keyword = (keyword or "").strip()
    if keyword:
        pattern = f"%{keyword}%"
        conditions.append(
            or_(
                Dataset.name.ilike(pattern),
                Dataset.original_filename.ilike(pattern),
            )
        )

    total = int(
        db.scalar(select(func.count(Dataset.id)).where(*conditions)) or 0
    )
    datasets = db.scalars(
        _dataset_query()
        .where(*conditions)
        .order_by(Dataset.created_at.desc(), Dataset.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return DatasetPage(
        items=[serialize_dataset(dataset) for dataset in datasets],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=DatasetOut, status_code=status.HTTP_201_CREATED)
async def create_dataset(
    file: UploadFile = File(...),
    name: str = Form(...),
    description: str | None = Form(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DatasetOut:
    clean_name = name.strip()
    if not clean_name:
        raise HTTPException(status_code=422, detail="数据集名称不能为空")
    if len(clean_name) > 120:
        raise HTTPException(status_code=422, detail="数据集名称不能超过 120 个字符")
    clean_description = description.strip() if description else None
    if clean_description and len(clean_description) > 500:
        raise HTTPException(status_code=422, detail="描述不能超过 500 个字符")

    try:
        extension = safe_extension(file.filename or "", settings.allowed_extensions)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    destination = settings.upload_dir / f"{uuid4().hex}{extension}"
    max_bytes = settings.max_upload_mb * 1024 * 1024
    try:
        file_size = await save_upload(file, destination, max_bytes)
    except UploadTooLargeError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        metadata = probe_video(destination)
        if metadata["width"] <= 0 or metadata["height"] <= 0:
            raise ValueError("无法识别视频分辨率")
        if metadata["frame_count"] <= 0:
            raise ValueError("视频中没有可读取的帧")
    except Exception as exc:
        destination.unlink(missing_ok=True)
        raise HTTPException(
            status_code=400,
            detail=f"无法解析视频文件：{exc}",
        ) from exc

    dataset = Dataset(
        name=clean_name,
        description=clean_description,
        original_filename=file.filename or destination.name,
        file_path=relative_to_storage(destination),
        mime_type=mime_type_for(destination),
        file_size=file_size,
        frame_count=int(metadata["frame_count"]),
        duration_ms=int(metadata["duration_ms"]),
        width=int(metadata["width"]),
        height=int(metadata["height"]),
        uploaded_by=current_user.id,
    )
    db.add(dataset)
    try:
        db.commit()
    except Exception:
        db.rollback()
        destination.unlink(missing_ok=True)
        raise
    db.refresh(dataset)
    return serialize_dataset(_get_dataset_or_404(db, dataset.id))


@router.get("/{dataset_id}", response_model=DatasetOut)
def get_dataset(
    dataset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DatasetOut:
    return serialize_dataset(_get_dataset_or_404(db, dataset_id))


@router.patch("/{dataset_id}", response_model=DatasetOut)
def update_dataset(
    dataset_id: int,
    payload: DatasetUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DatasetOut:
    dataset = _get_dataset_or_404(db, dataset_id)
    _check_owner_or_admin(dataset, current_user)
    if "name" in payload.model_fields_set:
        dataset.name = payload.name or dataset.name
    if "description" in payload.model_fields_set:
        dataset.description = payload.description or None
    db.commit()
    db.refresh(dataset)
    return serialize_dataset(_get_dataset_or_404(db, dataset.id))


@router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dataset(
    dataset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    dataset = _get_dataset_or_404(db, dataset_id)
    _check_owner_or_admin(dataset, current_user)
    experiment_count = int(
        db.scalar(
            select(func.count(Experiment.id)).where(
                Experiment.dataset_id == dataset_id
            )
        )
        or 0
    )
    if experiment_count > 0:
        raise HTTPException(
            status_code=409,
            detail="该数据集仍有关联实验，请先删除相关实验",
        )
    try:
        file_path = resolve_stored_path(dataset.file_path)
    except ValueError as exc:
        # Do not turn a corrupt path in an otherwise removable database row
        # into an unhandled 500 response.  Keep the metadata deletion safe;
        # there is no trusted filesystem path to remove in this case.
        file_path = None
    preview_path = _preview_path_for(dataset)
    db.delete(dataset)
    db.commit()
    if file_path is not None:
        file_path.unlink(missing_ok=True)
    preview_path.unlink(missing_ok=True)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{dataset_id}/video")
def get_dataset_video(
    dataset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_media_user),
) -> FileResponse:
    dataset = _get_dataset_or_404(db, dataset_id)
    try:
        file_path = resolve_stored_path(dataset.file_path)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="视频文件不存在")
    preview_path = _preview_path_for(dataset)
    served_path = ensure_browser_preview(file_path, preview_path)
    return FileResponse(
        served_path,
        media_type=(
            "video/mp4"
            if served_path == preview_path
            else (dataset.mime_type or "application/octet-stream")
        ),
        headers={"Cache-Control": "no-store"},
    )
