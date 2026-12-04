"""Keep the library under its storage cap by deleting the oldest processed photos."""

from __future__ import annotations

import logging
from collections.abc import Collection
from pathlib import Path

from pi_frame.library.scan import scan_library

log = logging.getLogger(__name__)


def library_size(directory: Path) -> int:
    return sum(p.stat().st_size for p in scan_library(directory))


def enforce_cap(directory: Path, cap_bytes: int, protect: Collection[Path] = ()) -> list[Path]:
    """Delete the oldest photos (by mtime, i.e. import time) until the total is <= ``cap_bytes``.

    Files in ``protect`` (e.g. the photo on screen) are never deleted. Returns the deleted paths.
    """
    entries = []
    for path in scan_library(directory):
        st = path.stat()
        entries.append((st.st_mtime, path.name, path, st.st_size))
    total = sum(size for *_, size in entries)
    deleted: list[Path] = []
    for _, _, path, size in sorted(entries):
        if total <= cap_bytes:
            break
        if path in protect:
            continue
        path.unlink(missing_ok=True)
        total -= size
        deleted.append(path)
        log.info("storage cap: deleted %s", path.name)
    return deleted
