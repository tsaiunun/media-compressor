"""Cancellation support for the compression pipeline.

The user's Cancel button sets a threading.Event. Workers that run external
processes (ffmpeg) poll the event and kill the process immediately, so a
stuck file (e.g. a locked or corrupt system file) can no longer hold the
whole run hostage.
"""
from __future__ import annotations

import threading


class CancelledError(RuntimeError):
    """Raised when in-flight processing is aborted by the user.

    Distinct from a generic failure: the file is untouched on disk and the
    item is counted as "cancelled", not "failed".
    """


def new_cancel_event() -> threading.Event:
    """A fresh event for cancelling one pipeline run."""
    return threading.Event()
