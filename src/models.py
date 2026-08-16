"""Constants and dataclasses for Media Compressor."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

# Video CRF presets (NVENC uses -cq, CPU encoders use -crf).
QUALITY_PRESETS = {
    "high":     {"h264": 18, "hevc": 20, "av1": 25},
    "balanced": {"h264": 23, "hevc": 24, "av1": 30},
    "smallest": {"h264": 28, "hevc": 28, "av1": 35},
}

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".flv",
              ".wmv", ".mpg", ".mpeg", ".ts", ".m2ts", ".3gp"}

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".gif", ".heic"}


@dataclass
class FileItem:
    path: Path
    kind: str  # "video" / "image" / "unknown"
    size: int  # bytes
    status: str = "pending"  # "pending" / "processing" / "done" / "failed"


@dataclass
class Settings:
    video_codec: str = "h264_nvenc"
    container: str = "keep"  # "keep" / "mp4" / "mov" / "mkv"
    quality: str = "balanced"  # key into QUALITY_PRESETS
    image_out: str = "keep"  # "keep" / "png" / "jpg"
    image_quality: int = 85
    video_workers: int = 3
    image_workers: int = 16
    backup: bool = True
    recursive: bool = True