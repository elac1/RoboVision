from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_current_user
from app.core.config import settings
from app.models import User
from app.services.vision import VisionError, detect_frame

router = APIRouter(prefix="/vision", tags=["实时视觉"])

MAX_FRAME_BYTES = 10 * 1024 * 1024


@router.post("/detect-frame", summary="对单张实时帧执行 YOLO 检测")
async def detect_live_frame(
    image: UploadFile = File(...),
    confidence: float = Form(0.25, ge=0.01, le=0.99),
    iou: float = Form(0.45, ge=0.05, le=0.95),
    _current_user: User = Depends(get_current_user),
) -> dict:
    """Run one YOLO inference without saving the frame or creating a record."""

    content_type = (image.content_type or "").lower()
    if content_type and not content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="仅支持上传图片帧")

    image_bytes = await image.read(MAX_FRAME_BYTES + 1)
    if not image_bytes:
        raise HTTPException(status_code=400, detail="图片内容为空")
    if len(image_bytes) > MAX_FRAME_BYTES:
        raise HTTPException(status_code=413, detail="单帧图片不能超过 10 MB")

    try:
        return await run_in_threadpool(
            detect_frame,
            image_bytes,
            confidence,
            iou,
            settings.resolved_model_path,
        )
    except VisionError as exc:
        message = str(exc)
        unavailable = any(
            token in message
            for token in (
                "模型文件不存在",
                "无法加载 YOLO",
                "加载 YOLO 模型失败",
            )
        )
        raise HTTPException(
            status_code=(
                status.HTTP_503_SERVICE_UNAVAILABLE
                if unavailable
                else status.HTTP_400_BAD_REQUEST
            ),
            detail=message,
        ) from exc
