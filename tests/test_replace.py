"""Tests for src.replace: atomic in-place file replacement."""
from pathlib import Path
from unittest.mock import patch

import pytest

from src.replace import replace_inplace


def test_replace_same_ext(tmp_path):
    dest = tmp_path / "video.mp4"
    dest.write_text("orig")
    tmp = tmp_path / "video.mp4.tmp"
    tmp.write_text("compressed")

    result = replace_inplace(tmp, dest)

    assert result == dest
    assert dest.read_text() == "compressed"
    assert not tmp.exists()


def test_replace_new_ext(tmp_path):
    dest = tmp_path / "video.mp4"
    dest.write_text("orig")
    tmp = tmp_path / "video.mp4.tmp"
    tmp.write_text("new")

    result = replace_inplace(tmp, dest, new_ext=".mkv")

    assert result == dest.with_suffix(".mkv")
    assert (tmp_path / "video.mkv").read_text() == "new"
    assert not dest.exists()
    assert not tmp.exists()


def test_replace_failure(tmp_path):
    dest = tmp_path / "video.mp4"
    dest.write_text("orig")
    tmp = tmp_path / "video.mp4.tmp"  # does not exist

    with pytest.raises(OSError):
        replace_inplace(tmp, dest)

    assert dest.read_text() == "orig"


def test_cleanup_on_failure(tmp_path):
    dest = tmp_path / "video.mp4"
    dest.write_text("orig")
    tmp = tmp_path / "video.mp4.tmp"
    tmp.write_text("new")

    with patch("src.replace.os.replace", side_effect=OSError("boom")):
        with pytest.raises(OSError, match="boom"):
            replace_inplace(tmp, dest)

    assert not tmp.exists()
    assert dest.read_text() == "orig"