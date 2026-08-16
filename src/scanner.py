"""Recursive file scanning and classification for Media Compressor."""
from __future__ import annotations

import os
from pathlib import Path

from src.models import VIDEO_EXTS, IMAGE_EXTS, FileItem

_BACKUP_DIR = "__backup__"
_TEST_DIR = "__test_output__"
_SKIP_DIRS = {_BACKUP_DIR, _TEST_DIR}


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
    - Directories named ``__backup__`` are skipped entirely.
    - Hidden files (name starting with ".") are excluded.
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
            items.append(_make_item(entry))
    else:
        for dirpath, dirnames, filenames in os.walk(root):
            # Prune backup dirs in-place so os.walk won't descend into them.
            dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS]
            for name in filenames:
                if name.startswith("."):
                    continue
                items.append(_make_item(Path(dirpath) / name))

    items.sort(key=lambda item: item.path)
    return items


def _make_item(path: Path) -> FileItem:
    path = path.resolve()
    suffix = path.suffix.lower()
    size = path.stat().st_size
    return FileItem(path=path, kind=_classify(suffix), size=size)