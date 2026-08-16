"""Image compression via Pillow for Media Compressor."""
from __future__ import annotations

from pathlib import Path

import PIL.Image

_SUFFIX_FORMAT = {
    ".png": "PNG",
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".webp": "WEBP",
    ".bmp": "BMP",
    ".gif": "GIF",
    ".tiff": "TIFF",
    ".tif": "TIFF",
}


def _target_format(src: Path, out_format: str) -> str:
    if out_format == "png":
        return "PNG"
    if out_format == "jpg":
        return "JPEG"
    if out_format == "webp":
        return "WEBP"
    if out_format == "keep":
        fmt = _SUFFIX_FORMAT.get(src.suffix.lower())
        if fmt is None:
            raise ValueError(f"unsupported source format: {src.suffix!r}")
        return fmt
    raise ValueError(f"unsupported out_format: {out_format!r}")


def _to_rgb(img: PIL.Image.Image) -> PIL.Image.Image:
    """Flatten RGBA/LA/P images onto a white RGB background for JPEG."""
    if img.mode == "P":
        img = img.convert("RGBA")
    if img.mode in ("RGBA", "LA"):
        background = PIL.Image.new("RGB", img.size, (255, 255, 255))
        background.paste(img, mask=img.split()[-1])
        return background
    if img.mode != "RGB":
        return img.convert("RGB")
    return img


def _strip_metadata(img: PIL.Image.Image) -> PIL.Image.Image:
    """Return a pixel-identical image with no embedded metadata.

    Only meaningful for PNG (tEXt/iCCP chunks such as artist/source from
    gallery-dl). Other formats are left as-is.
    """
    # frombytes builds a fresh image from raw pixels only — no info carried over.
    return PIL.Image.frombytes(img.mode, img.size, img.tobytes())


def _pnginfo_from(img: PIL.Image.Image) -> "PIL.PngImagePlugin.PngInfo":
    """Rebuild a PngInfo from the image's loaded tEXt info (str values only)."""
    from PIL import PngImagePlugin
    pnginfo = PngImagePlugin.PngInfo()
    for k, v in img.info.items():
        if isinstance(k, str) and isinstance(v, str):
            pnginfo.add_text(k, v)
    return pnginfo


def compress_image(src: Path, dst: Path, out_format: str, quality: int,
                   remove_metadata: bool = False) -> None:
    """Compress ``src`` into ``dst``.

    - out_format: "keep" (use src extension), "png", "jpg", "webp"
    - quality: 1-100, only meaningful for JPEG/WEBP
    - remove_metadata: strip embedded metadata (PNG tEXt chunks etc.);
      when False, existing PNG tEXt is preserved
    """
    fmt = _target_format(Path(src), out_format)
    with PIL.Image.open(src) as img:
        if fmt == "JPEG":
            img = _to_rgb(img)
            img.save(dst, "JPEG", quality=quality, optimize=True)
        elif fmt == "PNG":
            if remove_metadata:
                img = _strip_metadata(img)
                img.save(dst, "PNG", optimize=True)
            else:
                # Pillow does not carry tEXt chunks over automatically —
                # rebuild and pass them explicitly to preserve metadata.
                img.save(dst, "PNG", optimize=True,
                         pnginfo=_pnginfo_from(img))
        elif fmt == "WEBP":
            img.save(dst, "WEBP", quality=quality, method=4)
        else:
            img.save(dst)