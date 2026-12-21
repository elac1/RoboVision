from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from app.core.config import settings


class UploadTooLargeError(Exception):
    pass


def safe_extension(filename: str, allowed_extensions: set[str]) -> str:
    extension = Path(filename or "").suffix.lower()
    if extension not in allowed_extensions:
        allowed = "、".join(sorted(allowed_extensions))
        raise ValueError(f"不支持的文件类型，仅支持：{allowed}")
    return extension


async def save_upload(upload: UploadFile, destination: Path, max_bytes: int) -> int:
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(f".{destination.name}.{uuid4().hex}.part")
    size = 0
    try:
        with partial.open("wb") as target:
            while True:
                chunk = await upload.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > max_bytes:
                    raise UploadTooLargeError(
                        f"文件超过大小限制（{max_bytes // (1024 * 1024)} MB）"
                    )
                target.write(chunk)
        if size == 0:
            raise ValueError("上传文件为空")
        partial.replace(destination)
        return size
    except Exception:
        partial.unlink(missing_ok=True)
        destination.unlink(missing_ok=True)
        raise


def relative_to_storage(path: Path) -> str:
    return path.resolve().relative_to(settings.storage_path.resolve()).as_posix()


def resolve_stored_path(relative_path: str) -> Path:
    """Resolve a DB-stored relative path and refuse to escape the storage root."""
    root = settings.storage_path.resolve()
    candidate = (root / relative_path).resolve()
    if not candidate.is_relative_to(root):
        raise ValueError("文件路径非法")
    return candidate

