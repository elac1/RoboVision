from pathlib import Path

import cv2
import numpy as np
import pytest

from app.services import vision
from app.services.vision import VisionError, process_video


class FakeTensor:
    def __init__(self, array):
        self.array = np.asarray(array)

    def detach(self):
        return self

    def cpu(self):
        return self

    def numpy(self):
        return self.array


class FakeBoxes:
    xyxy = FakeTensor([[6, 8, 30, 40], [34, 36, 60, 62]])
    conf = FakeTensor([0.91, 0.72])
    cls = FakeTensor([0, 1])
    id = FakeTensor([1.0, 2.0])

    def __len__(self):
        return 2


class FakeResult:
    boxes = FakeBoxes()
    names = {0: "person", 1: "car"}


class FakeModel:
    def track(self, frame, **kwargs):
        return [FakeResult()]

    def predict(self, frame, **kwargs):
        return [FakeResult()]


def test_process_video_detects_and_writes_result(tmp_path, sample_video, monkeypatch):
    monkeypatch.setattr(vision, "_load_model", lambda _: FakeModel())
    output_path = tmp_path / "result.mp4"
    thumbnail_path = tmp_path / "result.jpg"
    progress = []

    result = process_video(
        input_path=sample_video,
        output_path=output_path,
        thumbnail_path=thumbnail_path,
        algorithm="yolo_bytetrack",
        confidence=0.25,
        iou=0.45,
        max_frames=3,
        model_path=Path("/nonexistent/yolov8n.pt"),
        progress_callback=lambda frames, detections, tracks: progress.append(
            (frames, detections, tracks)
        ),
    )

    assert result["algorithm"] == "yolo_bytetrack"
    assert result["model_name"] == "yolov8n.pt"
    assert result["total_frames"] == 3
    assert result["processed_frames"] == 3
    assert result["detection_count"] == 6
    assert result["track_count"] == 2
    assert result["class_distribution"] == {"car": 3, "person": 3}
    assert result["track_distribution"] == {"1": 3, "2": 3}
    assert len(result["detections"]) == 6
    assert result["detections"][0]["track_id"] == 1
    assert progress == [(3, 6, 2)]

    assert output_path.is_file() and output_path.stat().st_size > 0
    assert thumbnail_path.is_file() and thumbnail_path.stat().st_size > 0
    thumbnail = cv2.imread(str(thumbnail_path))
    assert thumbnail is not None
    assert thumbnail.shape[:2] == (64, 64)

    capture = cv2.VideoCapture(str(output_path))
    try:
        frame_count = 0
        while True:
            success, frame = capture.read()
            if not success:
                break
            frame_count += 1
            assert frame.shape[:2] == (64, 64)
    finally:
        capture.release()
    assert frame_count == 3


def test_process_video_rejects_unknown_algorithm(tmp_path):
    with pytest.raises(VisionError, match="不支持的算法"):
        process_video(
            input_path=tmp_path / "input.mp4",
            output_path=tmp_path / "output.mp4",
            thumbnail_path=tmp_path / "thumb.jpg",
            algorithm="unknown",
            confidence=0.25,
            iou=0.45,
            max_frames=1,
            model_path=Path("/nonexistent/yolov8n.pt"),
        )


def test_process_video_rejects_video_with_no_readable_frames(tmp_path, monkeypatch):
    """A valid capture with no frames must not leave partial output artifacts."""

    class EmptyCapture:
        def isOpened(self):
            return True

        def get(self, _property):
            return 0

        def read(self):
            return False, None

        def release(self):
            pass

    input_path = tmp_path / "empty.mp4"
    input_path.write_bytes(b"placeholder")
    monkeypatch.setattr(vision.cv2, "VideoCapture", lambda _: EmptyCapture())
    monkeypatch.setattr(vision, "_load_model", lambda _: FakeModel())
    with pytest.raises(VisionError, match="视频中没有可读取的帧"):
        process_video(
            input_path=input_path,
            output_path=tmp_path / "result.mp4",
            thumbnail_path=tmp_path / "thumb.jpg",
            algorithm="yolo",
            confidence=0.25,
            iou=0.45,
            max_frames=3,
            model_path=Path("/nonexistent/yolov8n.pt"),
        )


def test_detect_frame_returns_boxes(monkeypatch):
    frame = np.zeros((64, 96, 3), dtype=np.uint8)
    ok, encoded = cv2.imencode(".jpg", frame)
    assert ok

    monkeypatch.setattr(vision, "_live_model", lambda _: FakeModel())
    result = vision.detect_frame(
        encoded.tobytes(),
        confidence=0.25,
        iou=0.45,
        model_path=Path("/nonexistent/yolov8n.pt"),
    )

    assert result["width"] == 96
    assert result["height"] == 64
    assert result["detection_count"] == 2
    assert result["model_name"] == "yolov8n.pt"
    assert result["detections"][0] == {
        "class_name": "person",
        "confidence": 0.91,
        "bbox": [6.0, 8.0, 30.0, 40.0],
    }
