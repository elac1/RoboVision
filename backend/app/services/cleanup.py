from __future__ import annotations

import logging

from sqlalchemy import select

from app.core.config import settings
from app.core.database import SessionLocal
from app.models import Experiment

logger = logging.getLogger(__name__)


def cleanup_orphan_result_files() -> int:
    """Remove files in the result directory that no experiment references."""
    result_dir = settings.result_dir.resolve()
    if not result_dir.is_dir():
        return 0

    with SessionLocal() as db:
        rows = db.execute(
            select(Experiment.result_video_path, Experiment.thumbnail_path)
        ).all()
    referenced = {
        path
        for row in rows
        for path in row
        if path
    }

    storage_root = settings.storage_path.resolve()
    removed = 0
    for file_path in result_dir.iterdir():
        if not file_path.is_file():
            continue
        try:
            relative = file_path.resolve().relative_to(storage_root).as_posix()
        except ValueError:
            logger.warning("跳过存储目录之外的残留文件：%s", file_path)
            continue
        if relative in referenced:
            continue
        try:
            file_path.unlink(missing_ok=True)
            removed += 1
        except OSError:
            logger.warning("无法删除孤儿结果文件：%s", file_path, exc_info=True)
    return removed
