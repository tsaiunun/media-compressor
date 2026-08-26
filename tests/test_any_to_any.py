"""Any-to-any conversion matrix: every source container x target container.

Video: 3 source containers (mp4/mov/mkv) x 3 target containers = 9 combos.
Image: 2 source formats (png/jpg) x 2 output formats (png/jpg) = 4 combos.

Each combo runs the real pipeline (ffmpeg / Pillow) with real dummy files
and asserts the output exists, is a valid media file, the old name is gone
when the name changed, and no _tmp files are left behind.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from src.models import FileItem, Settings
from src.pipeline import run_pipeline
from tests.test_replace_scenarios import (
    assert_no_tmp_leftovers,
    assert_valid_image,
    assert_valid_video,
    make_image,
    make_video,
)

SRC_CONTAINERS = ["mp4", "mov", "mkv"]
DST_CONTAINERS = ["mp4", "mov", "mkv"]


@pytest.fixture(scope="module")
def source_videos(tmp_path_factory) -> dict[str, Path]:
    """Generate one real dummy video per source container (once per module)."""
    d = tmp_path_factory.mktemp("sources")
    vids: dict[str, Path] = {}
    for ext in SRC_CONTAINERS:
        p = d / f"src.{ext}"
        make_video(p)
        vids[ext] = p
    return vids


@pytest.mark.parametrize("src_ext,dst_ext",
                         [(s, d) for s in SRC_CONTAINERS for d in DST_CONTAINERS])
def test_video_any_to_any(tmp_path, source_videos, src_ext, dst_ext):
    src = tmp_path / f"clip.{src_ext}"
    shutil.copyfile(source_videos[src_ext], src)
    items = [FileItem(path=src, kind="video", size=src.stat().st_size)]
    s = Settings(
        video_codec="libx264", container=dst_ext, quality="balanced",
        mode="crf", skip_larger=False, backup=False,
        video_workers=1, image_workers=1,
    )
    result = run_pipeline(items, s, progress_cb=lambda a, b: None,
                          log_cb=lambda m: None)

    assert result["success"] == 1 and result["failed"] == 0, \
        f"{src_ext}->{dst_ext} failed: {result}"
    final = tmp_path / f"clip.{dst_ext}"
    assert final.exists(), f"{src_ext}->{dst_ext}: output file missing"
    assert_valid_video(final)
    if src_ext != dst_ext:
        assert not src.exists(), f"{src_ext}->{dst_ext}: old name still there"
    assert items[0].path == final
    assert_no_tmp_leftovers(tmp_path)


@pytest.mark.parametrize("src_fmt,dst_out",
                         [("png", "png"), ("png", "jpg"),
                          ("jpg", "png"), ("jpg", "jpg")])
def test_image_any_to_any(tmp_path, src_fmt, dst_out):
    src = tmp_path / f"photo.{src_fmt}"
    make_image(src, "PNG" if src_fmt == "png" else "JPEG")
    items = [FileItem(path=src, kind="image", size=src.stat().st_size)]
    s = Settings(
        image_out=dst_out, image_quality=90, skip_larger=False, backup=False,
        video_workers=1, image_workers=1,
    )
    result = run_pipeline(items, s, progress_cb=lambda a, b: None,
                          log_cb=lambda m: None)

    assert result["success"] == 1 and result["failed"] == 0, \
        f"png/jpg {src_fmt}->{dst_out} failed: {result}"
    final = tmp_path / f"photo.{dst_out}"
    assert final.exists(), f"{src_fmt}->{dst_out}: output file missing"
    assert_valid_image(final, "PNG" if dst_out == "png" else "JPEG")
    if src_fmt != dst_out:
        assert not src.exists(), f"{src_fmt}->{dst_out}: old name still there"
    assert items[0].path == final
    assert_no_tmp_leftovers(tmp_path)
