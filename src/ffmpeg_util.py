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


def probe(path: Path, timeout: int = 120) -> dict:
    """Probe a media file and return its audio/video codec names.

    Returns a dict with keys "audio_codec" and "video_codec" (each a codec
    name string or None when no such stream exists). Raises RuntimeError if
    ffprobe fails or hangs past ``timeout`` seconds (a stuck ffprobe must
    fail the file, not the whole run).
    """
    cmd = [
        "ffprobe", "-v", "quiet",
        "-print_format", "json", "-show_streams",
        str(path),
    ]
    # bytes + explicit UTF-8 decode: ffprobe emits UTF-8 JSON, but on
    # Traditional-Chinese Windows text=True would use cp950 and crash.
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"ffprobe timed out for {path} after {timeout}s")
    if result.returncode != 0:
        raise RuntimeError(
            f"ffprobe failed for {path}: "
            f"{result.stderr.decode('utf-8', errors='replace').strip()}"
        )
    data = json.loads(result.stdout.decode("utf-8", errors="replace"))
    audio_codec = None
    video_codec = None
    video_bitrate = None
    for stream in data.get("streams", []):
        codec_type = stream.get("codec_type")
        if codec_type == "audio" and audio_codec is None:
            audio_codec = stream.get("codec_name")
        elif codec_type == "video" and video_codec is None:
            video_codec = stream.get("codec_name")
            br = stream.get("bit_rate")
            if br:
                video_bitrate = int(br)
    return {
        "audio_codec": audio_codec,
        "video_codec": video_codec,
        "video_bitrate": video_bitrate,  # bits/s or None
    }


def build_video_cmd(
    input: Path,
    output: Path,
    codec: str,
    container: str,
    crf: int,
    audio_codec: str | None,
    mode: str = "crf",
    target_bitrate_k: int | None = None,
    preset: str = "medium",
    audio_bitrate: int = 192,
    max_height: int = 0,
) -> list[str]:
    """Build the ffmpeg command list for transcoding a video file.

    mode: "crf" (quality-based) or "bitrate" (target bitrate).
    target_bitrate_k: target video bitrate in kbps (only for bitrate mode).
    preset: x264/x265 speed preset (ultrafast..veryslow); ignored for NVENC.
    audio_bitrate: audio bitrate in kbps when the audio must be re-encoded.
    max_height: 0 = no limit; otherwise scale down (never up) to this height.
    """
    cmd = ["ffmpeg", "-y"]
    # CUDA hwaccel decode only for NVENC codecs: CPU codecs must work on
    # machines without a free/available GPU (forcing -hwaccel cuda makes
    # ffmpeg fail with CUDA_ERROR_OUT_OF_MEMORY when the GPU is busy).
    if codec in _NVENC:
        cmd += ["-hwaccel", "cuda", "-hwaccel_output_format", "cuda"]
    cmd += ["-i", str(input)]

    # Video encoder.
    if mode == "bitrate" and target_bitrate_k is not None:
        # Bitrate mode: use -b:v instead of -cq/-crf
        if codec in _NVENC:
            cmd += [
                "-c:v", codec,
                "-b:v", f"{target_bitrate_k}k",
                "-maxrate", f"{int(target_bitrate_k * 1.5)}k",
                "-bufsize", f"{target_bitrate_k * 2}k",
                "-preset", "p4",
            ]
        elif codec in _CPU:
            encoder, _default_preset = _CPU[codec]
            cmd += [
                "-c:v", encoder,
                "-b:v", f"{target_bitrate_k}k",
                "-maxrate", f"{int(target_bitrate_k * 1.5)}k",
                "-bufsize", f"{target_bitrate_k * 2}k",
                "-preset", preset,
            ]
        else:
            raise ValueError(f"Unsupported video codec: {codec}")
    else:
        # CRF mode (default)
        if codec in _NVENC:
            cmd += [
                "-c:v", codec,
                "-rc", "vbr", "-cq", str(crf), "-b:v", "0",
                "-preset", "p4",
            ]
        elif codec in _CPU:
            encoder, _default_preset = _CPU[codec]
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
        cmd += ["-c:a", "aac", "-b:a", f"{audio_bitrate}k"]

    # Map first video + optional audio stream.
    cmd += ["-map", "0:v:0", "-map", "0:a?"]

    # Optional downscale (never upscale): height = min(source, max_height),
    # width auto (kept even). The comma in min() must be escaped for the
    # filtergraph parser.
    if max_height and max_height > 0:
        cmd += ["-vf", f"scale=-2:min(ih\,{max_height})"]

    # Container-specific flags.
    if target_container in ("mp4", "mov"):
        cmd += ["-movflags", "+faststart"]

    cmd += [str(output)]
    return cmd