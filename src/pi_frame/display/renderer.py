"""The thin drawing interface the slideshow talks to (implemented with pygame)."""

from __future__ import annotations

from typing import Protocol, TypeVar

from PIL import Image

FrameT = TypeVar("FrameT")


class Renderer(Protocol[FrameT]):
    """Draws full-screen frames. ``FrameT`` is the backend's ready-to-blit image type."""

    @property
    def size(self) -> tuple[int, int]: ...

    def load(self, image: Image.Image) -> FrameT:
        """Convert a screen-sized RGB image into a frame (call from the main thread)."""
        ...

    def show(self, frame: FrameT) -> None: ...

    def blend(self, old: FrameT, new: FrameT, alpha: float) -> None:
        """Draw ``new`` over ``old`` with opacity ``alpha`` in [0, 1]."""
        ...

    def blank(self) -> None: ...

    def poll_quit(self) -> bool:
        """Process window events; True if the user asked to quit (Esc/Q/window close)."""
        ...

    def close(self) -> None: ...
