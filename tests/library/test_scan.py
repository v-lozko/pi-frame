from __future__ import annotations

from pathlib import Path

from pi_frame.library.scan import scan_library


def touch(directory: Path, *names: str) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for name in names:
        (directory / name).write_bytes(b"x")


def test_lists_images_sorted(tmp_path: Path) -> None:
    touch(tmp_path, "b.jpg", "a.JPEG", "c.png", "d.webp")
    assert [p.name for p in scan_library(tmp_path)] == ["a.JPEG", "b.jpg", "c.png", "d.webp"]


def test_skips_non_images_hidden_and_temp_files(tmp_path: Path) -> None:
    touch(tmp_path, "keep.jpg", "notes.txt", ".hidden.jpg", ".keep.jpg.abc.tmp", "x.jpg.tmp")
    assert [p.name for p in scan_library(tmp_path)] == ["keep.jpg"]


def test_skips_directories(tmp_path: Path) -> None:
    (tmp_path / "sub.jpg").mkdir()
    touch(tmp_path, "a.jpg")
    assert [p.name for p in scan_library(tmp_path)] == ["a.jpg"]


def test_missing_directory_is_empty(tmp_path: Path) -> None:
    assert scan_library(tmp_path / "nope") == []
