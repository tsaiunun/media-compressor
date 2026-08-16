"""Tests for src.gui.settings_panel: SettingsPanel widget and get_settings()."""
from __future__ import annotations

import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from src.gui.settings_panel import SettingsPanel  # noqa: E402


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication(sys.argv)
    yield app


@pytest.fixture
def panel(qapp):
    return SettingsPanel()


def test_defaults(panel):
    s = panel.get_settings()
    assert s.video_codec == "h264_nvenc"
    assert s.container == "keep"
    assert s.quality == "balanced"
    assert s.image_out == "keep"
    assert s.image_quality == 95
    assert s.video_workers == 3
    assert s.image_workers == 16
    assert s.backup is True
    assert s.recursive is True


def test_change_video_codec(panel):
    panel.video_codec_combo.setCurrentIndex(2)  # NVENC AV1
    assert panel.get_settings().video_codec == "av1_nvenc"


def test_change_container(panel):
    panel.container_combo.setCurrentIndex(1)  # MP4
    assert panel.get_settings().container == "mp4"


def test_change_image_quality_slider(panel):
    panel.image_quality_slider.setValue(50)
    assert panel.get_settings().image_quality == 50


def test_uncheck_backup(panel):
    panel.backup_check.setChecked(False)
    assert panel.get_settings().backup is False