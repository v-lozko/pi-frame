"""Import photos dropped into a local inbox folder (via scp, SMB, the future web UI...)."""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from pi_frame.processing import SOURCE_EXTENSIONS, UnsupportedImageError, process_image
from pi_frame.sources.base import ImportResult

log = logging.getLogger(__name__)

Processor = Callable[[Path, Path, tuple[int, int]], Path]

FAILED_DIR = "failed"


class LocalFolderSource:
    """Poll ``inbox`` and process new images into ``library_dir``.

    With ``require_stable`` (the default), a file is only imported once its size and mtime
    are unchanged since the previous ``sync()``, so half-copied uploads are left alone.
    Successfully imported originals are deleted; failures are moved to ``inbox/failed/``.
    """

    name = "local-folder"

    def __init__(
        self,
        inbox: Path,
        library_dir: Path,
        screen: tuple[int, int],
        processor: Processor = process_image,
        *,
        require_stable: bool = True,
    ) -> None:
        self._inbox = inbox
        self._library_dir = library_dir
        self._screen = screen
        self._processor = processor
        self._require_stable = require_stable
        self._last_seen: dict[Path, tuple[int, int]] = {}

    def sync(self) -> ImportResult:
        self._inbox.mkdir(parents=True, exist_ok=True)
        result = ImportResult()
        seen: dict[Path, tuple[int, int]] = {}
        for path in sorted(self._inbox.iterdir()):
            if path.name.startswith(".") or not path.is_file():
                continue
            st = path.stat()
            signature = (st.st_size, st.st_mtime_ns)
            seen[path] = signature
            if self._require_stable and self._last_seen.get(path) != signature:
                continue
            self._import_one(path, result)
            seen.pop(path, None)
        self._last_seen = seen
        return result

    def _import_one(self, path: Path, result: ImportResult) -> None:
        if path.suffix.lower() not in SOURCE_EXTENSIONS:
            result.failed.append((self._quarantine(path), "unsupported file type"))
            return
        try:
            out = self._processor(path, self._library_dir, self._screen)
        except UnsupportedImageError as exc:
            log.warning("could not import %s: %s", path.name, exc)
            result.failed.append((self._quarantine(path), str(exc)))
            return
        path.unlink(missing_ok=True)
        log.info("imported %s -> %s", path.name, out.name)
        result.imported.append(out)

    def _quarantine(self, path: Path) -> Path:
        failed_dir = self._inbox / FAILED_DIR
        failed_dir.mkdir(exist_ok=True)
        target = failed_dir / path.name
        n = 0
        while target.exists():
            n += 1
            target = failed_dir / f"{path.stem}-{n}{path.suffix}"
        return path.rename(target)
