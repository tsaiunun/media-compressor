"""File backup for Media Compressor: copy files into a __backup__ mirror."""
from __future__ import annotations

import shutil
from pathlib import Path

_BACKUP_DIR = "__backup__"


def backup_file(src: Path, root: Path) -> Path:
    """Back up ``src`` into ``root / __backup__`` mirroring its relative path.

    - ``src``: the file to back up (absolute path).
    - ``root``: the root folder that was scanned (absolute path).

    The destination is ``root / __backup__ / <src relative to root>``. Parent
    directories are created as needed and the copy preserves metadata via
    ``shutil.copy2``. Returns the backup destination path.
    """
    rel = src.relative_to(root)
    backup_dest = root / _BACKUP_DIR / rel
    backup_dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, backup_dest)
    return backup_dest