"""Tests for src.video_worker: compress_video."""
from __future__ import annotations

from pathlib import Path
from unittest import mock

import pytest

from src.video_worker import compress_video


def _completed(returncode: int, stdout: bytes = b"", stderr: bytes = b""):
    return mock.Mock(
        returncode=returncode, stdout=stdout, stderr=stderr
    )


def test_compress_video_success():
    with mock.patch(
        "src.video_worker.subprocess.run",
        return_value=_completed(0),
    ) as run:
        compress_video(
            src=Path("in.mp4"),
            dst=Path("out.mp4"),
            ffmpeg_path="/usr/bin/ffmpeg",
            codec="h264_nvenc",
            container="mp4",
            crf=23,
            audio_codec="aac",
        )
    run.assert_called_once()
    cmd = run.call_args[0][0]
    assert cmd[0] == "/usr/bin/ffmpeg"
    assert "h264_nvenc" in cmd


def test_compress_video_failure():
    with mock.patch(
        "src.video_worker.subprocess.run",
        return_value=_completed(1, stderr=b"error: unsupported codec"),
    ):
        with pytest.raises(RuntimeError, match="unsupported codec"):
            compress_video(
                src=Path("in.mp4"),
                dst=Path("out.mp4"),
                ffmpeg_path="/usr/bin/ffmpeg",
                codec="h264_nvenc",
                container="mp4",
                crf=23,
                audio_codec="aac",
            )


def test_cmd_uses_ffmpeg_path():
    with mock.patch(
        "src.video_worker.subprocess.run",
        return_value=_completed(0),
    ) as run:
        compress_video(
            src=Path("in.mp4"),
            dst=Path("out.mp4"),
            ffmpeg_path="/custom/ffmpeg",
            codec="h264_nvenc",
            container="mp4",
            crf=23,
            audio_codec="aac",
        )
    cmd = run.call_args[0][0]
    assert cmd[0] == "/custom/ffmpeg"
    assert cmd[0] != "ffmpeg"