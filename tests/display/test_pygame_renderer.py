from __future__ import annotations

from collections.abc import Iterator

import pygame
import pytest
from PIL import Image

from pi_frame.display.pygame_renderer import PygameRenderer
from pi_frame.display.renderer import Renderer

SIZE = (32, 18)
RED = (255, 0, 0)
BLUE = (0, 0, 255)


@pytest.fixture
def renderer() -> Iterator[PygameRenderer]:
    r = PygameRenderer(SIZE, fullscreen=False)
    yield r
    r.close()


def pixel(r: PygameRenderer) -> tuple[int, int, int]:
    c = r.surface.get_at((5, 5))
    return (c.r, c.g, c.b)


def test_satisfies_protocol(renderer: PygameRenderer) -> None:
    r: Renderer[pygame.Surface] = renderer
    assert r.size == SIZE


def test_show_draws_frame(renderer: PygameRenderer) -> None:
    renderer.show(renderer.load(Image.new("RGB", SIZE, RED)))
    assert pixel(renderer) == RED


def test_blend_mixes_frames(renderer: PygameRenderer) -> None:
    red = renderer.load(Image.new("RGB", SIZE, RED))
    blue = renderer.load(Image.new("RGB", SIZE, BLUE))
    renderer.blend(red, blue, 0.5)
    r, g, b = pixel(renderer)
    assert 120 <= r <= 135 and g == 0 and 120 <= b <= 135
    renderer.blend(red, blue, 1.0)
    assert pixel(renderer) == BLUE
    renderer.show(blue)  # blend must not leave alpha set on the frame
    assert pixel(renderer) == BLUE


def test_blank(renderer: PygameRenderer) -> None:
    renderer.show(renderer.load(Image.new("RGB", SIZE, RED)))
    renderer.blank()
    assert pixel(renderer) == (0, 0, 0)


def test_load_resizes_mismatched_images(renderer: PygameRenderer) -> None:
    frame = renderer.load(Image.new("RGB", (10, 10), RED))
    assert frame.get_size() == SIZE


def test_poll_quit(renderer: PygameRenderer) -> None:
    assert renderer.poll_quit() is False
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
    assert renderer.poll_quit() is True
    pygame.event.post(pygame.event.Event(pygame.QUIT))
    assert renderer.poll_quit() is True
