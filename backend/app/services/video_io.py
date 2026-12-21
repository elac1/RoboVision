from __future__ import annotations

import json
import subprocess
from pathlib import Path

import cv2

VIDEO_MIME_TYPES = {
    ".mp4": "video/mp4",
    ".avi": "video/x-msvideo",
    ".mov": "video/quicktime",
    ".mkv": "video/x-matroska",
    ".webm": "video/webm",
}


def _to_int(value: object) -> int:
    try:
        return int(float(value))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0


def _to_float(value: object) -> float:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0.0


def _parse_fps(value: object) -> float:
    if not value:
        return 0.0
    text = str(value)
    if "/" in text:
        numerator, denominator = text.split("/", 1)
        den = _to_float(denominator)
        return _to_float(numerator) / den if den else 0.0
    return _to_float(text)


def mime_type_for(path: Path) -> str:
    return VIDEO_MIME_TYPES.get(path.suffix.lower(), "application/octet-stream")


def probe_video(path: Path) -> dict[str, int | float]:
    """Inspect a video with ffprobe, falling back to OpenCV where needed."""
    info: dict[str, int | float] = {
        "width": 0,
        "height": 0,
        "frame_count": 0,
        "duration_ms": 0,
        "fps": 0.0,
    }

    try:
        completed = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height,avg_frame_rate,r_frame_rate,duration,nb_frames",
                "-show_entries",
                "format=duration",
                "-of",
                "json",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if completed.returncode == 0 and completed.stdout.strip():
            payload = json.loads(completed.stdout)
            streams = payload.get("streams") or []
            if streams:
                stream = streams[0]
                info["width"] = _to_int(stream.get("width"))
                info["height"] = _to_int(stream.get("height"))
                info["fps"] = _parse_fps(
                    stream.get("avg_frame_rate") or stream.get("r_frame_rate")
                )
                info["frame_count"] = _to_int(stream.get("nb_frames"))
                duration = _to_float(stream.get("duration"))
                if duration <= 0:
                    duration = _to_float((payload.get("format") or {}).get("duration"))
                info["duration_ms"] = round(duration * 1000)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        pass

    if info["width"] <= 0 or info["height"] <= 0 or info["frame_count"] <= 0:
        capture = cv2.VideoCapture(str(path))
        try:
            if capture.isOpened():
                if info["width"] <= 0:
                    info["width"] = _to_int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
                if info["height"] <= 0:
                    info["height"] = _to_int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
                if info["frame_count"] <= 0:
                    info["frame_count"] = _to_int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
                if info["fps"] <= 0:
                    info["fps"] = _to_float(capture.get(cv2.CAP_PROP_FPS))
        finally:
            capture.release()

    if info["frame_count"] <= 0 and info["duration_ms"] > 0 and info["fps"] > 0:
        info["frame_count"] = round((info["duration_ms"] / 1000) * info["fps"])

    return info

