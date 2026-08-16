"""Tests for src.gui.log_view: LogView QPlainTextEdit."""
import re

from src.gui.log_view import LogView


def test_append_log(app):
    view = LogView()
    view.append_log("hello")

    text = view.toPlainText()
    assert "hello" in text
    # Timestamp pattern like [HH:MM:SS]
    assert re.search(r"\[\d{2}:\d{2}:\d{2}\]", text) is not None


def test_readonly(app):
    view = LogView()
    assert view.isReadOnly() is True