from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.config import settings


class ExperimentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    note: str | None = Field(default=None, max_length=500)
    dataset_id: int = Field(gt=0)
    algorithm: Literal["yolo", "yolo_bytetrack"] = "yolo_bytetrack"
    confidence: float = Field(default=0.25, ge=0.01, le=0.99)
    iou: float = Field(default=0.45, ge=0.05, le=0.95)
    max_frames: int = Field(
        default_factory=lambda: settings.max_process_frames,
        ge=1,
    )

    @field_validator("max_frames")
    @classmethod
    def validate_max_frames(cls, value: int) -> int:
        if value > settings.max_process_frames:
            raise ValueError(
                f"最大处理帧数不能超过 {settings.max_process_frames}"
            )
        return value

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("实验名称不能为空")
        return value


class ExperimentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    note: str | None = Field(default=None, max_length=500)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is not None:
            value = value.strip()
            if not value:
                raise ValueError("实验名称不能为空")
        return value


class ExperimentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    note: str | None
    dataset_id: int
    dataset_name: str | None = None
    source_frames: int | None = None
    algorithm: str
    status: str
    confidence: float
    iou: float
    max_frames: int
    model_name: str
    total_frames: int
    processed_frames: int
    detection_count: int
    track_count: int
    elapsed_ms: int
    summary: dict | None
    error_message: str | None
    created_by: int
    creator_name: str | None = None
    result_video_url: str | None = None
    thumbnail_url: str | None = None
    has_result: bool = False
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


class ExperimentPage(BaseModel):
    items: list[ExperimentOut]
    total: int
    page: int
    page_size: int


class DetectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    experiment_id: int
    frame_index: int
    class_name: str
    confidence: float
    bbox_x1: float
    bbox_y1: float
    bbox_x2: float
    bbox_y2: float
    track_id: int | None


class DetectionPage(BaseModel):
    items: list[DetectionOut]
    total: int
    page: int
    page_size: int


class CountItem(BaseModel):
    name: str
    count: int


class FrameCountItem(BaseModel):
    frame_index: int
    count: int


class ExperimentStats(BaseModel):
    experiment_id: int
    total_detections: int
    tracked_detections: int
    unique_tracks: int
    class_count: int
    classes: list[CountItem]
    frames: list[FrameCountItem]


class RecentExperiment(BaseModel):
    id: int
    name: str
    status: str
    algorithm: str
    dataset_name: str | None
    creator_name: str | None
    detection_count: int
    created_at: datetime


class DashboardOverview(BaseModel):
    total_users: int
    total_datasets: int
    total_experiments: int
    completed_experiments: int
    running_experiments: int
    total_detections: int
    total_tracks: int
    experiments_by_status: list[CountItem]
    detections_by_class: list[CountItem]
    recent_experiments: list[RecentExperiment]
