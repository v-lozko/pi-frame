"""pygame implementation of ``Renderer``. On the Pi it draws straight to KMS/DRM (no X)."""

from __future__ import annotations

import logging
import os

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame
from PIL import Image

log = logging.getLogger(__name__)

QUIT_KEYS = frozenset({pygame.K_ESCAPE, pygame.K_q})


class PygameRenderer:
    """Full-screen pygame window. Only the display subsystem is initialised (no audio).

    ``size`` is the real surface size: under KMS/DRM fullscreen it may differ from the
    configured resolution, and frames are composed for whatever the screen actually is.
    """

    def __init__(self, size: tuple[int, int], *, fullscreen: bool = True) -> None:
        pygame.display.init()
        flags = pygame.FULLSCREEN if fullscreen else 0
        self._surface = pygame.display.set_mode(size, flags)
        pygame.display.set_caption("pi-frame")
        pygame.mouse.set_visible(False)
        log.info(
            "display: driver=%s size=%s", pygame.display.get_driver(), self._surface.get_size()
        )

    @property
    def size(self) -> tuple[int, int]:
        return self._surface.get_size()

    @property
    def surface(self) -> pygame.Surface:
        return self._surface

    def load(self, image: Image.Image) -> pygame.Surface:
        if image.size != self.size:
            image = image.resize(self.size, Image.Resampling.BILINEAR)
        image = image.convert("RGB")
        surface = pygame.image.frombytes(image.tobytes(), image.size, "RGB")
        return surface.convert()  # match the display pixel format: much faster blits

    def show(self, frame: pygame.Surface) -> None:
        self._surface.blit(frame, (0, 0))
        pygame.display.flip()

    def blend(self, old: pygame.Surface, new: pygame.Surface, alpha: float) -> None:
        self._surface.blit(old, (0, 0))
        new.set_alpha(round(max(0.0, min(1.0, alpha)) * 255))
        self._surface.blit(new, (0, 0))
        new.set_alpha(None)
        pygame.display.flip()

    def blank(self) -> None:
        self._surface.fill((0, 0, 0))
        pygame.display.flip()

    def poll_quit(self) -> bool:
        quit_requested = False
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (
                event.type == pygame.KEYDOWN and event.key in QUIT_KEYS
            ):
                quit_requested = True
        return quit_requested

    def close(self) -> None:
        pygame.display.quit()
