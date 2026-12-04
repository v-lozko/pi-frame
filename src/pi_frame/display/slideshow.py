"""Slideshow state machine: decides what to draw on each tick. No pygame, no real clock."""

from __future__ import annotations

import logging
from collections.abc import Callable
from concurrent.futures import Executor, Future, ThreadPoolExecutor
from datetime import time
from pathlib import Path
from typing import Generic

from PIL import Image

from pi_frame.config import QuietHours, SlideshowConfig
from pi_frame.display.compose import message_frame, prepare_photo
from pi_frame.display.power import ScreenPower
from pi_frame.display.renderer import FrameT, Renderer
from pi_frame.library.scan import scan_library
from pi_frame.library.shuffle import ShuffleDeck
from pi_frame.schedule import is_quiet

log = logging.getLogger(__name__)

EMPTY_MESSAGE = "No photos yet"
RETRY_SECONDS = 5.0

Prepare = Callable[[Path, tuple[int, int]], Image.Image]
Message = Callable[[str, tuple[int, int]], Image.Image]


class Slideshow(Generic[FrameT]):
    """Drive a ``Renderer`` from a monotonic time and the wall-clock time of day.

    Call ``tick(monotonic_seconds, wall_time)`` from the main loop. The next photo is
    composed on ``executor`` (a background thread) as soon as the current one is shown,
    so crossfades never wait on decoding. ``tick`` returns True while animating, so the
    caller can run at full fps during transitions and idle otherwise.
    """

    def __init__(
        self,
        *,
        renderer: Renderer[FrameT],
        power: ScreenPower,
        deck: ShuffleDeck,
        library_dir: Path,
        config: SlideshowConfig,
        quiet_hours: QuietHours,
        prepare: Prepare = prepare_photo,
        message: Message = message_frame,
        executor: Executor | None = None,
    ) -> None:
        self._renderer = renderer
        self._power = power
        self._deck = deck
        self._library_dir = library_dir
        self._config = config
        self._quiet_hours = quiet_hours
        self._prepare = prepare
        self._message = message
        self._executor = executor or ThreadPoolExecutor(1, thread_name_prefix="preload")

        self._quiet: bool | None = None  # None until the first tick
        self._current: FrameT | None = None
        self._current_path: Path | None = None
        self._shown_at = 0.0
        self._pending: tuple[Path, Future[Image.Image]] | None = None
        self._incoming: tuple[Path, FrameT] | None = None
        self._transition_start: float | None = None
        self._retry_at = float("-inf")
        self._message_shown = False

    # --- public ---------------------------------------------------------------------------

    def tick(self, now: float, wall: time) -> bool:
        if is_quiet(wall, self._quiet_hours):
            if self._quiet is not True:
                self._enter_quiet()
            return False
        if self._quiet is not False:
            self._leave_quiet()
        if self._transition_start is not None:
            return self._advance_transition(now)
        if self._current is None:
            self._fill_empty_screen(now)
            return False
        return self._maybe_advance(now)

    def protected_paths(self) -> frozenset[Path]:
        """Photos that must not be deleted right now (on screen or about to be)."""
        paths = [self._current_path]
        if self._pending is not None:
            paths.append(self._pending[0])
        if self._incoming is not None:
            paths.append(self._incoming[0])
        return frozenset(p for p in paths if p is not None)

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)

    # --- quiet hours ----------------------------------------------------------------------

    def _enter_quiet(self) -> None:
        log.info("quiet hours: screen off")
        self._quiet = True
        if self._incoming is not None:  # finish an interrupted crossfade silently
            self._current_path, self._current = self._incoming
            self._incoming = None
            self._transition_start = None
        self._renderer.blank()
        self._power.off()

    def _leave_quiet(self) -> None:
        if self._quiet:
            log.info("quiet hours over: screen on")
        self._quiet = False
        self._power.on()
        # Start fresh: show the next photo directly rather than fading from black.
        self._current = None
        self._current_path = None
        self._message_shown = False

    # --- showing photos -------------------------------------------------------------------

    def _fill_empty_screen(self, now: float) -> None:
        if self._pending is None and now >= self._retry_at:
            self._request_next(now)
        ready = self._take_ready(now)
        if ready is not None:
            self._display(ready, now)
        elif self._pending is None and not self._message_shown:
            image = self._message(EMPTY_MESSAGE, self._renderer.size)
            self._renderer.show(self._renderer.load(image))
            self._message_shown = True

    def _maybe_advance(self, now: float) -> bool:
        crossfade = self._config.transition == "crossfade"
        lead = self._config.transition_seconds if crossfade else 0.0
        if now < self._shown_at + self._config.slide_seconds - lead:
            return False
        if self._pending is None and now >= self._retry_at:
            self._request_next(now)
        ready = self._take_ready(now)
        if ready is None:
            return False
        if crossfade:
            self._incoming = ready
            self._transition_start = now
            return self._advance_transition(now)
        self._display(ready, now)
        return False

    def _advance_transition(self, now: float) -> bool:
        assert self._transition_start is not None
        assert self._incoming is not None
        assert self._current is not None
        alpha = (now - self._transition_start) / self._config.transition_seconds
        if alpha >= 1.0:
            incoming, self._incoming = self._incoming, None
            self._transition_start = None
            self._display(incoming, now)
            return False
        self._renderer.blend(self._current, self._incoming[1], max(0.0, alpha))
        return True

    def _display(self, ready: tuple[Path, FrameT], now: float) -> None:
        path, frame = ready
        self._renderer.show(frame)
        self._current_path, self._current = path, frame
        self._shown_at = now
        self._message_shown = False
        self._request_next(now)

    # --- preloading -----------------------------------------------------------------------

    def _request_next(self, now: float) -> None:
        if self._pending is not None:
            return
        path = self._deck.next(scan_library(self._library_dir))
        if path is None:
            self._retry_at = now + RETRY_SECONDS
            return
        if path == self._current_path:
            # Only one photo in the library: keep it up and check again next slide.
            self._shown_at = now
            return
        future = self._executor.submit(self._prepare, path, self._renderer.size)
        self._pending = (path, future)

    def _take_ready(self, now: float) -> tuple[Path, FrameT] | None:
        if self._pending is None or not self._pending[1].done():
            return None
        path, future = self._pending
        self._pending = None
        try:
            image = future.result()
        except Exception:
            log.exception("could not load %s", path.name)
            self._retry_at = now + RETRY_SECONDS
            return None
        return path, self._renderer.load(image)
