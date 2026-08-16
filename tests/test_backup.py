"""Tests for src.backup: file backup preserving folder structure."""
from pathlib import Path

from src.backup import backup_file


def _touch(p: Path, content: bytes = b"x") -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(content)
    return p


def test_backup_creates_file(tmp_path):
    root = tmp_path
    src = _touch(root / "a" / "b.mp4", content=b"hello")

    dest = backup_file(src, root)

    assert dest.exists()
    assert dest.read_bytes() == b"hello"
    assert dest == root / "__backup__" / "a" / "b.mp4"


def test_backup_preserves_structure(tmp_path):
    root = tmp_path
    src = _touch(root / "x" / "y" / "z.png", content=b"img")

    dest = backup_file(src, root)

    assert dest == root / "__backup__" / "x" / "y" / "z.png"
    assert dest.exists()


def test_backup_returns_path(tmp_path):
    root = tmp_path
    src = _touch(root / "a" / "b.mp4", content=b"hello")

    dest = backup_file(src, root)

    assert isinstance(dest, Path)
    assert dest.is_absolute()
    assert dest == root / "__backup__" / "a" / "b.mp4"