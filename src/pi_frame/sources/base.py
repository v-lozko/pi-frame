"""The common interface every photo source implements."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol, runtime_checkable


@dataclass
class ImportResult:
    """Outcome of one ``PhotoSource.sync()`` call."""

    imported: list[Path] = field(default_factory=list)
    """Processed files now in the library."""
    failed: list[tuple[Path, str]] = field(default_factory=list)
    """(where the original ended up, reason) for each file that could not be imported."""

    def merge(self, other: ImportResult) -> ImportResult:
        return ImportResult(self.imported + other.imported, self.failed + other.failed)


@runtime_checkable
class PhotoSource(Protocol):
    """Somewhere photos come from: a local inbox, rclone remote, Google Photos Picker...

    ``sync()`` fetches anything new, processes it into the shared library folder, and
    reports what happened. It must be safe to call repeatedly and from a worker thread.
    """

    @property
    def name(self) -> str: ...

    def sync(self) -> ImportResult: ...
