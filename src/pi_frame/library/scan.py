"""Find the processed photos in the library folder."""

from __future__ import annotations

from pathlib import Path

LIBRARY_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png", ".webp"})


def is_library_image(path: Path) -> bool:
    return (
        not path.name.startswith(".")
        and path.suffix.lower() in LIBRARY_EXTENSIONS
        and path.is_file()
    )


def scan_library(directory: Path) -> list[Path]:
    """Return the displayable images in ``directory``, sorted by name."""
    if not directory.is_dir():
        return []
    return sorted((p for p in directory.iterdir() if is_library_image(p)), key=lambda p: p.name)
