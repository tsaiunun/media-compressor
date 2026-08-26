"""Tests for src.video_worker: compress_video (Popen + forceful cancel)."""
from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from src.cancel import CancelledError
from src.video_worker import compress_video


class _FakeProc:
    """Minimal stand-in for subprocess.Popen's return value."""

    def __init__(self, returncode: int = 0, stderr: bytes = b"",
                 hang_until_killed: bool = False):
        self.returncode = returncode
        self._stderr = stderr
        self.killed = False
        # When True, poll() reports "still running" until kill() is called.
        self._hang_until_killed = hang_until_killed

    def poll(self):
        if self._hang_until_killed and not self.killed:
            return None
        return self.returncode

    def wait(self):
        return self.returncode

    def kill(self):
        self.killed = True
        if self._hang_until_killed:
            self.returncode = -9

    def communicate(self):
        return (b"", self._stderr)


def _patch_popen(proc: _FakeProc):
    return mock.patch("src.video_worker.subprocess.Popen",
                      return_value=proc)


def _common_kwargs() -> dict[str, Any]:
    return dict(
        src=Path("in.mp4"),
        dst=Path("out.mp4"),
        ffmpeg_path="/usr/bin/ffmpeg",
        codec="h264_nvenc",
        container="mp4",
        crf=23,
        audio_codec="aac",
    )


def test_compress_video_success():
    proc = _FakeProc(returncode=0)
    with _patch_popen(proc) as popen:
        compress_video(**_common_kwargs())
    popen.assert_called_once()
    cmd = popen.call_args[0][0]
    assert cmd[0] == "/usr/bin/ffmpeg"
    assert "h264_nvenc" in cmd
    assert proc.killed is False


def test_compress_video_failure():
    proc = _FakeProc(returncode=1, stderr=b"error: unsupported codec")
    with _patch_popen(proc):
        with pytest.raises(RuntimeError, match="unsupported codec"):
            compress_video(**_common_kwargs())
    assert proc.killed is False


def test_cmd_uses_ffmpeg_path():
    proc = _FakeProc(returncode=0)
    kw = _common_kwargs()
    kw["ffmpeg_path"] = "/custom/ffmpeg"
    with _patch_popen(proc) as popen:
        compress_video(**kw)
    cmd = popen.call_args[0][0]
    assert cmd[0] == "/custom/ffmpeg"
    assert cmd[0] != "ffmpeg"


def test_cancel_before_start_kills_immediately():
    """A pre-set cancel event must kill ffmpeg and raise CancelledError."""
    proc = _FakeProc(returncode=0, hang_until_killed=True)
    cancel = threading.Event()
    cancel.set()
    with _patch_popen(proc):
        t0 = time.monotonic()
        with pytest.raises(CancelledError):
            compress_video(**_common_kwargs(), cancel_event=cancel)
        elapsed = time.monotonic() - t0
    assert proc.killed is True
    assert elapsed < 1.0  # no long wait


def test_cancel_during_run_kills_inflight():
    """Cancel while ffmpeg is running: killed promptly, CancelledError."""
    proc = _FakeProc(returncode=0, hang_until_killed=True)
    cancel = threading.Event()

    def _cancel_later():
        time.sleep(0.3)
        cancel.set()

    t = threading.Thread(target=_cancel_later)
    t.start()
    with _patch_popen(proc):
        t0 = time.monotonic()
        with pytest.raises(CancelledError):
            compress_video(**_common_kwargs(), cancel_event=cancel)
        elapsed = time.monotonic() - t0
    t.join()
    assert proc.killed is True
    assert elapsed < 2.0


def test_cancel_after_completion_is_not_an_error():
    """If ffmpeg finished before the cancel event was set, it's a success."""
    proc = _FakeProc(returncode=0)  # poll() immediately reports done
    cancel = threading.Event()
    cancel.set()  # set, but the process already exited
    with _patch_popen(proc):
        compress_video(**_common_kwargs(), cancel_event=cancel)  # no raise
    assert proc.killed is False


def test_no_cancel_event_completes_normally():
    proc = _FakeProc(returncode=0)
    with _patch_popen(proc):
        compress_video(**_common_kwargs(), cancel_event=None)
    assert proc.killed is False


@pytest.mark.skipif(
    __import__("shutil").which("ffmpeg") is None, reason="ffmpeg not installed")
def test_real_ffmpeg_forceful_cancel(tmp_path):
    """Integration: a real long transcode is killed within seconds of cancel."""
    import subprocess
    src = tmp_path / "long.mp4"
    # 60s of 720p with a slow preset — encoding takes ~7s, comfortably
    # longer than the cancel delay below (a 320x240 clip encodes in <1s
    # and would race the cancel).
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc=duration=60:size=1280x720:rate=30",
         "-c:v", "libx264", "-preset", "slow", str(src)],
        capture_output=True, check=True,
    )
    dst = tmp_path / "out.mp4"
    cancel = threading.Event()
    err: dict = {}

    def _run():
        try:
            compress_video(
                src=src, dst=dst,
                ffmpeg_path=__import__("shutil").which("ffmpeg"),
                codec="libx264", container="mp4", crf=23,
                audio_codec=None, preset="slow",
                cancel_event=cancel,
            )
        except CancelledError:
            err["cancelled"] = True
        except Exception as e:  # record any other failure for the assertion
            err["error"] = repr(e)

    t = threading.Thread(target=_run)
    t0 = time.monotonic()
    t.start()
    time.sleep(1.5)  # let ffmpeg get going
    cancel.set()
    t.join(timeout=8)
    elapsed = time.monotonic() - t0
    assert not t.is_alive(), "ffmpeg was not killed by the cancel"
    assert err.get("cancelled") is True, f"no CancelledError: {err}"
    assert elapsed < 8, f"cancel took too long: {elapsed:.1f}s"
