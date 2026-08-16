"""Tests for src.gui.file_table: FileTable QTableWidget."""
from pathlib import Path

from src.gui.file_table import FileTable
from src.models import FileItem


def test_set_items(app):
    items = [
        FileItem(path=Path("a.mp4"), kind="video", size=1024),
        FileItem(path=Path("b.png"), kind="image", size=2048),
        FileItem(path=Path("c.txt"), kind="unknown", size=500),
    ]
    table = FileTable()
    table.set_items(items)

    assert table.rowCount() == 3
    assert table.item(0, 0).text() == "a.mp4"


def test_update_status(app):
    items = [FileItem(path=Path("a.mp4"), kind="video", size=1024)]
    table = FileTable()
    table.set_items(items)

    table.update_status(0, "done")

    assert table.item(0, 3).text() == "done"


def test_get_items(app):
    items = [
        FileItem(path=Path("a.mp4"), kind="video", size=1024),
        FileItem(path=Path("b.png"), kind="image", size=2048),
    ]
    table = FileTable()
    table.set_items(items)

    assert table.get_items() == items


def test_format_size(app):
    assert FileTable._format_size(500) == "500 B"
    assert FileTable._format_size(2048) == "2.0 KB"
    assert FileTable._format_size(5 * 1024 * 1024) == "5.0 MB"