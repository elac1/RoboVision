import cv2
import numpy as np

from app.api import vision as vision_api


def _jpeg_frame() -> bytes:
    ok, buffer = cv2.imencode(
        ".jpg",
        np.zeros((48, 64, 3), dtype=np.uint8),
    )
    assert ok
    return buffer.tobytes()


def test_detect_frame_requires_authentication(client):
    response = client.post(
        "/api/vision/detect-frame",
        files={"image": ("frame.jpg", _jpeg_frame(), "image/jpeg")},
    )
    assert response.status_code == 401


def test_detect_frame_rejects_invalid_image(client, admin_headers):
    response = client.post(
        "/api/vision/detect-frame",
        files={"image": ("frame.jpg", b"not-an-image", "image/jpeg")},
        headers=admin_headers,
    )
    assert response.status_code == 400
    assert "无法解析图片" in response.json()["detail"]


def test_detect_frame_returns_predictions(client, admin_headers, monkeypatch):
    captured = {}

    def fake_detect(image_bytes, confidence, iou, model_path):
        captured.update(
            {
                "image_bytes": image_bytes,
                "confidence": confidence,
                "iou": iou,
                "model_path": model_path,
            }
        )
        return {
            "width": 640,
            "height": 480,
            "detection_count": 1,
            "detections": [
                {
                    "class_name": "person",
                    "confidence": 0.91,
                    "bbox": [10.0, 20.0, 100.0, 180.0],
                }
            ],
            "model_name": "yolov8n.pt",
            "elapsed_ms": 42,
        }

    monkeypatch.setattr(vision_api, "detect_frame", fake_detect)
    response = client.post(
        "/api/vision/detect-frame",
        files={"image": ("frame.jpg", _jpeg_frame(), "image/jpeg")},
        data={"confidence": "0.35", "iou": "0.55"},
        headers=admin_headers,
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["width"] == 640
    assert payload["detection_count"] == 1
    assert payload["detections"][0]["class_name"] == "person"
    assert payload["model_name"] == "yolov8n.pt"
    assert captured["confidence"] == 0.35
    assert captured["iou"] == 0.55
    assert len(captured["image_bytes"]) > 0
