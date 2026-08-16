"""Tests for src.scanner: recursive file scanning and classification."""
from pathlib import Path

from src.scanner import scan_folder


def _touch(p: Path, content: bytes = b"x") -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(content)
    return p


def test_recursive_scan(tmp_path):
    root = tmp_path
    _touch(root / "a.mp4")
    _touch(root / "sub" / "b.png")
    _touch(root / "sub" / "deep" / "c.jpg")

    items = scan_folder(root, recursive=True)

    assert len(items) == 3
    by_kind = {item.path.name: item.kind for item in items}
    assert by_kind["a.mp4"] == "video"
    assert by_kind["b.png"] == "image"
    assert by_kind["c.jpg"] == "image"


def test_non_recursive(tmp_path):
    root = tmp_path
    _touch(root / "a.mp4")
    _touch(root / "sub" / "b.png")
    _touch(root / "sub" / "deep" / "c.jpg")

    items = scan_folder(root, recursive=False)

    assert len(items) == 1
    assert items[0].path.name == "a.mp4"
    assert items[0].kind == "video"


def test_excludes_backup(tmp_path):
    root = tmp_path
    _touch(root / "__backup__" / "x.mp4")
    _touch(root / "y.mp4")

    items = scan_folder(root)

    assert len(items) == 1
    assert items[0].path.name == "y.mp4"


def test_excludes_hidden(tmp_path):
    root = tmp_path
    _touch(root / ".hidden.png")
    _touch(root / "visible.png")

    items = scan_folder(root)

    assert len(items) == 1
    assert items[0].path.name == "visible.png"
    assert items[0].kind == "image"


def test_unknown_type(tmp_path):
    root = tmp_path
    _touch(root / "notes.txt")

    items = scan_folder(root)

    assert len(items) == 1
    assert items[0].kind == "unknown"


def test_sorted(tmp_path):
    root = tmp_path
    # Create in non-alphabetical order.
    _touch(root / "z.mp4")
    _touch(root / "m.png")
    _touch(root / "a.jpg")

    items = scan_folder(root)

    names = [item.path.name for item in items]
    assert names == sorted(names)
    assert names == ["a.jpg", "m.png", "z.mp4"]


def test_size_and_absolute_path(tmp_path):
    root = tmp_path
    _touch(root / "a.mp4", content=b"0123456789")

    items = scan_folder(root)

    assert len(items) == 1
    item = items[0]
    assert item.size == 10
    assert item.path.is_absolute()
    assert item.path == (root / "a.mp4").resolve()