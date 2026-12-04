from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from pi_frame.processing import UnsupportedImageError, process_image
from tests.conftest import MakeImage

SCREEN = (320, 240)


def test_large_image_is_downscaled_to_fit(make_image: MakeImage, tmp_path: Path) -> None:
    src = make_image(size=(1000, 500))
    out = process_image(src, tmp_path / "lib", SCREEN)
    with Image.open(out) as img:
        assert img.size == (320, 160)
        assert img.format == "JPEG"


def test_small_image_is_not_upscaled(make_image: MakeImage, tmp_path: Path) -> None:
    src = make_image(size=(100, 80))
    out = process_image(src, tmp_path / "lib", SCREEN)
    with Image.open(out) as img:
        assert img.size == (100, 80)


def test_exif_rotation_is_applied(make_image: MakeImage, tmp_path: Path) -> None:
    # Orientation 6 = rotate 90° clockwise to display: stored landscape, shown portrait.
    src = make_image(size=(200, 100), orientation=6)
    out = process_image(src, tmp_path / "lib", SCREEN)
    with Image.open(out) as img:
        assert img.size == (100, 200)
        assert img.getexif().get(0x0112) in (None, 1)


def test_png_with_alpha_becomes_rgb_jpeg(tmp_path: Path) -> None:
    src = tmp_path / "a.png"
    Image.new("RGBA", (50, 50), (0, 0, 255, 128)).save(src)
    out = process_image(src, tmp_path / "lib", SCREEN)
    assert out.suffix == ".jpg"
    with Image.open(out) as img:
        assert img.mode == "RGB"


def test_output_lives_in_library_and_leaves_no_temp_files(
    make_image: MakeImage, tmp_path: Path
) -> None:
    lib = tmp_path / "lib"
    out = process_image(make_image(), lib, SCREEN)
    assert out.parent == lib
    assert sorted(p.name for p in lib.iterdir()) == [out.name]


def test_same_source_bytes_dedupe_to_same_name(make_image: MakeImage, tmp_path: Path) -> None:
    a = make_image(name="a.jpg", color=(1, 2, 3))
    b = tmp_path / "copy.jpg"
    b.write_bytes(a.read_bytes())
    lib = tmp_path / "lib"
    assert process_image(a, lib, SCREEN) == process_image(b, lib, SCREEN)
    assert len(list(lib.iterdir())) == 1


def test_different_sources_get_different_names(make_image: MakeImage, tmp_path: Path) -> None:
    lib = tmp_path / "lib"
    a = process_image(make_image(color=(255, 0, 0)), lib, SCREEN)
    b = process_image(make_image(color=(0, 255, 0)), lib, SCREEN)
    assert a != b


def test_non_image_raises(tmp_path: Path) -> None:
    src = tmp_path / "notes.jpg"
    src.write_text("definitely not a jpeg")
    with pytest.raises(UnsupportedImageError):
        process_image(src, tmp_path / "lib", SCREEN)
    assert not (tmp_path / "lib").exists() or not list((tmp_path / "lib").iterdir())
