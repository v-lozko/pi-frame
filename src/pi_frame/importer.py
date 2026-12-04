"""Run every photo source, then enforce the storage cap. Optionally on a background thread."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from pi_frame.library.storage import enforce_cap
from pi_frame.sources.base import ImportResult, PhotoSource

log = logging.getLogger(__name__)

Protect = Callable[[], Collection[Path]]


@dataclass
class ImportCycle:
    result: ImportResult = field(default_factory=ImportResult)
    deleted: list[Path] = field(default_factory=list)


def _nothing() -> Collection[Path]:
    return ()


def run_import_cycle(
    sources: Sequence[PhotoSource],
    library_dir: Path,
    cap_bytes: int,
    protect: Protect = _nothing,
) -> ImportCycle:
    """Sync each source (one failing source never stops the others), then apply the cap."""
    result = ImportResult()
    for source in sources:
        try:
            result = result.merge(source.sync())
        except Exception:
            log.exception("source %s failed", source.name)
    deleted = enforce_cap(library_dir, cap_bytes, protect())
    return ImportCycle(result, deleted)


class ImportWorker:
    """Runs ``run_import_cycle`` immediately on ``start()`` and then every ``interval`` seconds."""

    def __init__(
        self,
        sources: Sequence[PhotoSource],
        library_dir: Path,
        cap_bytes: int,
        interval: float,
        protect: Protect = _nothing,
    ) -> None:
        self._sources = sources
        self._library_dir = library_dir
        self._cap_bytes = cap_bytes
        self._interval = interval
        self._protect = protect
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def run_once(self) -> ImportCycle:
        return run_import_cycle(self._sources, self._library_dir, self._cap_bytes, self._protect)

    def run_forever(self) -> None:
        while True:
            try:
                self.run_once()
            except Exception:  # keep the worker alive whatever happens (e.g. disk full)
                log.exception("import cycle failed")
            if self._stop.wait(self._interval):
                return

    def start(self) -> None:
        self._thread = threading.Thread(target=self.run_forever, name="importer", daemon=True)
        self._thread.start()

    def stop(self, timeout: float | None = None) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout)

    def is_alive(self) -> bool:
        return self._thread is not None and self._thread.is_alive()
