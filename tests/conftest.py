from __future__ import annotations

import os

# pygame must never try to open a real window or audio device in tests.
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from collections.abc import Callable
from pathlib import Path

import pytest
from PIL import Image

ORIENTATION_TAG = 0x0112

MakeImage = Callable[..., Path]


@pytest.fixture
def make_image(tmp_path: Path) -> MakeImage:
    """Factory that writes a solid-colour test image and returns its path."""
    counter = 0

    def _make(
        name: str | None = None,
        size: tuple[int, int] = (64, 48),
        color: tuple[int, int, int] = (200, 30, 30),
        directory: Path | None = None,
        fmt: str = "JPEG",
        orientation: int | None = None,
    ) -> Path:
        nonlocal counter
        counter += 1
        target_dir = directory if directory is not None else tmp_path
        target_dir.mkdir(parents=True, exist_ok=True)
        ext = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}[fmt]
        path = target_dir / (name or f"img{counter}.{ext}")
        img = Image.new("RGB", size, color)
        if orientation is not None:
            exif = Image.Exif()
            exif[ORIENTATION_TAG] = orientation
            img.save(path, fmt, exif=exif.tobytes())
        else:
            img.save(path, fmt)
        return path

    return _make
