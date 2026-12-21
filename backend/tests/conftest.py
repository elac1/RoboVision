import os
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

# These must be set before importing app.core.config, because settings are cached at import time.
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL",
    "mysql+pymysql://robovision:robovision123@127.0.0.1:3307/robovision_test"
    "?charset=utf8mb4",
)
os.environ["STORAGE_ROOT"] = str(PROJECT_ROOT / "runtime" / "test-storage")
os.environ["JWT_SECRET_KEY"] = "robovision-test-secret-do-not-use-in-production"
os.environ["MAX_UPLOAD_MB"] = "200"

from app.core.config import settings  # noqa: E402
from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def clean_test_storage():
    shutil.rmtree(settings.storage_path, ignore_errors=True)
    settings.ensure_directories()
    yield
    shutil.rmtree(settings.storage_path, ignore_errors=True)


@pytest.fixture
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def admin_user(client):
    with SessionLocal() as db:
        user = User(
            username="admin",
            password_hash=hash_password("Admin@12345"),
            display_name="管理员",
            role="admin",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return {"id": user.id, "username": user.username, "password": "Admin@12345"}


@pytest.fixture
def admin_headers(client, admin_user):
    response = client.post(
        "/api/auth/login",
        json={
            "username": admin_user["username"],
            "password": admin_user["password"],
        },
    )
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def sample_video(tmp_path):
    """A tiny valid video so upload and ffprobe paths can be exercised."""
    path = tmp_path / "sample.mp4"
    writer = cv2.VideoWriter(
        str(path),
        cv2.VideoWriter_fourcc(*"mp4v"),
        10.0,
        (64, 64),
    )
    assert writer.isOpened(), "OpenCV could not create the test video"
    try:
        for index in range(8):
            frame = np.zeros((64, 64, 3), dtype=np.uint8)
            cv2.rectangle(frame, (4, 4), (20 + index * 3, 50), (0, 200, 255), -1)
            writer.write(frame)
    finally:
        writer.release()
    assert path.stat().st_size > 0
    return path
