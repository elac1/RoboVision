import shutil
import subprocess
import time

import app.services.experiment_runner as runner_module
import pytest

from app.core.config import settings
from app.services.cleanup import cleanup_orphan_result_files
from app.services.video_io import (
    is_browser_playable,
    probe_stream_codecs,
    probe_video,
)


def register_user(client, username="member", password="Member@123", display_name="测试用户"):
    response = client.post(
        "/api/auth/register",
        json={
            "username": username,
            "password": password,
            "display_name": display_name,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


def upload_dataset(client, headers, video_path, name="测试数据集"):
    with video_path.open("rb") as video:
        response = client.post(
            "/api/datasets",
            headers=headers,
            data={"name": name, "description": "用于接口测试"},
            files={"file": ("sample.mp4", video, "video/mp4")},
        )
    assert response.status_code == 201, response.text
    return response.json()


def wait_for_status(client, headers, experiment_id, expected, timeout=5.0):
    deadline = time.monotonic() + timeout
    payload = None
    while time.monotonic() < deadline:
        response = client.get(
            f"/api/experiments/{experiment_id}",
            headers=headers,
        )
        assert response.status_code == 200, response.text
        payload = response.json()
        if payload["status"] == expected:
            return payload
        if payload["status"] == "failed" and expected != "failed":
            raise AssertionError(f"Experiment failed: {payload['error_message']}")
        time.sleep(0.05)
    raise AssertionError(f"Timed out waiting for status {expected}: {payload}")


def fake_process_video(
    input_path,
    output_path,
    thumbnail_path,
    algorithm,
    confidence,
    iou,
    max_frames,
    model_path,
    progress_callback=None,
):
    output_path.parent.mkdir(parents=True, exist_ok=True)
    thumbnail_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(b"fake-mp4-result")
    thumbnail_path.write_bytes(b"fake-jpeg-thumbnail")
    if progress_callback is not None:
        progress_callback(2, 3, 2)
    return {
        "algorithm": algorithm,
        "model_name": model_path.name,
        "total_frames": max_frames,
        "processed_frames": 2,
        "detection_count": 3,
        "track_count": 2,
        "elapsed_ms": 42,
        "processing_fps": 47.62,
        "class_distribution": {"person": 2, "car": 1},
        "track_distribution": {"1": 2, "2": 1},
        "detections": [
            {
                "frame_index": 0,
                "class_name": "person",
                "confidence": 0.9,
                "bbox_x1": 1.0,
                "bbox_y1": 2.0,
                "bbox_x2": 3.0,
                "bbox_y2": 4.0,
                "track_id": 1,
            },
            {
                "frame_index": 0,
                "class_name": "car",
                "confidence": 0.8,
                "bbox_x1": 5.0,
                "bbox_y1": 6.0,
                "bbox_x2": 7.0,
                "bbox_y2": 8.0,
                "track_id": 2,
            },
            {
                "frame_index": 1,
                "class_name": "person",
                "confidence": 0.85,
                "bbox_x1": 9.0,
                "bbox_y1": 10.0,
                "bbox_x2": 11.0,
                "bbox_y2": 12.0,
                "track_id": 1,
            },
        ],
    }


def test_dataset_upload_list_and_media_access(client, sample_video, tmp_path):
    session = register_user(client, username="uploader")
    headers = auth_headers(session["access_token"])

    dataset = upload_dataset(client, headers, sample_video)
    dataset_id = dataset["id"]
    assert dataset["name"] == "测试数据集"
    assert dataset["original_filename"] == "sample.mp4"
    assert dataset["mime_type"] == "video/mp4"
    assert dataset["file_size"] == sample_video.stat().st_size
    assert dataset["frame_count"] >= 1
    assert dataset["width"] == 64
    assert dataset["height"] == 64
    assert dataset["experiment_count"] == 0
    assert dataset["video_url"] == f"/api/datasets/{dataset_id}/video"

    listing = client.get(
        "/api/datasets",
        headers=headers,
        params={"keyword": "测试数据"},
    )
    assert listing.status_code == 200
    assert listing.json()["total"] == 1

    assert client.get(f"/api/datasets/{dataset_id}/video").status_code == 401
    video = client.get(
        f"/api/datasets/{dataset_id}/video",
        params={"token": session["access_token"]},
    )
    assert video.status_code == 200
    assert video.headers["content-type"].startswith("video/mp4")
    served = tmp_path / "served-preview.mp4"
    served.write_bytes(video.content)
    assert probe_stream_codecs(served).get("video") == "h264"
    assert is_browser_playable(served) is True

    updated = client.patch(
        f"/api/datasets/{dataset_id}",
        headers=headers,
        json={"name": "改名后的数据集", "description": "新描述"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "改名后的数据集"
    assert updated.json()["description"] == "新描述"


def test_dataset_rejects_unsupported_file(client, sample_video):
    session = register_user(client, username="uploader")
    response = client.post(
        "/api/datasets",
        headers=auth_headers(session["access_token"]),
        data={"name": "错误文件"},
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 400
    assert "不支持的文件类型" in response.json()["detail"]


def test_owner_permissions_and_dataset_delete(client, sample_video):
    owner = register_user(client, username="owner")
    other = register_user(client, username="other")
    owner_headers = auth_headers(owner["access_token"])
    other_headers = auth_headers(other["access_token"])
    dataset = upload_dataset(client, owner_headers, sample_video)
    dataset_id = dataset["id"]

    assert client.patch(
        f"/api/datasets/{dataset_id}",
        headers=other_headers,
        json={"name": "越权修改"},
    ).status_code == 403
    assert client.delete(
        f"/api/datasets/{dataset_id}",
        headers=other_headers,
    ).status_code == 403

    deleted = client.delete(f"/api/datasets/{dataset_id}", headers=owner_headers)
    assert deleted.status_code == 204
    assert client.get(f"/api/datasets/{dataset_id}", headers=owner_headers).status_code == 404


def test_experiment_run_detections_stats_media_and_dashboard(
    client,
    sample_video,
    monkeypatch,
):
    session = register_user(client, username="runner")
    headers = auth_headers(session["access_token"])
    dataset = upload_dataset(client, headers, sample_video)
    dataset_id = dataset["id"]

    created = client.post(
        "/api/experiments",
        headers=headers,
        json={
            "name": "跟踪实验",
            "note": "集成测试",
            "dataset_id": dataset_id,
            "algorithm": "yolo_bytetrack",
            "confidence": 0.3,
            "iou": 0.5,
            "max_frames": 5,
        },
    )
    assert created.status_code == 201, created.text
    experiment = created.json()
    experiment_id = experiment["id"]
    assert experiment["status"] == "pending"
    assert experiment["dataset_name"] == "测试数据集"
    assert experiment["creator_name"] == "测试用户"

    monkeypatch.setattr(runner_module, "process_video", fake_process_video)
    run = client.post(f"/api/experiments/{experiment_id}/run", headers=headers)
    assert run.status_code == 200, run.text
    assert run.json()["status"] == "running"

    completed = wait_for_status(client, headers, experiment_id, "completed")
    assert completed["processed_frames"] == 2
    assert completed["detection_count"] == 3
    assert completed["track_count"] == 2
    assert completed["elapsed_ms"] == 42
    assert completed["has_result"] is True
    assert completed["result_video_url"] == f"/api/experiments/{experiment_id}/result-video"
    assert completed["thumbnail_url"] == f"/api/experiments/{experiment_id}/thumbnail"

    rerun = client.post(f"/api/experiments/{experiment_id}/run", headers=headers)
    assert rerun.status_code == 409

    detections = client.get(
        f"/api/experiments/{experiment_id}/detections",
        headers=headers,
    )
    assert detections.status_code == 200
    assert detections.json()["total"] == 3

    persons = client.get(
        f"/api/experiments/{experiment_id}/detections",
        headers=headers,
        params={"class_name": "person", "tracked": True},
    )
    assert persons.json()["total"] == 2

    stats = client.get(f"/api/experiments/{experiment_id}/stats", headers=headers)
    assert stats.status_code == 200
    stats_payload = stats.json()
    assert stats_payload["total_detections"] == 3
    assert stats_payload["tracked_detections"] == 3
    assert stats_payload["unique_tracks"] == 2
    assert stats_payload["class_count"] == 2
    assert stats_payload["classes"] == [
        {"name": "person", "count": 2},
        {"name": "car", "count": 1},
    ]
    assert stats_payload["frames"][0]["frame_index"] == 0
    assert stats_payload["frames"][0]["count"] == 2

    filtered = client.get(
        "/api/experiments",
        headers=headers,
        params={
            "status": "completed",
            "algorithm": "yolo_bytetrack",
            "dataset_id": dataset_id,
            "mine": True,
            "keyword": "跟踪",
        },
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1

    result_video = client.get(
        f"/api/experiments/{experiment_id}/result-video",
        params={"token": session["access_token"]},
    )
    assert result_video.status_code == 200
    assert result_video.content == b"fake-mp4-result"

    thumbnail = client.get(
        f"/api/experiments/{experiment_id}/thumbnail",
        params={"token": session["access_token"]},
    )
    assert thumbnail.status_code == 200
    assert thumbnail.content == b"fake-jpeg-thumbnail"

    assert client.delete(
        f"/api/datasets/{dataset_id}",
        headers=headers,
    ).status_code == 409

    overview = client.get("/api/dashboard/overview", headers=headers)
    assert overview.status_code == 200
    overview_payload = overview.json()
    assert overview_payload["total_experiments"] == 1
    assert overview_payload["completed_experiments"] == 1
    assert overview_payload["total_detections"] == 3
    assert overview_payload["total_tracks"] == 2
    assert overview_payload["detections_by_class"] == [
        {"name": "person", "count": 2},
        {"name": "car", "count": 1},
    ]

    assert client.delete(
        f"/api/experiments/{experiment_id}",
        headers=headers,
    ).status_code == 204
    assert client.delete(
        f"/api/datasets/{dataset_id}",
        headers=headers,
    ).status_code == 204


def test_experiment_failure_is_recorded(client, sample_video, monkeypatch):
    session = register_user(client, username="failure")
    headers = auth_headers(session["access_token"])
    dataset = upload_dataset(client, headers, sample_video)

    created = client.post(
        "/api/experiments",
        headers=headers,
        json={
            "name": "失败实验",
            "dataset_id": dataset["id"],
            "algorithm": "yolo",
            "max_frames": 5,
        },
    )
    experiment_id = created.json()["id"]

    def failing_process_video(**kwargs):
        raise RuntimeError("模拟算法失败")

    monkeypatch.setattr(runner_module, "process_video", failing_process_video)
    run = client.post(f"/api/experiments/{experiment_id}/run", headers=headers)
    assert run.status_code == 200

    failed = wait_for_status(client, headers, experiment_id, "failed")
    assert "模拟算法失败" in failed["error_message"]
    assert failed["result_video_url"] is None
    assert failed["status"] == "failed"


def test_experiment_permissions(client, sample_video):
    owner = register_user(client, username="owner")
    other = register_user(client, username="other")
    owner_headers = auth_headers(owner["access_token"])
    other_headers = auth_headers(other["access_token"])
    dataset = upload_dataset(client, owner_headers, sample_video)
    created = client.post(
        "/api/experiments",
        headers=owner_headers,
        json={"name": "权限实验", "dataset_id": dataset["id"]},
    )
    experiment_id = created.json()["id"]

    assert client.patch(
        f"/api/experiments/{experiment_id}",
        headers=other_headers,
        json={"name": "越权修改"},
    ).status_code == 403
    assert client.delete(
        f"/api/experiments/{experiment_id}",
        headers=other_headers,
    ).status_code == 403
    assert client.post(
        f"/api/experiments/{experiment_id}/run",
        headers=other_headers,
    ).status_code == 403


def test_experiment_uses_configured_max_frames(client, sample_video):
    session = register_user(client, username="frame_limit")
    headers = auth_headers(session["access_token"])
    dataset = upload_dataset(client, headers, sample_video)

    created = client.post(
        "/api/experiments",
        headers=headers,
        json={"name": "默认帧数实验", "dataset_id": dataset["id"]},
    )
    assert created.status_code == 201, created.text
    assert created.json()["max_frames"] == settings.max_process_frames

    rejected = client.post(
        "/api/experiments",
        headers=headers,
        json={
            "name": "超过帧数实验",
            "dataset_id": dataset["id"],
            "max_frames": settings.max_process_frames + 1,
        },
    )
    assert rejected.status_code == 422


def test_orphan_result_cleanup_preserves_referenced_files(
    client,
    sample_video,
    monkeypatch,
):
    session = register_user(client, username="result_cleaner")
    headers = auth_headers(session["access_token"])
    dataset = upload_dataset(client, headers, sample_video)
    created = client.post(
        "/api/experiments",
        headers=headers,
        json={"name": "结果文件清理实验", "dataset_id": dataset["id"]},
    )
    experiment_id = created.json()["id"]

    monkeypatch.setattr(runner_module, "process_video", fake_process_video)
    run = client.post(f"/api/experiments/{experiment_id}/run", headers=headers)
    assert run.status_code == 200, run.text
    completed = wait_for_status(client, headers, experiment_id, "completed")
    assert completed["has_result"] is True

    result_video = settings.result_dir / f"experiment_{experiment_id}.mp4"
    thumbnail = settings.result_dir / f"experiment_{experiment_id}.jpg"
    orphan = settings.result_dir / f"experiment_{experiment_id}_orphan.mp4"
    orphan.write_bytes(b"orphan-result")
    assert result_video.is_file()
    assert thumbnail.is_file()

    removed = cleanup_orphan_result_files()

    assert removed >= 1
    assert not orphan.exists()
    assert result_video.is_file()
    assert thumbnail.is_file()


def _make_hevc_video(directory):
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        pytest.skip("ffmpeg is required to build an HEVC fixture")
    path = directory / "hevc_sample.mp4"
    completed = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc=size=64x64:rate=10:duration=1",
            "-c:v",
            "libx265",
            "-tag:v",
            "hvc1",
            "-pix_fmt",
            "yuv420p",
            "-x265-params",
            "log-level=error",
            "-an",
            "-movflags",
            "+faststart",
            str(path),
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if completed.returncode != 0 or not path.is_file() or path.stat().st_size == 0:
        pytest.skip(f"could not build HEVC fixture: {completed.stderr[-300:]}")
    return path


def test_hevc_video_gets_browser_playable_preview(client, tmp_path):
    session = register_user(client, username="hevc")
    headers = auth_headers(session["access_token"])
    video_path = _make_hevc_video(tmp_path)
    assert probe_stream_codecs(video_path).get("video") == "hevc"
    assert is_browser_playable(video_path) is False

    with video_path.open("rb") as video:
        response = client.post(
            "/api/datasets",
            headers=headers,
            data={"name": "HEVC 测试视频"},
            files={"file": ("hevc_sample.mp4", video, "video/mp4")},
        )
    assert response.status_code == 201, response.text
    dataset = response.json()
    metadata = probe_video(video_path)
    assert dataset["width"] == metadata["width"] == 64
    assert dataset["height"] == metadata["height"] == 64
    assert dataset["frame_count"] == metadata["frame_count"] >= 1

    preview = client.get(
        f"/api/datasets/{dataset['id']}/video",
        params={"token": session["access_token"]},
    )
    assert preview.status_code == 200
    assert preview.headers["content-type"].startswith("video/mp4")
    served = tmp_path / "hevc-preview.mp4"
    served.write_bytes(preview.content)
    assert probe_stream_codecs(served).get("video") == "h264"
    assert is_browser_playable(served) is True

    # The second request is served from the cached preview file.
    again = client.get(
        f"/api/datasets/{dataset['id']}/video",
        params={"token": session["access_token"]},
    )
    assert again.status_code == 200
    assert again.content == preview.content
