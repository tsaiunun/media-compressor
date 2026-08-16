"""Tests for src.backup: file backup into __backup__ next to the file."""
from pathlib import Path

from src.backup import backup_file


def _touch(p: Path, content: bytes = b"x") -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(content)
    return p


def test_backup_creates_file(tmp_path):
    src = _touch(tmp_path / "a" / "b.mp4", content=b"hello")

    dest = backup_file(src)

    assert dest.exists()
    assert dest.read_bytes() == b"hello"
    # __backup__ is next to the file's parent
    assert dest == tmp_path / "a" / "__backup__" / "b.mp4"


def test_backup_nested(tmp_path):
    src = _touch(tmp_path / "x" / "y" / "z.png", content=b"img")

    dest = backup_file(src)

    assert dest == tmp_path / "x" / "y" / "__backup__" / "z.png"
    assert dest.exists()


def test_backup_returns_path(tmp_path):
    src = _touch(tmp_path / "a" / "b.mp4", content=b"hello")

    dest = backup_file(src)

    assert isinstance(dest, Path)
    assert dest.is_absolute()
    assert dest == tmp_path / "a" / "__backup__" / "b.mp4"


def test_backup_different_drives_simulated(tmp_path):
    """Files from different 'roots' should all work (no relative_to)."""
    src1 = _touch(tmp_path / "drive1" / "a.png", content=b"1")
    src2 = _touch(tmp_path / "drive2" / "b.png", content=b"2")

    d1 = backup_file(src1)
    d2 = backup_file(src2)

    assert d1 == tmp_path / "drive1" / "__backup__" / "a.png"
    assert d2 == tmp_path / "drive2" / "__backup__" / "b.png"
    assert d1.exists() and d2.exists()