from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DatasetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    original_filename: str
    mime_type: str | None
    file_size: int
    frame_count: int
    duration_ms: int
    width: int
    height: int
    uploaded_by: int
    uploader_name: str | None = None
    experiment_count: int = 0
    video_url: str | None = None
    created_at: datetime
    updated_at: datetime


class DatasetUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is not None:
            value = value.strip()
            if not value:
                raise ValueError("数据集名称不能为空")
        return value


class DatasetPage(BaseModel):
    items: list[DatasetOut]
    total: int
    page: int
    page_size: int

