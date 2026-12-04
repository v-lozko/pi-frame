from __future__ import annotations

from pathlib import Path

from PIL import Image

from pi_frame.display.compose import compose_frame, message_frame, prepare_photo
from tests.conftest import MakeImage

SCREEN = (160, 90)
RED = (220, 20, 20)


def test_output_is_screen_sized_rgb() -> None:
    out = compose_frame(Image.new("RGB", (40, 40), RED), SCREEN)
    assert out.size == SCREEN
    assert out.mode == "RGB"


def test_photo_is_scaled_to_fit_and_centred() -> None:
    # Square photo on a 16:9 screen: scaled to 90x90, centred, with side bands.
    out = compose_frame(Image.new("RGB", (30, 30), RED), SCREEN)
    assert out.getpixel((80, 45)) == RED
    assert out.getpixel((36, 45)) == RED  # just inside the left edge of the photo (x=35)


def test_side_bands_are_blurred_darkened_photo_not_black() -> None:
    out = compose_frame(Image.new("RGB", (30, 30), RED), SCREEN)
    band = out.getpixel((5, 45))
    assert isinstance(band, tuple)
    r, g, b = band[:3]
    assert r > 0, "background should be derived from the photo, not black"
    assert r < RED[0], "background should be darkened"
    assert g < 60 and b < 60


def test_matching_aspect_fills_screen() -> None:
    out = compose_frame(Image.new("RGB", (32, 18), RED), SCREEN)
    assert out.getpixel((0, 0)) == RED
    assert out.getpixel((159, 89)) == RED


def test_tall_photo_gets_side_bands_wide_photo_gets_top_bands() -> None:
    blue = (10, 10, 230)
    tall = compose_frame(Image.new("RGB", (10, 40), blue), SCREEN)
    wide = compose_frame(Image.new("RGB", (400, 50), blue), SCREEN)
    assert tall.getpixel((80, 0)) == blue and tall.getpixel((2, 45)) != blue
    assert wide.getpixel((0, 45)) == blue and wide.getpixel((80, 2)) != blue


def test_non_rgb_input_is_converted() -> None:
    out = compose_frame(Image.new("L", (16, 9), 128), SCREEN)
    assert out.mode == "RGB"
    assert out.getpixel((80, 45)) == (128, 128, 128)


def test_prepare_photo_loads_and_composes(make_image: MakeImage) -> None:
    path = make_image(size=(30, 30), color=RED)
    out = prepare_photo(path, SCREEN)
    assert out.size == SCREEN
    px = out.getpixel((80, 45))
    assert isinstance(px, tuple)
    assert abs(px[0] - RED[0]) < 10  # JPEG is lossy


def test_message_frame_is_screen_sized(tmp_path: Path) -> None:
    out = message_frame("No photos yet", SCREEN)
    assert out.size == SCREEN
    assert out.mode == "RGB"
    assert out.getextrema() != ((0, 0), (0, 0), (0, 0)), "text should be drawn"
