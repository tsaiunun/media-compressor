"""ffmpeg/ffprobe helpers for Media Compressor."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

# Audio codecs each target container can carry without re-encoding.
SUPPORTED_AUDIO = {
    "mp4": {"aac", "ac3", "mp3", "alac"},
    "mov": {"aac", "ac3", "mp3", "alac"},
    "mkv": {"aac", "ac3", "opus", "vorbis", "flac", "mp3"},
}

# Video encoder flags per codec. NVENC uses -cq; CPU encoders use -crf.
_NVENC = {
    "h264_nvenc": "h264_nvenc",
    "hevc_nvenc": "hevc_nvenc",
    "av1_nvenc": "av1_nvenc",
}
_CPU = {
    "libx264": ("libx264", "medium"),
    "libx265": ("libx265", "medium"),
    "libsvtav1": ("libsvtav1", "4"),
}


def find_ffmpeg() -> str | None:
    """Return the ffmpeg executable path from PATH, or None if absent."""
    return shutil.which("ffmpeg")


def probe(path: Path) -> dict:
    """Probe a media file and return its audio/video codec names.

    Returns a dict with keys "audio_codec" and "video_codec" (each a codec
    name string or None when no such stream exists). Raises RuntimeError if
    ffprobe fails.
    """
    cmd = [
        "ffprobe", "-v", "quiet",
        "-print_format", "json", "-show_streams",
        str(path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(
            f"ffprobe failed for {path}: {result.stderr.strip()}"
        )
    data = json.loads(result.stdout)
    audio_codec = None
    video_codec = None
    for stream in data.get("streams", []):
        codec_type = stream.get("codec_type")
        if codec_type == "audio" and audio_codec is None:
            audio_codec = stream.get("codec_name")
        elif codec_type == "video" and video_codec is None:
            video_codec = stream.get("codec_name")
    return {"audio_codec": audio_codec, "video_codec": video_codec}


def build_video_cmd(
    input: Path,
    output: Path,
    codec: str,
    container: str,
    crf: int,
    audio_codec: str | None,
) -> list[str]:
    """Build the ffmpeg command list for transcoding a video file."""
    cmd = [
        "ffmpeg", "-y",
        "-hwaccel", "cuda", "-hwaccel_output_format", "cuda",
        "-i", str(input),
    ]

    # Video encoder.
    if codec in _NVENC:
        cmd += [
            "-c:v", codec,
            "-rc", "vbr", "-cq", str(crf), "-b:v", "0",
            "-preset", "p4",
        ]
    elif codec in _CPU:
        encoder, preset = _CPU[codec]
        cmd += ["-c:v", encoder, "-crf", str(crf), "-preset", preset]
    else:
        raise ValueError(f"Unsupported video codec: {codec}")

    # Audio handling.
    target_container = (
        input.suffix.lstrip(".") if container == "keep" else container
    )
    if audio_codec is None:
        cmd += ["-an"]
    elif audio_codec in SUPPORTED_AUDIO.get(target_container, set()):
        cmd += ["-c:a", "copy"]
    else:
        cmd += ["-c:a", "aac", "-b:a", "192k"]

    # Map first video + optional audio stream.
    cmd += ["-map", "0:v:0", "-map", "0:a?"]

    # Container-specific flags.
    if target_container in ("mp4", "mov"):
        cmd += ["-movflags", "+faststart"]

    cmd += [str(output)]
    return cmd