from __future__ import annotations

import os
from pathlib import Path

import pytest

from pi_frame.processing import UnsupportedImageError
from pi_frame.sources.base import ImportResult, PhotoSource
from pi_frame.sources.local_folder import LocalFolderSource
from tests.conftest import MakeImage

SCREEN = (320, 240)


@pytest.fixture
def inbox(tmp_path: Path) -> Path:
    path = tmp_path / "inbox"
    path.mkdir()
    return path


@pytest.fixture
def library(tmp_path: Path) -> Path:
    return tmp_path / "library"


def source(inbox: Path, library: Path, *, require_stable: bool = True) -> LocalFolderSource:
    return LocalFolderSource(inbox, library, SCREEN, require_stable=require_stable)


def test_is_a_photo_source(inbox: Path, library: Path) -> None:
    src: PhotoSource = source(inbox, library)
    assert src.name == "local-folder"


def test_empty_inbox(inbox: Path, library: Path) -> None:
    assert source(inbox, library).sync() == ImportResult()


def test_missing_inbox_is_created(tmp_path: Path, library: Path) -> None:
    inbox = tmp_path / "not-yet"
    assert source(inbox, library).sync() == ImportResult()
    assert inbox.is_dir()


def test_file_is_imported_once_stable(make_image: MakeImage, inbox: Path, library: Path) -> None:
    photo = make_image(directory=inbox)
    src = source(inbox, library)

    first = src.sync()  # first sighting: wait in case it's still being copied
    assert first.imported == []
    assert photo.exists()

    second = src.sync()
    assert len(second.imported) == 1
    assert second.imported[0].parent == library
    assert second.imported[0].exists()
    assert not photo.exists()  # original removed after successful processing


def test_growing_file_is_not_imported(make_image: MakeImage, inbox: Path, library: Path) -> None:
    photo = make_image(directory=inbox)
    src = source(inbox, library)
    src.sync()
    with photo.open("ab") as fh:  # still being written
        fh.write(b"\0" * 10)
    assert src.sync().imported == []
    assert len(src.sync().imported) == 1


def test_touched_file_waits_again(make_image: MakeImage, inbox: Path, library: Path) -> None:
    photo = make_image(directory=inbox)
    src = source(inbox, library)
    src.sync()
    st = photo.stat()
    os.utime(photo, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))
    assert src.sync().imported == []


def test_require_stable_false_imports_immediately(
    make_image: MakeImage, inbox: Path, library: Path
) -> None:
    make_image(directory=inbox)
    make_image(directory=inbox, fmt="PNG")
    result = source(inbox, library, require_stable=False).sync()
    assert len(result.imported) == 2
    assert list(inbox.iterdir()) == []


def test_corrupt_image_moves_to_failed(inbox: Path, library: Path) -> None:
    bad = inbox / "broken.jpg"
    bad.write_text("nope")
    result = source(inbox, library, require_stable=False).sync()
    assert result.imported == []
    assert len(result.failed) == 1
    assert result.failed[0][0] == inbox / "failed" / "broken.jpg"
    assert (inbox / "failed" / "broken.jpg").exists()
    assert not bad.exists()


def test_unsupported_extension_moves_to_failed(inbox: Path, library: Path) -> None:
    (inbox / "notes.txt").write_text("hi")
    result = source(inbox, library, require_stable=False).sync()
    assert [reason for _, reason in result.failed] == ["unsupported file type"]
    assert (inbox / "failed" / "notes.txt").exists()


def test_failed_name_collision_gets_suffix(inbox: Path, library: Path) -> None:
    (inbox / "failed").mkdir()
    (inbox / "failed" / "x.txt").write_text("old")
    (inbox / "x.txt").write_text("new")
    source(inbox, library, require_stable=False).sync()
    assert sorted(p.name for p in (inbox / "failed").iterdir()) == ["x-1.txt", "x.txt"]


def test_hidden_files_and_subdirs_are_ignored(inbox: Path, library: Path) -> None:
    (inbox / ".DS_Store").write_bytes(b"x")
    (inbox / ".upload.jpg.part").write_bytes(b"x")
    (inbox / "subdir").mkdir()
    result = source(inbox, library, require_stable=False).sync()
    assert result == ImportResult()
    assert (inbox / ".DS_Store").exists()


def test_processor_is_injectable(make_image: MakeImage, inbox: Path, library: Path) -> None:
    calls: list[Path] = []

    def fake(src: Path, lib: Path, screen: tuple[int, int]) -> Path:
        calls.append(src)
        if src.name == "bad.jpg":
            raise UnsupportedImageError("boom")
        out = lib / "out.jpg"
        lib.mkdir(exist_ok=True)
        out.write_bytes(b"x")
        return out

    make_image(name="good.jpg", directory=inbox)
    make_image(name="bad.jpg", directory=inbox)
    src = LocalFolderSource(inbox, library, SCREEN, processor=fake, require_stable=False)
    result = src.sync()
    assert sorted(p.name for p in calls) == ["bad.jpg", "good.jpg"]
    assert result.imported == [library / "out.jpg"]
    assert [reason for _, reason in result.failed] == ["boom"]
