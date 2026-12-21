import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables or backend/.env."""

    app_name: str = "RoboVision API"
    app_version: str = "1.0.0"
    debug: bool = False

    database_url: str = (
        "mysql+pymysql://robovision:robovision123@127.0.0.1:3306/robovision"
        "?charset=utf8mb4"
    )

    jwt_secret_key: str = "dev-only-secret-change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 720

    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"

    storage_root: Path = PROJECT_ROOT / "runtime"
    yolo_model_path: str = "weights/yolov8n.pt"
    yolo_device: str = "cpu"
    max_upload_mb: int = 200
    max_process_frames: int = 300
    allowed_video_extensions: str = ".mp4,.avi,.mov,.mkv,.webm"

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def storage_path(self) -> Path:
        root = self.storage_root
        if not root.is_absolute():
            root = (BACKEND_DIR / root).resolve()
        return root

    @property
    def upload_dir(self) -> Path:
        return self.storage_path / "uploads"

    @property
    def result_dir(self) -> Path:
        return self.storage_path / "results"

    @property
    def preview_dir(self) -> Path:
        return self.storage_path / "previews"

    @property
    def temp_dir(self) -> Path:
        return self.storage_path / "tmp"

    @property
    def ultralytics_dir(self) -> Path:
        return self.storage_path / "ultralytics"

    @property
    def allowed_extensions(self) -> set[str]:
        return {
            ext.strip().lower()
            for ext in self.allowed_video_extensions.split(",")
            if ext.strip()
        }

    @property
    def resolved_model_path(self) -> Path:
        path = Path(self.yolo_model_path)
        if not path.is_absolute():
            path = BACKEND_DIR / path
        return path

    def ensure_directories(self) -> None:
        for directory in (
            self.upload_dir,
            self.result_dir,
            self.preview_dir,
            self.temp_dir,
            self.ultralytics_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

# Ultralytics writes its settings file at import time. Keep it inside the workspace.
os.environ.setdefault("YOLO_CONFIG_DIR", str(settings.ultralytics_dir))
