from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.mysql import BIGINT, INTEGER, TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import settings
from app.core.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(INTEGER(unsigned=True), primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    role: Mapped[str] = mapped_column(
        Enum("admin", "user", name="user_role"),
        nullable=False,
        default="user",
    )
    is_active: Mapped[bool] = mapped_column(TINYINT(1), nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )

    datasets: Mapped[list[Dataset]] = relationship(back_populates="uploader")
    experiments: Mapped[list[Experiment]] = relationship(back_populates="creator")


class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[int] = mapped_column(INTEGER(unsigned=True), primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)

    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    file_size: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False, default=0)
    frame_count: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False, default=0)
    duration_ms: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False, default=0)
    width: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False, default=0)
    height: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False, default=0)

    uploaded_by: Mapped[int] = mapped_column(
        INTEGER(unsigned=True),
        ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )

    uploader: Mapped[User] = relationship(back_populates="datasets")
    experiments: Mapped[list[Experiment]] = relationship(back_populates="dataset")


class Experiment(Base):
    __tablename__ = "experiments"

    id: Mapped[int] = mapped_column(INTEGER(unsigned=True), primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)

    dataset_id: Mapped[int] = mapped_column(
        INTEGER(unsigned=True),
        ForeignKey("datasets.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    algorithm: Mapped[str] = mapped_column(
        Enum("yolo", "yolo_bytetrack", name="experiment_algorithm"),
        nullable=False,
        default="yolo",
    )
    status: Mapped[str] = mapped_column(
        Enum("pending", "running", "completed", "failed", name="experiment_status"),
        nullable=False,
        default="pending",
    )
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.25)
    iou: Mapped[float] = mapped_column(Float, nullable=False, default=0.45)
    max_frames: Mapped[int] = mapped_column(
        INTEGER(unsigned=True),
        nullable=False,
        default=settings.max_process_frames,
    )
    model_name: Mapped[str] = mapped_column(String(80), nullable=False, default="yolov8n.pt")

    total_frames: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False, default=0)
    processed_frames: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False, default=0)
    detection_count: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False, default=0)
    track_count: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False, default=0)
    elapsed_ms: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False, default=0)

    result_video_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    thumbnail_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    summary: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    created_by: Mapped[int] = mapped_column(
        INTEGER(unsigned=True),
        ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )

    dataset: Mapped[Dataset] = relationship(back_populates="experiments")
    creator: Mapped[User] = relationship(back_populates="experiments")
    detections: Mapped[list[DetectionResult]] = relationship(
        back_populates="experiment",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class DetectionResult(Base):
    __tablename__ = "detection_results"

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    experiment_id: Mapped[int] = mapped_column(
        INTEGER(unsigned=True),
        ForeignKey("experiments.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
    )
    frame_index: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False)
    class_name: Mapped[str] = mapped_column(String(80), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_x1: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_y1: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_x2: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_y2: Mapped[float] = mapped_column(Float, nullable=False)
    track_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)

    experiment: Mapped[Experiment] = relationship(back_populates="detections")
