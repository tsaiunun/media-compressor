"""Recursive file scanning and classification for Media Compressor."""
from __future__ import annotations

import os
from pathlib import Path

from src.models import VIDEO_EXTS, IMAGE_EXTS, FileItem

_BACKUP_DIR = "__backup__"
_TEST_DIR = "__test_output__"
_SKIP_DIRS = {_BACKUP_DIR, _TEST_DIR}
# Temp files written by the pipeline during compression (e.g. 0004_tmp.png).
# Orphans from interrupted runs must never be picked up as sources — they
# collide with the live temp file of the same name.
_TMP_MARKER = "_tmp"


def _is_tmp(name: str) -> bool:
    """True if the filename is one of our temp files (stem ends with _tmp)."""
    return Path(name).stem.endswith(_TMP_MARKER)


def _classify(suffix: str) -> str:
    if suffix in VIDEO_EXTS:
        return "video"
    if suffix in IMAGE_EXTS:
        return "image"
    return "unknown"


def scan_folder(root: Path, recursive: bool = True) -> list[FileItem]:
    """Scan ``root`` for media files and return classified FileItems.

    - recursive=True walks all subdirectories; False only scans files
      directly in root.
    - Directories named ``__backup__`` / ``__test_output__`` are skipped.
    - Hidden files (name starting with ".") are excluded.
    - Temp files (stem ending with ``_tmp``, e.g. 0004_tmp.png) are
      excluded — orphans from interrupted runs must never be re-processed.
    - Results are sorted by absolute path for determinism.
    """
    root = Path(root)
    items: list[FileItem] = []

    if not recursive:
        for entry in root.iterdir():
            if entry.is_dir():
                continue
            if entry.name.startswith("."):
                continue
            if _is_tmp(entry.name):
                continue
            items.append(_make_item(entry))
    else:
        for dirpath, dirnames, filenames in os.walk(root):
            # Prune backup dirs in-place so os.walk won't descend into them.
            dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS]
            for name in filenames:
                if name.startswith("."):
                    continue
                if _is_tmp(name):
                    continue
                items.append(_make_item(Path(dirpath) / name))

    items.sort(key=lambda item: item.path)
    return items


def _make_item(path: Path) -> FileItem:
    path = path.resolve()
    suffix = path.suffix.lower()
    size = path.stat().st_size
    return FileItem(path=path, kind=_classify(suffix), size=size)