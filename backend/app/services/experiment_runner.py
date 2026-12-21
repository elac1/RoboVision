from __future__ import annotations

import logging
import threading
from datetime import datetime

from sqlalchemy import delete, insert, update

from app.core.config import settings
from app.core.database import SessionLocal
from app.models import Dataset, DetectionResult, Experiment
from app.services.storage import resolve_stored_path
from app.services.vision import process_video

logger = logging.getLogger(__name__)


def _safe_unlink(path: str | None) -> None:
    if not path:
        return
    try:
        resolve_stored_path(path).unlink(missing_ok=True)
    except (OSError, ValueError):
        logger.warning("Could not remove stale result file %s", path)


def run_experiment(experiment_id: int) -> None:
    """Process one claimed experiment (status should already be 'running')."""
    output_relative = f"results/experiment_{experiment_id}.mp4"
    thumbnail_relative = f"results/experiment_{experiment_id}.jpg"
    output_path = resolve_stored_path(output_relative)
    thumbnail_path = resolve_stored_path(thumbnail_relative)

    with SessionLocal() as db:
        experiment = db.get(Experiment, experiment_id)
        if experiment is None:
            return
        dataset = db.get(Dataset, experiment.dataset_id)
        if dataset is None:
            experiment.status = "failed"
            experiment.error_message = "关联的数据集不存在"
            experiment.completed_at = datetime.now()
            db.commit()
            return

        for old_path in (experiment.result_video_path, experiment.thumbnail_path):
            _safe_unlink(old_path)
        output_path.unlink(missing_ok=True)
        thumbnail_path.unlink(missing_ok=True)

        experiment.status = "running"
        experiment.started_at = experiment.started_at or datetime.now()
        experiment.completed_at = None
        experiment.processed_frames = 0
        experiment.detection_count = 0
        experiment.track_count = 0
        experiment.elapsed_ms = 0
        experiment.error_message = None
        experiment.result_video_path = None
        experiment.thumbnail_path = None
        experiment.summary = None
        db.commit()

        def on_progress(processed_frames: int, detections: int, tracks: int) -> None:
            experiment.processed_frames = processed_frames
            experiment.detection_count = detections
            experiment.track_count = tracks
            db.commit()

        try:
            input_path = resolve_stored_path(dataset.file_path)
            result = process_video(
                input_path=input_path,
                output_path=output_path,
                thumbnail_path=thumbnail_path,
                algorithm=experiment.algorithm,
                confidence=experiment.confidence,
                iou=experiment.iou,
                max_frames=experiment.max_frames,
                model_path=settings.resolved_model_path,
                progress_callback=on_progress,
            )

            detections = result.pop("detections", [])
            now = datetime.now()

            db.execute(
                delete(DetectionResult).where(
                    DetectionResult.experiment_id == experiment_id
                )
            )
            if detections:
                db.execute(
                    insert(DetectionResult),
                    [
                        {
                            "experiment_id": experiment_id,
                            "created_at": now,
                            **detection,
                        }
                        for detection in detections
                    ],
                )

            experiment.total_frames = int(result["total_frames"])
            experiment.processed_frames = int(result["processed_frames"])
            experiment.detection_count = int(result["detection_count"])
            experiment.track_count = int(result["track_count"])
            experiment.elapsed_ms = int(result["elapsed_ms"])
            experiment.summary = result
            experiment.result_video_path = output_relative
            experiment.thumbnail_path = thumbnail_relative
            experiment.status = "completed"
            experiment.completed_at = now
            experiment.error_message = None
            db.commit()
        except Exception as exc:
            logger.exception("Experiment %s failed", experiment_id)
            db.rollback()
            output_path.unlink(missing_ok=True)
            thumbnail_path.unlink(missing_ok=True)
            experiment = db.get(Experiment, experiment_id)
            if experiment is None:
                return
            experiment.status = "failed"
            experiment.error_message = str(exc)[:1000] or "实验处理失败"
            experiment.completed_at = datetime.now()
            experiment.result_video_path = None
            experiment.thumbnail_path = None
            db.commit()


def _run_safely(experiment_id: int) -> None:
    try:
        run_experiment(experiment_id)
    except Exception as exc:  # last-resort protection for the worker thread
        logger.exception("Unhandled runner error for experiment %s", experiment_id)
        with SessionLocal() as db:
            experiment = db.get(Experiment, experiment_id)
            if experiment is not None:
                experiment.status = "failed"
                experiment.error_message = f"实验任务异常：{exc}"[:1000]
                experiment.completed_at = datetime.now()
                db.commit()


def start_experiment_thread(experiment_id: int) -> threading.Thread:
    thread = threading.Thread(
        target=_run_safely,
        args=(experiment_id,),
        name=f"experiment-{experiment_id}",
        daemon=True,
    )
    thread.start()
    return thread


def mark_interrupted_experiments() -> int:
    """Fail experiments left in running state after a server restart."""
    with SessionLocal() as db:
        result = db.execute(
            update(Experiment)
            .where(Experiment.status == "running")
            .values(
                status="failed",
                error_message="服务重启，实验任务已中断，请重新运行",
                completed_at=datetime.now(),
            )
        )
        db.commit()
        return int(result.rowcount or 0)
