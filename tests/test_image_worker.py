"""Tests for src.image_worker: image compression via Pillow."""
from pathlib import Path

import PIL.Image
import pytest

from src.image_worker import compress_image


def _make_rgb(size=(100, 100)):
    return PIL.Image.new("RGB", size, (200, 30, 30))


def test_jpg_compression(tmp_path: Path):
    src = tmp_path / "src.jpg"
    dst = tmp_path / "dst.jpg"
    _make_rgb().save(src, "JPEG", quality=95)

    compress_image(src, dst, out_format="jpg", quality=50)

    assert dst.exists()
    assert dst.stat().st_size < src.stat().st_size
    with PIL.Image.open(dst) as img:
        assert img.format == "JPEG"


def test_png_lossless(tmp_path: Path):
    src = tmp_path / "src.png"
    dst = tmp_path / "dst.png"
    _make_rgb().save(src, "PNG")

    compress_image(src, dst, out_format="png", quality=90)

    assert dst.exists()
    with PIL.Image.open(dst) as img:
        assert img.format == "PNG"
        assert img.size == (100, 100)


def test_rgba_to_jpg(tmp_path: Path):
    src = tmp_path / "src.png"
    dst = tmp_path / "dst.jpg"
    rgba = PIL.Image.new("RGBA", (100, 100), (0, 128, 255, 128))
    rgba.save(src, "PNG")

    compress_image(src, dst, out_format="jpg", quality=80)

    assert dst.exists()
    with PIL.Image.open(dst) as img:
        assert img.format == "JPEG"
        assert img.mode == "RGB"


def test_keep_format(tmp_path: Path):
    src = tmp_path / "src.png"
    dst = tmp_path / "dst.png"
    _make_rgb().save(src, "PNG")

    compress_image(src, dst, out_format="keep", quality=90)

    assert dst.exists()
    with PIL.Image.open(dst) as img:
        assert img.format == "PNG"


def test_webp(tmp_path: Path):
    src = tmp_path / "src.webp"
    dst = tmp_path / "dst.webp"
    _make_rgb().save(src, "WEBP")

    compress_image(src, dst, out_format="webp", quality=70)

    assert dst.exists()
    with PIL.Image.open(dst) as img:
        assert img.format == "WEBP"


def test_unknown_out_format_raises(tmp_path: Path):
    src = tmp_path / "src.png"
    dst = tmp_path / "dst.png"
    _make_rgb().save(src, "PNG")

    with pytest.raises(ValueError):
        compress_image(src, dst, out_format="tiff", quality=90)


def _make_png_with_metadata(path: Path) -> None:
    """Save a PNG with tEXt metadata (artist/source), like gallery-dl output."""
    import PIL.PngImagePlugin
    img = _make_rgb()
    pnginfo = PIL.PngImagePlugin.PngInfo()
    pnginfo.add_text("artist", "TESTARTIST")
    pnginfo.add_text("source", "https://example.com/123")
    img.save(path, "PNG", pnginfo=pnginfo)


def test_remove_metadata_png(tmp_path: Path):
    """PNG tEXt metadata (artist/source) should be stripped."""
    src = tmp_path / "src.png"
    dst = tmp_path / "dst.png"
    _make_png_with_metadata(src)

    # Sanity: source actually has tEXt metadata
    with PIL.Image.open(src) as s:
        assert s.info.get("artist") == "TESTARTIST"
        assert s.info.get("source") == "https://example.com/123"

    compress_image(src, dst, out_format="png", quality=90,
                   remove_metadata=True)

    with PIL.Image.open(dst) as d:
        assert d.info.get("artist") is None
        assert d.info.get("source") is None


def test_keep_metadata_default(tmp_path: Path):
    """Without remove_metadata, PNG tEXt is preserved."""
    src = tmp_path / "src.png"
    dst = tmp_path / "dst.png"
    _make_png_with_metadata(src)

    compress_image(src, dst, out_format="png", quality=90)

    with PIL.Image.open(dst) as d:
        assert d.info.get("artist") == "TESTARTIST"


def test_png_lossy_smaller(tmp_path: Path):
    """A lossy (quantized) PNG should be smaller than the lossless source
    for a colorful image, and still be a valid PNG."""
    import random
    src = tmp_path / "src.png"
    dst = tmp_path / "dst.png"
    # Colorful noise image: many colors, compresses poorly as lossless PNG.
    random.seed(42)
    img = PIL.Image.new("RGB", (120, 120))
    img.putdata([(random.randrange(256), random.randrange(256),
                 random.randrange(256)) for _ in range(120 * 120)])
    img.save(src, "PNG")

    # Lossless baseline
    base = tmp_path / "base.png"
    compress_image(src, base, "png", 90)
    # Lossy strength 9 (fewest colors)
    compress_image(src, dst, "png", 90, png_lossy=9)

    assert dst.exists()
    with PIL.Image.open(dst) as d:
        assert d.format == "PNG"
    # Strong quantization should shrink the file.
    assert dst.stat().st_size < base.stat().st_size