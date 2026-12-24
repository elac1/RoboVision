from __future__ import annotations

import json
import logging
import subprocess
from pathlib import Path
from uuid import uuid4

import cv2

logger = logging.getLogger(__name__)

VIDEO_MIME_TYPES = {
    ".mp4": "video/mp4",
    ".avi": "video/x-msvideo",
    ".mov": "video/quicktime",
    ".mkv": "video/x-matroska",
    ".webm": "video/webm",
}

# Containers and codecs that a browser <video> element can normally decode.
# Anything else (HEVC/H.265, MPEG-4 Part 2, MKV, AVI ...) is transcoded to
# H.264/AAC MP4 before being served as a preview.
BROWSER_CONTAINERS = {".mp4", ".webm"}
BROWSER_VIDEO_CODECS = {"h264", "vp8", "vp9", "av1"}
BROWSER_AUDIO_CODECS = {"aac", "mp3", "opus", "vorbis"}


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


def _count_video_frames(path: Path) -> int:
    """Count frames for containers that do not store a reliable frame count.

    Browser MediaRecorder WebM files commonly have no duration/cues and
    OpenCV reports a negative CAP_PROP_FRAME_COUNT for them. This fallback is
    only used when the normal metadata probe cannot produce a frame count.
    """
    try:
        completed = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-count_frames",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=nb_read_frames",
                "-of",
                "json",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if completed.returncode == 0 and completed.stdout.strip():
            payload = json.loads(completed.stdout)
            streams = payload.get("streams") or []
            if streams:
                count = _to_int(streams[0].get("nb_read_frames"))
                if count > 0:
                    return count
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        pass

    capture = cv2.VideoCapture(str(path))
    count = 0
    try:
        if capture.isOpened():
            while True:
                readable, _frame = capture.read()
                if not readable:
                    break
                count += 1
    finally:
        capture.release()
    return count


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
                fps = _parse_fps(stream.get("avg_frame_rate"))
                if fps <= 0:
                    fps = _parse_fps(stream.get("r_frame_rate"))
                info["fps"] = fps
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
                    raw_frame_count = _to_int(
                        capture.get(cv2.CAP_PROP_FRAME_COUNT)
                    )
                    if raw_frame_count > 0:
                        info["frame_count"] = raw_frame_count
                if info["fps"] <= 0:
                    info["fps"] = _to_float(capture.get(cv2.CAP_PROP_FPS))
        finally:
            capture.release()

    if (
        info["frame_count"] <= 0
        and info["width"] > 0
        and info["height"] > 0
    ):
        info["frame_count"] = _count_video_frames(path)

    if info["duration_ms"] <= 0 and info["frame_count"] > 0 and info["fps"] > 0:
        info["duration_ms"] = round(
            (info["frame_count"] / info["fps"]) * 1000
        )
    elif info["fps"] <= 0 and info["frame_count"] > 0 and info["duration_ms"] > 0:
        info["fps"] = info["frame_count"] / (info["duration_ms"] / 1000)

    if info["frame_count"] <= 0 and info["duration_ms"] > 0 and info["fps"] > 0:
        info["frame_count"] = round((info["duration_ms"] / 1000) * info["fps"])

    return info


def probe_stream_codecs(path: Path) -> dict[str, str]:
    """Return the first video/audio codec names reported by ffprobe."""
    try:
        completed = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "stream=codec_type,codec_name",
                "-of",
                "json",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if completed.returncode != 0 or not completed.stdout.strip():
            return {}
        streams = json.loads(completed.stdout).get("streams") or []
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        return {}

    codecs: dict[str, str] = {}
    for stream in streams:
        kind = stream.get("codec_type")
        if kind in ("video", "audio") and kind not in codecs:
            codecs[kind] = stream.get("codec_name") or ""
    return codecs


def is_browser_playable(path: Path) -> bool:
    """Whether a browser <video> element should be able to play the file as-is."""
    if path.suffix.lower() not in BROWSER_CONTAINERS:
        return False
    codecs = probe_stream_codecs(path)
    if codecs.get("video") not in BROWSER_VIDEO_CODECS:
        return False
    audio_codec = codecs.get("audio")
    if audio_codec and audio_codec not in BROWSER_AUDIO_CODECS:
        return False
    return True


def transcode_to_browser_mp4(source: Path, destination: Path) -> Path:
    """Transcode a video to H.264/AAC MP4 using ffmpeg (atomic write)."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp_path = destination.with_name(
        f".{destination.stem}.{uuid4().hex}.tmp.mp4"
    )
    try:
        completed = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(source),
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "23",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                "-movflags",
                "+faststart",
                str(temp_path),
            ],
            capture_output=True,
            text=True,
            timeout=600,
            check=False,
        )
        if (
            completed.returncode != 0
            or not temp_path.is_file()
            or temp_path.stat().st_size == 0
        ):
            message = (completed.stderr or "").strip()[-500:] or "ffmpeg 转码失败"
            raise RuntimeError(message)
        temp_path.replace(destination)
        return destination
    finally:
        temp_path.unlink(missing_ok=True)


def ensure_browser_preview(source: Path, preview_path: Path) -> Path:
    """Return a browser-playable file, creating a cached H.264 preview if needed.

    The original uploaded file is kept untouched so experiments keep processing
    the source video. If transcoding fails the original is returned as a
    fallback so the endpoint still responds.
    """
    if is_browser_playable(source):
        return source
    if preview_path.is_file() and preview_path.stat().st_size > 0:
        return preview_path
    try:
        return transcode_to_browser_mp4(source, preview_path)
    except Exception as exc:  # noqa: BLE001 - fall back to the original file
        logger.warning(
            "Failed to transcode %s for browser preview: %s", source, exc
        )
        return source
