"""File backup for Media Compressor: copy files into a __backup__ mirror."""
from __future__ import annotations

import shutil
from pathlib import Path

_BACKUP_DIR = "__backup__"


def backup_file(src: Path) -> Path:
    """Back up ``src`` into a ``__backup__`` folder next to it.

    The destination is ``src.parent / __backup__ / <src.name>``. Parent
    directories are created as needed and the copy preserves metadata via
    ``shutil.copy2``. Returns the backup destination path.

    Using the file's own parent (not an external root) makes this work even
    when files span multiple drives / folders.
    """
    backup_dest = src.parent / _BACKUP_DIR / src.name
    backup_dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, backup_dest)
    return backup_dest