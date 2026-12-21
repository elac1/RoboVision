from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api import auth, dashboard, datasets, experiments, users
from app.core.config import settings
from app.core.database import get_db

router = APIRouter()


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

