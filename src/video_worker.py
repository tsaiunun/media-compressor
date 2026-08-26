"""Video transcoding worker wrapping the ffmpeg subprocess."""
from __future__ import annotations

import subprocess
from pathlib import Path

from src.ffmpeg_util import build_video_cmd


def compress_video(
    src: Path,
    dst: Path,
    ffmpeg_path: str,
    codec: str,
    container: str,
    crf: int,
    audio_codec: str | None,
    mode: str = "crf",
    target_bitrate_k: int | None = None,
    preset: str = "medium",
    audio_bitrate: int = 192,
    max_height: int = 0,
) -> None:
    """Transcode ``src`` to ``dst`` using ffmpeg.

    Builds the command via :func:`src.ffmpeg_util.build_video_cmd`, swaps the
    leading ``ffmpeg`` token for ``ffmpeg_path``, and runs it. Raises
    ``RuntimeError`` with the tail of stderr when ffmpeg exits non-zero.
    """
    cmd = build_video_cmd(
        src, dst, codec, container, crf, audio_codec,
        mode=mode, target_bitrate_k=target_bitrate_k,
        preset=preset, audio_bitrate=audio_bitrate, max_height=max_height,
    )
    cmd[0] = ffmpeg_path
    # NOTE: capture as bytes and decode with errors="replace" — ffmpeg emits
    # UTF-8, but on Traditional-Chinese Windows the locale codec is cp950 and
    # text=True would raise UnicodeDecodeError, killing the stderr reader
    # thread and deadlocking the pipe (no output file produced).
    result = subprocess.run(cmd, capture_output=True)
    stderr = result.stderr.decode("utf-8", errors="replace")
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {stderr[-500:]}")