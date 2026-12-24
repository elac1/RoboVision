from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api import auth, dashboard, datasets, experiments, users, vision
from app.core.config import settings
from app.core.database import get_db

router = APIRouter()


@router.get("/config", tags=["系统"])
def public_config() -> dict:
    return {
        "app_name": settings.app_name,
        "app_version": settings.app_version,
        "max_process_frames": settings.max_process_frames,
        "max_upload_mb": settings.max_upload_mb,
        "allowed_video_extensions": sorted(settings.allowed_extensions),
    }


@router.get("/health", tags=["系统"])
def health(db: Session = Depends(get_db)) -> dict:
    db.execute(text("SELECT 1"))
    return {
        "status": "ok",
        "name": settings.app_name,
        "version": settings.app_version,
        "database": "ok",
    }


router.include_router(auth.router)
router.include_router(datasets.router)
router.include_router(experiments.router)
router.include_router(users.router)
router.include_router(dashboard.router)
router.include_router(vision.router)
