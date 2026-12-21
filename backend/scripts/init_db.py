#!/usr/bin/env python3
"""Create all tables from the SQLAlchemy models (idempotent)."""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import inspect  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.database import Base, engine  # noqa: E402
from app.models import Dataset, DetectionResult, Experiment, User  # noqa: E402


def init_database() -> None:
    settings.ensure_directories()
    Base.metadata.create_all(bind=engine)
    table_names = sorted(inspect(engine).get_table_names())
    print("数据库表已就绪：", ", ".join(table_names))


if __name__ == "__main__":
    init_database()

