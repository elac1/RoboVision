#!/usr/bin/env python3
"""Download the default YOLOv8n weights into backend/weights (idempotent)."""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import settings  # noqa: E402


def main() -> None:
    target = settings.resolved_model_path
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_file() and target.stat().st_size > 0:
        print(f"模型已存在：{target}")
        return

    # Import after app.core.config so YOLO_CONFIG_DIR points inside the workspace.
    from ultralytics.utils.downloads import attempt_download_asset

    print(f"正在下载 YOLOv8n 权重到 {target} ...")
    downloaded = Path(attempt_download_asset(str(target)))
    if not downloaded.is_file():
        raise SystemExit(f"下载失败，请检查网络后重试：{target}")
    size_mb = downloaded.stat().st_size / (1024 * 1024)
    print(f"下载完成：{downloaded} ({size_mb:.1f} MB)")


if __name__ == "__main__":
    main()
