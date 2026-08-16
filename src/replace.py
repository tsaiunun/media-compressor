"""Atomic in-place file replacement for Media Compressor."""
from __future__ import annotations

import os
from pathlib import Path


def replace_inplace(tmp: Path, dest: Path, new_ext: str | None = None) -> Path:
    """Atomically replace ``dest`` with ``tmp``.

    - new_ext is None: os.replace(tmp, dest); returns dest.
    - new_ext is not None: os.replace(tmp, dest.with_suffix(new_ext)),
      then removes the original dest; returns the new path.
    - On failure: cleans up tmp (if present) and re-raises; dest untouched.
    """
    try:
        if new_ext is None:
            os.replace(tmp, dest)
            return dest
        new_path = dest.with_suffix(new_ext)
        os.replace(tmp, new_path)
        dest.unlink()
        return new_path
    except OSError:
        if tmp.exists():
            tmp.unlink()
        raise