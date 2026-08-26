"""Tests for src.gui.main_window and src.app."""
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QFrame, QPushButton, QScrollArea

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


def _button_by_text(win, text: str):
    for b in win.findChildren(QPushButton):
        if b.text() == text:
            return b
    raise AssertionError(f"no button with text {text!r} found")


def _window_coords(win, btn):
    """Button top-left in window coordinates (geometry() is parent-relative)."""
    return btn.mapTo(win, btn.pos())


def test_action_bar_buttons_visible(window, app):
    """All three action buttons must be visible at a normal window size.

    Regression: the old layout let the tall settings form push the button
    row off-screen (buttons 'disappeared' once compression started).
    """
    window.resize(900, 640)
    window.show()
    app.processEvents()
    for name in ("Compress", "Test levels", "Cancel"):
        btn = _button_by_text(window, name)
        assert btn.height() > 0, f"{name} button squashed to 0px"
        top = _window_coords(window, btn)
        assert 0 <= top.y() and top.y() + btn.height() <= window.height(), (
            f"{name} button outside the visible window area "
            f"(top={top.y()}, bottom={top.y() + btn.height()}, "
            f"window={window.height()})"
        )


def test_settings_panel_is_scrollable(window):
    """The settings form must live in a scroll area so it can never force
    the window (and its bottom controls) off-screen."""
    from PySide6.QtWidgets import QScrollArea
    scrolls = window.findChildren(QScrollArea)
    assert any(s.widget() is window.settings_panel for s in scrolls), (
        "settings panel is not wrapped in a QScrollArea"
    )


def test_window_min_height_reasonable(window):
    """The window's minimum height must fit on a normal screen (< 700px)."""
    assert window.minimumSizeHint().height() < 700


def test_buttons_visible_after_run_start(window, app):
    """Buttons must stay visible while a run is in progress (the state
    _on_compress sets: Compress/Test disabled, Cancel enabled)."""
    window._on_files_loaded([
        FileItem(path=Path("a.mp4"), kind="video", size=1234),
    ])
    window.compress_button.setEnabled(False)
    window.test_button.setEnabled(False)
    window.cancel_button.setEnabled(True)
    window.resize(900, 640)
    window.show()
    app.processEvents()
    for name in ("Compress", "Test levels", "Cancel"):
        btn = _button_by_text(window, name)
        assert btn.height() > 0, f"{name} button squashed to 0px"
        top = _window_coords(window, btn)
        assert top.y() + btn.height() <= window.height(), (
            f"{name} button below the visible window area "
            f"(bottom={top.y() + btn.height()}, window={window.height()})"
        )