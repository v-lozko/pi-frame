"""Build full-screen frames with Pillow: scale-to-fit over a blurred background fill."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

Size = tuple[int, int]

# The background is blurred at 1/8 resolution, then upscaled: cheap on a Pi 3 and the
# upscale adds extra softness for free.
BACKGROUND_SCALE = 8
BACKGROUND_BLUR_RADIUS = 3
BACKGROUND_BRIGHTNESS = 0.55


def _fit_size(image: Size, screen: Size) -> Size:
    scale = min(screen[0] / image[0], screen[1] / image[1])
    return (max(1, round(image[0] * scale)), max(1, round(image[1] * scale)))


def _background(img: Image.Image, screen: Size) -> Image.Image:
    small = (max(1, screen[0] // BACKGROUND_SCALE), max(1, screen[1] // BACKGROUND_SCALE))
    bg = ImageOps.fit(img, small, Image.Resampling.BILINEAR)
    bg = bg.filter(ImageFilter.GaussianBlur(BACKGROUND_BLUR_RADIUS))
    bg = bg.resize(screen, Image.Resampling.BILINEAR)
    return ImageEnhance.Brightness(bg).enhance(BACKGROUND_BRIGHTNESS)


def compose_frame(img: Image.Image, screen: Size) -> Image.Image:
    """Return a ``screen``-sized RGB frame with ``img`` scaled to fit and centred.

    Any leftover area is filled with a darkened, blurred, cover-scaled copy of the photo.
    """
    img = img.convert("RGB")
    fit = _fit_size(img.size, screen)
    fg = img if fit == img.size else img.resize(fit, Image.Resampling.LANCZOS)
    if fit == screen:
        return fg
    frame = _background(img, screen)
    frame.paste(fg, ((screen[0] - fit[0]) // 2, (screen[1] - fit[1]) // 2))
    return frame


def prepare_photo(path: Path, screen: Size) -> Image.Image:
    """Load a processed photo from disk and compose it for the screen."""
    with Image.open(path) as opened:
        opened.load()
        return compose_frame(opened, screen)


def message_frame(text: str, screen: Size) -> Image.Image:
    """A plain frame with centred text, e.g. when the library is empty."""
    frame = Image.new("RGB", screen, (0, 0, 0))
    draw = ImageDraw.Draw(frame)
    font = ImageFont.load_default(size=max(12, screen[1] // 20))
    draw.text((screen[0] / 2, screen[1] / 2), text, fill=(200, 200, 200), font=font, anchor="mm")
    return frame
