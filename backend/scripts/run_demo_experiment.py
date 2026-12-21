#!/usr/bin/env python3
"""Create and run one showcase experiment on the bundled sample video (idempotent)."""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import select  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.database import SessionLocal  # noqa: E402
from app.models import Dataset, Experiment, User  # noqa: E402
from app.services.experiment_runner import run_experiment  # noqa: E402

DEMO_EXPERIMENT_NAME = "示例实验：行人检测与跟踪"
DEMO_DATASET_NAME = "示例视频：行人检测"


def main() -> None:
    settings.ensure_directories()
    if not settings.resolved_model_path.is_file():
        raise SystemExit(
            "未找到 YOLO 模型，请先运行：python scripts/download_model.py"
        )

    with SessionLocal() as db:
        existing = db.scalar(
            select(Experiment).where(Experiment.name == DEMO_EXPERIMENT_NAME)
        )
        if existing is not None:
            print(f"示例实验已存在，跳过：#{existing.id} {existing.name}")
            return

        dataset = db.scalar(
            select(Dataset).where(Dataset.name == DEMO_DATASET_NAME)
        )
        admin = db.scalar(select(User).where(User.username == "admin"))
        if dataset is None or admin is None:
            raise SystemExit(
                "缺少示例数据，请先运行：python scripts/init_db.py && "
                "python scripts/seed_data.py"
            )

        experiment = Experiment(
            name=DEMO_EXPERIMENT_NAME,
            note="使用自带示例视频执行 YOLO 目标检测与 ByteTrack 多目标跟踪。",
            dataset_id=dataset.id,
            algorithm="yolo_bytetrack",
            confidence=0.25,
            iou=0.45,
            max_frames=60,
            model_name=settings.resolved_model_path.name,
            created_by=admin.id,
            status="pending",
        )
        db.add(experiment)
        db.commit()
        db.refresh(experiment)
        experiment_id = experiment.id

    print(f"开始执行示例实验 #{experiment_id}（处理前 60 帧）...")
    run_experiment(experiment_id)

    with SessionLocal() as db:
        experiment = db.get(Experiment, experiment_id)
        if experiment is None:
            raise SystemExit("示例实验记录已不存在")
        print(
            f"执行结束：status={experiment.status}, "
            f"frames={experiment.processed_frames}, "
            f"detections={experiment.detection_count}, "
            f"tracks={experiment.track_count}, "
            f"elapsed={experiment.elapsed_ms}ms"
        )
        if experiment.error_message:
            print(f"失败原因：{experiment.error_message}")
            raise SystemExit(1)


if __name__ == "__main__":
    main()
