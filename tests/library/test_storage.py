from __future__ import annotations

import os
from pathlib import Path

from pi_frame.library.storage import enforce_cap, library_size


def add(directory: Path, name: str, size: int, mtime: int) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_bytes(b"x" * size)
    os.utime(path, (mtime, mtime))
    return path


def test_under_cap_deletes_nothing(tmp_path: Path) -> None:
    add(tmp_path, "a.jpg", 100, 1)
    assert enforce_cap(tmp_path, cap_bytes=1000) == []
    assert (tmp_path / "a.jpg").exists()


def test_deletes_oldest_until_under_cap(tmp_path: Path) -> None:
    oldest = add(tmp_path, "old.jpg", 100, 1)
    middle = add(tmp_path, "mid.jpg", 100, 2)
    newest = add(tmp_path, "new.jpg", 100, 3)
    deleted = enforce_cap(tmp_path, cap_bytes=150)
    assert deleted == [oldest, middle]
    assert not oldest.exists()
    assert not middle.exists()
    assert newest.exists()
    assert library_size(tmp_path) == 100


def test_exactly_at_cap_is_fine(tmp_path: Path) -> None:
    add(tmp_path, "a.jpg", 100, 1)
    add(tmp_path, "b.jpg", 100, 2)
    assert enforce_cap(tmp_path, cap_bytes=200) == []


def test_protected_files_are_kept(tmp_path: Path) -> None:
    oldest = add(tmp_path, "old.jpg", 100, 1)
    middle = add(tmp_path, "mid.jpg", 100, 2)
    add(tmp_path, "new.jpg", 100, 3)
    deleted = enforce_cap(tmp_path, cap_bytes=200, protect={oldest})
    assert deleted == [middle]
    assert oldest.exists()


def test_ignores_non_library_files(tmp_path: Path) -> None:
    add(tmp_path, "notes.txt", 10_000, 0)
    photo = add(tmp_path, "a.jpg", 100, 1)
    assert enforce_cap(tmp_path, cap_bytes=100) == []
    assert photo.exists()


def test_missing_directory(tmp_path: Path) -> None:
    assert enforce_cap(tmp_path / "nope", cap_bytes=1) == []
