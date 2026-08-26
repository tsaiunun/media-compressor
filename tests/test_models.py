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
    assert s.backup is False  # 預設不備份
    assert s.remove_metadata is False  # 預設不移除 metadata
    assert s.quality == "balanced"
    assert s.output_template == ""
    assert s.custom_crf_enabled is False
    assert s.encoder_preset == "medium"
    assert s.audio_bitrate == 192
    assert s.max_height == 0