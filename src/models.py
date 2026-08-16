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
    mode: str = "crf"  # "crf" / "bitrate" / "percent"
    target_bitrate: int = 8  # Mbps (bitrate mode)
    target_percent: int = 50  # % of original (percent mode)
    image_out: str = "keep"  # "keep" / "png" / "jpg"
    image_quality: int = 95
    png_lossy: int = 0  # 0 = lossless; 1-9 = quantize (lossy)
    video_workers: int = 3
    image_workers: int = 16
    backup: bool = True
    recursive: bool = True
    skip_larger: bool = True  # 壓縮結果不比原檔小就跳過替換
    remove_metadata: bool = True  # 圖片移除 EXIF/XMP 等 metadata
    include_video: bool = True  # 跳過影片
    include_image: bool = True  # 跳過圖片
    ext_filter: str = ""  # 副檔名過濾，逗號分隔（如 ".png,.jpg"），空 = 全部