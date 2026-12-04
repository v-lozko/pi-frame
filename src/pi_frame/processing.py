"""Turn an incoming photo into a display-ready copy in the library."""

from __future__ import annotations

import hashlib
import io
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from pi_frame.fsutil import atomic_write_bytes

JPEG_QUALITY = 88
SOURCE_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tif", ".tiff"})


class UnsupportedImageError(ValueError):
    """The file is not an image Pillow can decode."""


def processed_name(src: Path) -> str:
    """Content-addressed name: identical source bytes always map to the same file."""
    digest = hashlib.sha1(src.read_bytes(), usedforsecurity=False).hexdigest()
    return f"{digest[:16]}.jpg"


def process_image(src: Path, library_dir: Path, screen: tuple[int, int]) -> Path:
    """Apply EXIF rotation, fit within ``screen`` (never upscale), save as JPEG in the library.

    Returns the processed file's path. The write is atomic, so the display never sees a
    half-written image. Raises ``UnsupportedImageError`` if ``src`` can't be decoded.
    """
    target = library_dir / processed_name(src)
    try:
        with Image.open(src) as opened:
            img = ImageOps.exif_transpose(opened)
            img = img.convert("RGB")
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise UnsupportedImageError(f"{src.name}: {exc}") from exc

    img.thumbnail(screen, Image.Resampling.LANCZOS)  # in place, keeps aspect, no upscale
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=JPEG_QUALITY, optimize=True)
    atomic_write_bytes(target, buf.getvalue())
    return target
