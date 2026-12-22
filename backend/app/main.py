import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import router as api_router
from app.core.config import settings
from app.services.cleanup import cleanup_orphan_result_files
from app.services.experiment_runner import mark_interrupted_experiments

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.ensure_directories()
    try:
        interrupted = mark_interrupted_experiments()
        if interrupted:
            logger.warning("Marked %s interrupted experiment(s) as failed", interrupted)
    except Exception:
        logger.exception("Could not check interrupted experiments at startup")
    try:
        removed = cleanup_orphan_result_files()
        if removed:
            logger.info("Removed %s orphan result file(s)", removed)
    except Exception:
        logger.exception("Could not clean orphan result files at startup")
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="RoboVision：面向机器人应用的视觉感知与目标跟踪实验平台",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api")


@app.get("/", tags=["系统"])
def root() -> dict:
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "api": "/api",
    }
