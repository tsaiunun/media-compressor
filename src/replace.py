"""Atomic in-place file replacement for Media Compressor."""
from __future__ import annotations

import os
from pathlib import Path


def _is_same_file(a: Path, b: Path) -> bool:
    """True if ``a`` and ``b`` refer to the same file on this filesystem.

    ``os.path.normcase`` folds case on case-insensitive filesystems
    (Windows) and leaves it untouched on case-sensitive ones (POSIX), so
    the comparison matches real filesystem semantics on both:

    - Windows:  C:\\dir\\video.MP4 == C:\\dir\\video.mp4  (same file)
    - Linux:    /dir/video.MP4    != /dir/video.mp4      (two files)
    """
    if a == b:
        return True
    try:
        return (os.path.normcase(str(a.resolve()))
                == os.path.normcase(str(b.resolve())))
    except OSError:
        return False


def replace_inplace(tmp: Path, dest: Path, new_ext: str | None = None) -> Path:
    """Atomically replace ``dest`` with ``tmp``.

    - new_ext is None: os.replace(tmp, dest); returns dest.
    - new_ext is not None: os.replace(tmp, dest.with_suffix(new_ext)),
      then removes the original dest; returns the new path.
    - If new_ext equals dest's extension (exactly, or up to case on a
      case-insensitive filesystem such as Windows), the two names are the
      SAME file. Replacing tmp onto the new name and then unlinking dest
      would delete the just-compressed result. In that case the original
      is renamed to the new name first (case-only rename, content
      preserved), and only then is tmp swapped in — so a failure can
      never destroy the original data.
    - On failure: cleans up tmp (if present) and re-raises; the original
      file's content is always preserved (possibly under the new name).
    """
    try:
        if new_ext is None:
            os.replace(tmp, dest)
            return dest
        new_path = dest.with_suffix(new_ext)
        if _is_same_file(dest, new_path):
            # Same file on this filesystem (e.g. .mp4 -> .mp4 anywhere,
            # or .MP4 -> .mp4 on Windows). Never unlink here.
            if str(dest) != str(new_path):
                os.replace(dest, new_path)  # case-only rename
            os.replace(tmp, new_path)
            return new_path
        os.replace(tmp, new_path)
        dest.unlink()
        return new_path
    except OSError:
        if tmp.exists():
            tmp.unlink()
        raise
