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
) -> None:
    """Transcode ``src`` to ``dst`` using ffmpeg.

    Builds the command via :func:`src.ffmpeg_util.build_video_cmd`, swaps the
    leading ``ffmpeg`` token for ``ffmpeg_path``, and runs it. Raises
    ``RuntimeError`` with the tail of stderr when ffmpeg exits non-zero.
    """
    cmd = build_video_cmd(
        src, dst, codec, container, crf, audio_codec,
        mode=mode, target_bitrate_k=target_bitrate_k,
    )
    cmd[0] = ffmpeg_path
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {result.stderr[-500:]}")