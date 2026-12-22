from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import FileResponse
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user, get_media_user
from app.core.config import settings
from app.core.database import get_db
from app.models import Dataset, DetectionResult, Experiment, User
from app.schemas.experiment import (
    CountItem,
    DetectionOut,
    DetectionPage,
    ExperimentCreate,
    ExperimentOut,
    ExperimentPage,
    ExperimentStats,
    ExperimentUpdate,
    FrameCountItem,
)
from app.services.experiment_runner import start_experiment_thread
from app.services.serializers import serialize_experiment
from app.services.storage import resolve_stored_path

router = APIRouter(prefix="/experiments", tags=["实验"])

ALLOWED_STATUSES = {"pending", "running", "completed", "failed"}
ALLOWED_ALGORITHMS = {"yolo", "yolo_bytetrack"}


def _experiment_query():
    return select(Experiment).options(
        selectinload(Experiment.dataset),
        selectinload(Experiment.creator),
    )


def _get_experiment_or_404(db: Session, experiment_id: int) -> Experiment:
    experiment = db.scalar(
        _experiment_query().where(Experiment.id == experiment_id)
    )
    if experiment is None:
        raise HTTPException(status_code=404, detail="实验不存在")
    return experiment


def _check_owner_or_admin(experiment: Experiment, user: User) -> None:
    if experiment.created_by != user.id and user.role != "admin":
        raise HTTPException(status_code=403, detail="只能操作自己创建的实验")


def _remove_result_files(experiment_id: int) -> None:
    for relative in (
        f"results/experiment_{experiment_id}.mp4",
        f"results/experiment_{experiment_id}.jpg",
    ):
        try:
            resolve_stored_path(relative).unlink(missing_ok=True)
        except (OSError, ValueError):
            pass


@router.post("", response_model=ExperimentOut, status_code=status.HTTP_201_CREATED)
def create_experiment(
    payload: ExperimentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExperimentOut:
    dataset = db.get(Dataset, payload.dataset_id)
    if dataset is None:
        raise HTTPException(status_code=404, detail="数据集不存在")

    experiment = Experiment(
        name=payload.name,
        note=(payload.note or "").strip() or None,
        dataset_id=payload.dataset_id,
        algorithm=payload.algorithm,
        confidence=payload.confidence,
        iou=payload.iou,
        max_frames=payload.max_frames,
        model_name=settings.resolved_model_path.name,
        created_by=current_user.id,
    )
    db.add(experiment)
    db.commit()
    db.refresh(experiment)
    return serialize_experiment(_get_experiment_or_404(db, experiment.id))


@router.get("", response_model=ExperimentPage)
def list_experiments(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    keyword: str | None = Query(default=None, max_length=100),
    status_filter: str | None = Query(default=None, alias="status"),
    algorithm: str | None = Query(default=None),
    dataset_id: int | None = Query(default=None, ge=1),
    mine: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExperimentPage:
    if status_filter is not None and status_filter not in ALLOWED_STATUSES:
        raise HTTPException(status_code=422, detail="无效的实验状态")
    if algorithm is not None and algorithm not in ALLOWED_ALGORITHMS:
        raise HTTPException(status_code=422, detail="无效的算法")

    conditions = []
    keyword = (keyword or "").strip()
    if keyword:
        conditions.append(Experiment.name.ilike(f"%{keyword}%"))
    if status_filter:
        conditions.append(Experiment.status == status_filter)
    if algorithm:
        conditions.append(Experiment.algorithm == algorithm)
    if dataset_id:
        conditions.append(Experiment.dataset_id == dataset_id)
    if mine:
        conditions.append(Experiment.created_by == current_user.id)

    total = int(
        db.scalar(
            select(func.count(Experiment.id)).where(*conditions)
        )
        or 0
    )
    experiments = db.scalars(
        _experiment_query()
        .where(*conditions)
        .order_by(Experiment.created_at.desc(), Experiment.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return ExperimentPage(
        items=[serialize_experiment(experiment) for experiment in experiments],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{experiment_id}", response_model=ExperimentOut)
def get_experiment(
    experiment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExperimentOut:
    return serialize_experiment(_get_experiment_or_404(db, experiment_id))


@router.patch("/{experiment_id}", response_model=ExperimentOut)
def update_experiment(
    experiment_id: int,
    payload: ExperimentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExperimentOut:
    experiment = _get_experiment_or_404(db, experiment_id)
    _check_owner_or_admin(experiment, current_user)
    if "name" in payload.model_fields_set and payload.name is not None:
        experiment.name = payload.name
    if "note" in payload.model_fields_set:
        experiment.note = (payload.note or "").strip() or None
    db.commit()
    db.refresh(experiment)
    return serialize_experiment(_get_experiment_or_404(db, experiment.id))


@router.delete("/{experiment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_experiment(
    experiment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    experiment = _get_experiment_or_404(db, experiment_id)
    _check_owner_or_admin(experiment, current_user)
    if experiment.status == "running":
        raise HTTPException(status_code=409, detail="实验正在运行，暂不能删除")

    # Re-check the status in the DELETE statement itself.  A separate read
    # followed by db.delete() can race with /run: the worker may claim the row
    # after the read and continue writing result files after this request.
    db.execute(
        delete(DetectionResult).where(
            DetectionResult.experiment_id == experiment_id
        )
    )
    deleted = db.execute(
        delete(Experiment).where(
            Experiment.id == experiment_id,
            Experiment.status != "running",
        )
    )
    if deleted.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="实验正在运行，暂不能删除")
    db.commit()
    _remove_result_files(experiment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{experiment_id}/run", response_model=ExperimentOut)
def run_experiment(
    experiment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExperimentOut:
    experiment = _get_experiment_or_404(db, experiment_id)
    _check_owner_or_admin(experiment, current_user)
    if experiment.status not in {"pending", "failed"}:
        raise HTTPException(
            status_code=409,
            detail="实验正在运行或已完成，不能重复执行",
        )

    now = datetime.now()
    claim = db.execute(
        update(Experiment)
        .where(
            Experiment.id == experiment_id,
            Experiment.status.in_(("pending", "failed")),
        )
        .values(
            status="running",
            started_at=now,
            completed_at=None,
            processed_frames=0,
            detection_count=0,
            track_count=0,
            elapsed_ms=0,
            summary=None,
            result_video_path=None,
            thumbnail_path=None,
            error_message=None,
            model_name=settings.resolved_model_path.name,
        )
    )
    if claim.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="实验正在运行或已完成，不能重复执行",
        )
    db.execute(
        delete(DetectionResult).where(
            DetectionResult.experiment_id == experiment_id
        )
    )
    db.commit()
    _remove_result_files(experiment_id)
    db.refresh(experiment)
    response = serialize_experiment(_get_experiment_or_404(db, experiment_id))

    try:
        start_experiment_thread(experiment_id)
    except Exception as exc:
        experiment = db.get(Experiment, experiment_id)
        if experiment is not None:
            experiment.status = "failed"
            experiment.error_message = f"任务线程启动失败：{exc}"[:1000]
            experiment.completed_at = datetime.now()
            db.commit()
        raise HTTPException(
            status_code=500,
            detail="实验任务线程启动失败",
        ) from exc
    return response


@router.get("/{experiment_id}/result-video")
def get_result_video(
    experiment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_media_user),
) -> FileResponse:
    experiment = _get_experiment_or_404(db, experiment_id)
    if not experiment.result_video_path:
        raise HTTPException(status_code=404, detail="实验结果视频不存在")
    try:
        file_path = resolve_stored_path(experiment.result_video_path)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="实验结果视频文件不存在")
    return FileResponse(
        file_path,
        media_type="video/mp4",
        headers={"Cache-Control": "no-store"},
    )


@router.get("/{experiment_id}/thumbnail")
def get_thumbnail(
    experiment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_media_user),
) -> FileResponse:
    experiment = _get_experiment_or_404(db, experiment_id)
    if not experiment.thumbnail_path:
        raise HTTPException(status_code=404, detail="实验缩略图不存在")
    try:
        file_path = resolve_stored_path(experiment.thumbnail_path)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="实验缩略图文件不存在")
    return FileResponse(
        file_path,
        media_type="image/jpeg",
        headers={"Cache-Control": "no-store"},
    )


@router.get("/{experiment_id}/detections", response_model=DetectionPage)
def list_detections(
    experiment_id: int,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    class_name: str | None = Query(default=None, max_length=80),
    tracked: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DetectionPage:
    _get_experiment_or_404(db, experiment_id)
    conditions = [DetectionResult.experiment_id == experiment_id]
    if class_name:
        conditions.append(DetectionResult.class_name == class_name)
    if tracked is True:
        conditions.append(DetectionResult.track_id.isnot(None))
    elif tracked is False:
        conditions.append(DetectionResult.track_id.is_(None))

    total = int(
        db.scalar(
            select(func.count(DetectionResult.id)).where(*conditions)
        )
        or 0
    )
    detections = db.scalars(
        select(DetectionResult)
        .where(*conditions)
        .order_by(DetectionResult.frame_index, DetectionResult.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return DetectionPage(
        items=[DetectionOut.model_validate(item) for item in detections],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{experiment_id}/stats", response_model=ExperimentStats)
def get_experiment_stats(
    experiment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExperimentStats:
    _get_experiment_or_404(db, experiment_id)
    base_condition = DetectionResult.experiment_id == experiment_id

    total_detections = int(
        db.scalar(
            select(func.count(DetectionResult.id)).where(base_condition)
        )
        or 0
    )
    tracked_detections = int(
        db.scalar(
            select(func.count(DetectionResult.id)).where(
                base_condition,
                DetectionResult.track_id.isnot(None),
            )
        )
        or 0
    )
    unique_tracks = int(
        db.scalar(
            select(func.count(func.distinct(DetectionResult.track_id))).where(
                base_condition,
                DetectionResult.track_id.isnot(None),
            )
        )
        or 0
    )
    class_rows = db.execute(
        select(DetectionResult.class_name, func.count(DetectionResult.id))
        .where(base_condition)
        .group_by(DetectionResult.class_name)
        .order_by(func.count(DetectionResult.id).desc(), DetectionResult.class_name)
    ).all()
    frame_rows = db.execute(
        select(DetectionResult.frame_index, func.count(DetectionResult.id))
        .where(base_condition)
        .group_by(DetectionResult.frame_index)
        .order_by(DetectionResult.frame_index)
    ).all()

    return ExperimentStats(
        experiment_id=experiment_id,
        total_detections=total_detections,
        tracked_detections=tracked_detections,
        unique_tracks=unique_tracks,
        class_count=len(class_rows),
        classes=[CountItem(name=name, count=int(count)) for name, count in class_rows],
        frames=[
            FrameCountItem(frame_index=int(frame), count=int(count))
            for frame, count in frame_rows
        ],
    )
