import shutil
import subprocess

import pytest

from app.services.video_io import probe_video


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="requires ffmpeg")
def test_probe_video_counts_frames_without_container_duration(tmp_path):
    path = tmp_path / "media-recorder.webm"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc=size=160x120:rate=10",
            "-t",
            "1",
            "-c:v",
            "libvpx-vp9",
            "-b:v",
            "200k",
            "-f",
            "webm",
            "-live",
            "1",
            str(path),
        ],
        check=True,
        capture_output=True,
    )

    metadata = probe_video(path)

    assert metadata["width"] == 160
    assert metadata["height"] == 120
    assert metadata["fps"] == 10
    assert metadata["frame_count"] == 10
    assert metadata["duration_ms"] == 1000
