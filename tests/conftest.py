"""Shared pytest fixtures for GUI tests (offscreen Qt)."""
import os

# Ensure the offscreen platform is used even if the env var was not set
# externally (e.g. when running pytest directly).
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication


@pytest.fixture(scope="session")
def app():
    """Return a singleton QApplication (created once per test session)."""
    application = QApplication.instance()
    if application is None:
        application = QApplication([])
    return application