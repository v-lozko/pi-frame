from __future__ import annotations

from pathlib import Path

from pi_frame.fsutil import atomic_write_bytes, atomic_write_json, read_json


def test_atomic_write_bytes_creates_parents(tmp_path: Path) -> None:
    target = tmp_path / "a" / "b" / "file.bin"
    atomic_write_bytes(target, b"hello")
    assert target.read_bytes() == b"hello"
    assert [p.name for p in target.parent.iterdir()] == ["file.bin"]


def test_atomic_write_bytes_overwrites(tmp_path: Path) -> None:
    target = tmp_path / "file.bin"
    atomic_write_bytes(target, b"one")
    atomic_write_bytes(target, b"two")
    assert target.read_bytes() == b"two"


def test_json_roundtrip(tmp_path: Path) -> None:
    target = tmp_path / "state.json"
    atomic_write_json(target, {"shown": ["a.jpg"], "last": "a.jpg"})
    assert read_json(target) == {"shown": ["a.jpg"], "last": "a.jpg"}


def test_read_json_missing_or_corrupt_returns_none(tmp_path: Path) -> None:
    assert read_json(tmp_path / "missing.json") is None
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    assert read_json(bad) is None
