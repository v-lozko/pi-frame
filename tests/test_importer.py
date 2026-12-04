from __future__ import annotations

import os
from pathlib import Path

from pi_frame.importer import ImportWorker, run_import_cycle
from pi_frame.sources.base import ImportResult


class StubSource:
    def __init__(self, name: str, result: ImportResult | Exception) -> None:
        self.name = name
        self._result = result
        self.calls = 0

    def sync(self) -> ImportResult:
        self.calls += 1
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


def add(directory: Path, name: str, size: int, mtime: int) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_bytes(b"x" * size)
    os.utime(path, (mtime, mtime))
    return path


def test_merges_results_from_all_sources(tmp_path: Path) -> None:
    a = StubSource("a", ImportResult(imported=[tmp_path / "1.jpg"]))
    b = StubSource("b", ImportResult(failed=[(tmp_path / "x", "bad")]))
    cycle = run_import_cycle([a, b], tmp_path, cap_bytes=10**9)
    assert cycle.result == ImportResult([tmp_path / "1.jpg"], [(tmp_path / "x", "bad")])


def test_failing_source_does_not_stop_others(tmp_path: Path) -> None:
    broken = StubSource("broken", RuntimeError("network down"))
    ok = StubSource("ok", ImportResult(imported=[tmp_path / "1.jpg"]))
    cycle = run_import_cycle([broken, ok], tmp_path, cap_bytes=10**9)
    assert cycle.result.imported == [tmp_path / "1.jpg"]
    assert ok.calls == 1


def test_storage_cap_applied_after_import(tmp_path: Path) -> None:
    old = add(tmp_path, "old.jpg", 100, 1)
    current = add(tmp_path, "current.jpg", 100, 2)
    new = add(tmp_path, "new.jpg", 100, 3)
    cycle = run_import_cycle([], tmp_path, cap_bytes=200, protect=lambda: {old})
    assert cycle.deleted == [current]
    assert old.exists() and new.exists()


def test_worker_run_once(tmp_path: Path) -> None:
    src = StubSource("s", ImportResult())
    worker = ImportWorker([src], tmp_path, cap_bytes=10**9, interval=60)
    worker.run_once()
    assert src.calls == 1


def test_worker_thread_starts_and_stops(tmp_path: Path) -> None:
    src = StubSource("s", ImportResult())
    worker = ImportWorker([src], tmp_path, cap_bytes=10**9, interval=3600)
    worker.start()
    worker.stop(timeout=5)
    assert not worker.is_alive()
    assert src.calls == 1  # runs immediately on start, then waits for the interval
