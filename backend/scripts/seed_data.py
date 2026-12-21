#!/usr/bin/env python3
"""Seed demo users and a sample dataset (idempotent)."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from uuid import uuid4

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import select  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.database import SessionLocal  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models import Dataset, User  # noqa: E402
from app.services.storage import relative_to_storage  # noqa: E402
from app.services.video_io import mime_type_for, probe_video  # noqa: E402

SAMPLE_VIDEO = PROJECT_ROOT / "samples" / "demo.mp4"
SAMPLE_DATASET_NAME = "示例视频：行人检测"


def get_or_create_user(
    db,
    username: str,
    password: str,
    display_name: str,
    role: str,
) -> User:
    user = db.scalar(select(User).where(User.username == username))
    if user is not None:
        print(f"用户已存在，跳过：{username}")
        return user
    user = User(
        username=username,
        password_hash=hash_password(password),
        display_name=display_name,
        role=role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    print(f"已创建用户：{username} ({role})")
    return user


def get_or_create_sample_dataset(db, admin: User) -> Dataset | None:
    existing = db.scalar(
        select(Dataset).where(Dataset.name == SAMPLE_DATASET_NAME)
    )
    if existing is not None:
        print(f"示例数据集已存在，跳过：{SAMPLE_DATASET_NAME}")
        return existing

    if not SAMPLE_VIDEO.is_file():
        print(
            f"未找到示例视频 {SAMPLE_VIDEO}，跳过示例数据集。"
            "请先执行 scripts/make_sample_video.py 或自行上传视频。"
        )
        return None

    settings.ensure_directories()
    extension = SAMPLE_VIDEO.suffix.lower() or ".mp4"
    destination = settings.upload_dir / f"{uuid4().hex}{extension}"
    shutil.copyfile(SAMPLE_VIDEO, destination)
    metadata = probe_video(destination)
    dataset = Dataset(
        name=SAMPLE_DATASET_NAME,
        description="RoboVision 自带的示例视频，用于演示目标检测与 ByteTrack 跟踪。",
        original_filename=SAMPLE_VIDEO.name,
        file_path=relative_to_storage(destination),
        mime_type=mime_type_for(destination),
        file_size=destination.stat().st_size,
        frame_count=int(metadata["frame_count"]),
        duration_ms=int(metadata["duration_ms"]),
        width=int(metadata["width"]),
        height=int(metadata["height"]),
        uploaded_by=admin.id,
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)
    print(f"已创建示例数据集：{SAMPLE_DATASET_NAME}")
    return dataset


def main() -> None:
    settings.ensure_directories()
    with SessionLocal() as db:
        admin = get_or_create_user(
            db,
            username="admin",
            password="Admin@12345",
            display_name="管理员",
            role="admin",
        )
        get_or_create_user(
            db,
            username="demo",
            password="Demo@12345",
            display_name="演示用户",
            role="user",
        )
        get_or_create_sample_dataset(db, admin)
    print("种子数据初始化完成。")


if __name__ == "__main__":
    main()

