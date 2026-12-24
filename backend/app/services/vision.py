from __future__ import annotations

import shutil
import subprocess
import threading
import time
from collections import Counter
from pathlib import Path
from typing import Any, Callable
from uuid import uuid4

import cv2
import numpy as np

from app.core.config import settings

ProgressCallback = Callable[[int, int, int], None]

_PALETTE = [
    (56, 189, 248),
    (74, 222, 128),
    (251, 191, 36),
    (248, 113, 113),
    (167, 139, 250),
    (45, 212, 191),
    (251, 146, 60),
    (244, 114, 182),
]


class VisionError(RuntimeError):
    pass


_LIVE_MODEL: Any | None = None
_LIVE_MODEL_PATH: Path | None = None
_LIVE_MODEL_LOCK = threading.Lock()
_LIVE_PREDICT_LOCK = threading.Lock()


def _load_model(model_path: Path) -> Any:
    try:
        from ultralytics import YOLO
    except Exception as exc:  # pragma: no cover - depends on runtime environment
        raise VisionError(f"无法加载 YOLO 依赖：{exc}") from exc

    if not model_path.is_file():
        raise VisionError(
            f"YOLO 模型文件不存在：{model_path}，"
            "请先运行 `python scripts/download_model.py` 下载模型。"
        )
    try:
        return YOLO(str(model_path))
    except Exception as exc:  # pragma: no cover - depends on model file
        raise VisionError(f"加载 YOLO 模型失败：{exc}") from exc


def _live_model(model_path: Path) -> Any:
    """Return a cached detector for the live-camera endpoint.

    Video experiments keep their own model instance because ByteTrack tracking
    state must not be shared between background jobs.  Live-camera requests are
    stateless detections, so one cached instance is reused for all frames.
    """

    global _LIVE_MODEL, _LIVE_MODEL_PATH
    with _LIVE_MODEL_LOCK:
        if _LIVE_MODEL is None or _LIVE_MODEL_PATH != model_path:
            _LIVE_MODEL = _load_model(model_path)
            _LIVE_MODEL_PATH = model_path
        return _LIVE_MODEL


def _class_color(class_name: str) -> tuple[int, int, int]:
    index = sum(ord(char) for char in class_name) % len(_PALETTE)
    return _PALETTE[index]


def _draw_detections(
    frame: Any,
    frame_detections: list[dict[str, Any]],
) -> None:
    for detection in frame_detections:
        x1, y1, x2, y2 = (int(value) for value in detection["bbox"])
        color = _class_color(detection["class_name"])
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)

        label = f"{detection['class_name']} {detection['confidence']:.2f}"
        if detection["track_id"] is not None:
            label += f" #{detection['track_id']}"
        (text_width, text_height), _ = cv2.getTextSize(
            label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 1
        )
        label_top = max(y1, text_height + 8)
        cv2.rectangle(
            frame,
            (x1, label_top - text_height - 8),
            (min(frame.shape[1], x1 + text_width + 8), label_top),
            color,
            -1,
        )
        text_color = (15, 23, 42) if sum(color) > 420 else (255, 255, 255)
        cv2.putText(
            frame,
            label,
            (x1 + 4, label_top - 4),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            text_color,
            1,
            cv2.LINE_AA,
        )


def detect_frame(
    image_bytes: bytes,
    confidence: float,
    iou: float,
    model_path: Path,
) -> dict[str, Any]:
    """Run YOLO detection on one browser-camera frame."""

    started_at = time.perf_counter()
    if not image_bytes:
        raise VisionError("图片内容为空")

    try:
        frame = cv2.imdecode(
            np.frombuffer(image_bytes, dtype=np.uint8),
            cv2.IMREAD_COLOR,
        )
    except cv2.error as exc:
        raise VisionError("无法解析图片，请上传 JPEG 或 PNG 格式的图片") from exc
    if frame is None:
        raise VisionError("无法解析图片，请上传 JPEG 或 PNG 格式的图片")

    source_height, source_width = frame.shape[:2]
    max_side = 1280
    scale = min(1.0, max_side / max(source_width, source_height))
    inference_frame = frame
    if scale < 1.0:
        inference_frame = cv2.resize(
            frame,
            (
                max(1, round(source_width * scale)),
                max(1, round(source_height * scale)),
            ),
            interpolation=cv2.INTER_AREA,
        )

    with _LIVE_PREDICT_LOCK:
        model = _live_model(model_path)
        results = model.predict(
            inference_frame,
            conf=confidence,
            iou=iou,
            device=settings.yolo_device,
            verbose=False,
        )

    detections: list[dict[str, Any]] = []
    result = results[0] if results else None
    boxes = getattr(result, "boxes", None) if result is not None else None
    names = getattr(result, "names", {}) if result is not None else {}
    if boxes is not None and len(boxes) > 0:
        coordinates = boxes.xyxy.detach().cpu().numpy()
        confidences = boxes.conf.detach().cpu().numpy()
        classes = boxes.cls.detach().cpu().numpy().astype(int)
        for coordinate, score, class_index in zip(
            coordinates, confidences, classes
        ):
            bbox: list[float] = []
            for index, value in enumerate(coordinate):
                limit = source_width if index % 2 == 0 else source_height
                resolved = float(value) / scale
                bbox.append(round(min(max(resolved, 0.0), float(limit)), 1))
            detections.append(
                {
                    "class_name": str(
                        names.get(int(class_index), int(class_index))
                    ),
                    "confidence": round(float(score), 4),
                    "bbox": bbox,
                }
            )

    elapsed_ms = round((time.perf_counter() - started_at) * 1000)
    return {
        "width": int(source_width),
        "height": int(source_height),
        "detection_count": len(detections),
        "detections": detections,
        "model_name": model_path.name,
        "elapsed_ms": elapsed_ms,
    }


class _VideoWriter:
    """Write annotated frames with OpenCV, then convert to browser-friendly H.264."""

    def __init__(self, output_path: Path, width: int, height: int, fps: float) -> None:
        self.output_path = output_path
        self.temp_path = output_path.with_name(
            f".{output_path.stem}.{uuid4().hex}.tmp.mp4"
        )
        output_path.parent.mkdir(parents=True, exist_ok=True)
        self._writer = cv2.VideoWriter(
            str(self.temp_path),
            cv2.VideoWriter_fourcc(*"mp4v"),
            fps,
            (width, height),
        )
        self._closed = False
        if not self._writer.isOpened():
            self._writer.release()
            self.temp_path.unlink(missing_ok=True)
            raise VisionError("无法初始化 OpenCV 视频编码器")

    def write(self, frame: Any) -> None:
        self._writer.write(frame)

    def finish(self) -> None:
        if not self._closed:
            self._writer.release()
            self._closed = True
        self._transcode()
        self.temp_path.unlink(missing_ok=True)

    def discard(self) -> None:
        if not self._closed:
            self._writer.release()
            self._closed = True
        self.temp_path.unlink(missing_ok=True)
        self.output_path.unlink(missing_ok=True)

    def _transcode(self) -> None:
        if shutil.which("ffmpeg") is None:
            self.temp_path.replace(self.output_path)
            return
        completed = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(self.temp_path),
                "-an",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "23",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(self.output_path),
            ],
            capture_output=True,
            text=True,
            timeout=600,
            check=False,
        )
        if completed.returncode != 0:
            message = (completed.stderr or "").strip()[-500:]
            raise VisionError(f"视频转码失败：{message}")


def process_video(
    input_path: Path,
    output_path: Path,
    thumbnail_path: Path,
    algorithm: str,
    confidence: float,
    iou: float,
    max_frames: int,
    model_path: Path,
    progress_callback: ProgressCallback | None = None,
) -> dict[str, Any]:
    """Run YOLO detection (optionally ByteTrack) frame by frame."""
    started_at = time.perf_counter()
    if algorithm not in {"yolo", "yolo_bytetrack"}:
        raise VisionError(f"不支持的算法：{algorithm}")
    if not input_path.is_file():
        raise VisionError("数据集视频文件不存在")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    thumbnail_path.parent.mkdir(parents=True, exist_ok=True)

    capture = cv2.VideoCapture(str(input_path))
    if not capture.isOpened():
        raise VisionError("无法打开视频文件")

    fps = float(capture.get(cv2.CAP_PROP_FPS) or 0)
    if not 0 < fps <= 240:
        fps = 25.0
    total_available = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

    # Load the detector lazily, after the first readable frame.  This avoids
    # reporting a missing model (and doing expensive initialization) for an
    # otherwise invalid/empty video, where the actionable error is that no
    # frames can be read.
    model: Any | None = None
    use_tracking = algorithm == "yolo_bytetrack"
    detections: list[dict[str, Any]] = []
    class_counts: Counter[str] = Counter()
    track_counts: Counter[int] = Counter()
    track_ids: set[int] = set()
    writer: _VideoWriter | None = None
    thumbnail_saved = False
    processed_frames = 0

    try:
        while processed_frames < max_frames:
            success, frame = capture.read()
            if not success:
                break
            if writer is None:
                height, width = frame.shape[:2]
                writer = _VideoWriter(output_path, width, height, fps)
            if model is None:
                model = _load_model(model_path)

            if use_tracking:
                results = model.track(
                    frame,
                    persist=True,
                    tracker="bytetrack.yaml",
                    conf=confidence,
                    iou=iou,
                    device=settings.yolo_device,
                    verbose=False,
                )
            else:
                results = model.predict(
                    frame,
                    conf=confidence,
                    iou=iou,
                    device=settings.yolo_device,
                    verbose=False,
                )

            frame_detections: list[dict[str, Any]] = []
            result = results[0] if results else None
            boxes = getattr(result, "boxes", None) if result is not None else None
            names = getattr(result, "names", {}) if result is not None else {}
            if boxes is not None and len(boxes) > 0:
                coordinates = boxes.xyxy.detach().cpu().numpy()
                confidences = boxes.conf.detach().cpu().numpy()
                classes = boxes.cls.detach().cpu().numpy().astype(int)
                ids_tensor = getattr(boxes, "id", None)
                ids = (
                    ids_tensor.detach().cpu().numpy().astype(int).reshape(-1)
                    if ids_tensor is not None
                    else [None] * len(coordinates)
                )
                for coordinate, score, class_index, track_id in zip(
                    coordinates, confidences, classes, ids
                ):
                    class_name = str(names.get(int(class_index), int(class_index)))
                    numeric_track_id = int(track_id) if track_id is not None else None
                    detection = {
                        "frame_index": processed_frames,
                        "class_name": class_name,
                        "confidence": float(score),
                        "bbox": [float(value) for value in coordinate],
                        "track_id": numeric_track_id,
                    }
                    frame_detections.append(detection)
                    detections.append(detection)
                    class_counts[class_name] += 1
                    if numeric_track_id is not None:
                        track_ids.add(numeric_track_id)
                        track_counts[numeric_track_id] += 1

            _draw_detections(frame, frame_detections)
            writer.write(frame)

            if not thumbnail_saved:
                saved = cv2.imwrite(
                    str(thumbnail_path),
                    frame,
                    [cv2.IMWRITE_JPEG_QUALITY, 85],
                )
                if not saved:
                    raise VisionError("保存缩略图失败")
                thumbnail_saved = True

            processed_frames += 1
            if progress_callback is not None and processed_frames % 5 == 0:
                progress_callback(processed_frames, len(detections), len(track_ids))

        if processed_frames == 0:
            raise VisionError("视频中没有可读取的帧")
        if writer is None:
            raise VisionError("没有可写入的视频帧")

        writer.finish()
        writer = None
        if progress_callback is not None:
            progress_callback(processed_frames, len(detections), len(track_ids))
    except Exception:
        if writer is not None:
            writer.discard()
        raise
    finally:
        capture.release()

    elapsed_seconds = max(time.perf_counter() - started_at, 0.001)
    source_total_frames = total_available if total_available > 0 else processed_frames
    planned_frames = min(source_total_frames, max_frames)

    model_detections = [
        {
            "frame_index": item["frame_index"],
            "class_name": item["class_name"],
            "confidence": item["confidence"],
            "bbox_x1": item["bbox"][0],
            "bbox_y1": item["bbox"][1],
            "bbox_x2": item["bbox"][2],
            "bbox_y2": item["bbox"][3],
            "track_id": item["track_id"],
        }
        for item in detections
    ]

    return {
        "algorithm": algorithm,
        "model_name": model_path.name,
        "total_frames": planned_frames,
        "processed_frames": processed_frames,
        "detection_count": len(detections),
        "track_count": len(track_ids),
        "elapsed_ms": round(elapsed_seconds * 1000),
        "processing_fps": round(processed_frames / elapsed_seconds, 2),
        "class_distribution": dict(
            sorted(class_counts.items(), key=lambda item: (-item[1], item[0]))
        ),
        "track_distribution": {
            str(track_id): count for track_id, count in sorted(track_counts.items())
        },
        "detections": model_detections,
    }
