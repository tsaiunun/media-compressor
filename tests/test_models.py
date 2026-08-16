"""Tests for src.models: constants and dataclasses."""
from pathlib import Path

from src.models import QUALITY_PRESETS, VIDEO_EXTS, IMAGE_EXTS, FileItem, Settings


def test_quality_presets_structure():
    assert set(QUALITY_PRESETS) == {"high", "balanced", "smallest"}
    for preset in QUALITY_PRESETS.values():
        assert set(preset) == {"h264", "hevc", "av1"}
        for crf in preset.values():
            assert isinstance(crf, int)


def test_video_exts():
    assert {".mp4", ".mov", ".mkv"} <= VIDEO_EXTS


def test_image_exts():
    assert {".png", ".jpg", ".webp"} <= IMAGE_EXTS


def test_fileitem_defaults():
    item = FileItem(path=Path("a.mp4"), kind="video", size=1234)
    assert item.path == Path("a.mp4")
    assert item.kind == "video"
    assert item.size == 1234
    assert item.status == "pending"


def test_settings_defaults():
    s = Settings()
    assert s.video_workers == 3
    assert s.image_workers == 16
    assert s.backup is True
    assert s.quality == "balanced"