"""Tests for src.gui.main_window and src.app."""
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QFrame, QPushButton

from src.models import FileItem


@pytest.fixture(scope="module")
def app():
    from src.app import create_app
    return create_app()


@pytest.fixture
def window(app):
    from src.gui.main_window import MainWindow
    win = MainWindow()
    yield win
    win.close()
    win.deleteLater()


def _find_compress_button(win) -> QPushButton:
    for b in win.findChildren(QPushButton):
        if "Compress" in b.text():
            return b
    raise AssertionError("no Compress button found")


def test_window_creates(window):
    assert window is not None
    assert "Media Compressor" in window.windowTitle()


def test_drop_area_exists(window):
    frames = [
        f for f in window.findChildren(QFrame)
        if f is not window and f.acceptDrops()
    ]
    assert frames, "no drop-accepting QFrame found"


def test_compress_button_disabled_initially(window):
    assert not _find_compress_button(window).isEnabled()


def test_files_loaded_enables_button(window):
    window._on_files_loaded([
        FileItem(path=Path("a.mp4"), kind="video", size=1234),
    ])
    assert _find_compress_button(window).isEnabled()


def test_no_files_keeps_disabled(window):
    window._on_files_loaded([])
    assert not _find_compress_button(window).isEnabled()