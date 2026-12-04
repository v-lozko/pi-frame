"""Wire the slideshow to pygame, screen power and the import worker, and run the main loop."""

from __future__ import annotations

import logging
import signal
import threading
import time as clock
from concurrent.futures import Executor
from datetime import datetime, time
from types import FrameType
from typing import Generic

from pi_frame.config import Config
from pi_frame.display.power import ScreenPower, make_power
from pi_frame.display.renderer import FrameT, Renderer
from pi_frame.display.slideshow import Slideshow
from pi_frame.importer import ImportWorker
from pi_frame.library.shuffle import ShuffleDeck
from pi_frame.sources.base import PhotoSource
from pi_frame.sources.local_folder import LocalFolderSource

log = logging.getLogger(__name__)

IDLE_SECONDS = 0.1  # loop period while nothing is animating: keeps CPU near zero
SHUFFLE_STATE_FILE = "shuffle.json"


def build_sources(config: Config) -> list[PhotoSource]:
    lib = config.library
    return [LocalFolderSource(lib.inbox_dir, lib.photo_dir, config.screen.size)]


class DisplayApp(Generic[FrameT]):
    def __init__(
        self,
        config: Config,
        renderer: Renderer[FrameT],
        power: ScreenPower,
        *,
        executor: Executor | None = None,
    ) -> None:
        lib = config.library
        for directory in (lib.photo_dir, lib.inbox_dir, lib.state_dir):
            directory.mkdir(parents=True, exist_ok=True)
        self._config = config
        self._renderer = renderer
        self._stop = threading.Event()
        self.slideshow: Slideshow[FrameT] = Slideshow(
            renderer=renderer,
            power=power,
            deck=ShuffleDeck(lib.state_dir / SHUFFLE_STATE_FILE),
            library_dir=lib.photo_dir,
            config=config.slideshow,
            quiet_hours=config.quiet_hours,
            executor=executor,
        )
        self.importer = ImportWorker(
            build_sources(config),
            lib.photo_dir,
            lib.storage_cap_bytes,
            lib.import_interval_seconds,
            protect=self.slideshow.protected_paths,
        )

    def step(self, now: float, wall: time) -> bool:
        """One loop iteration. Returns True while a transition is animating."""
        if self._renderer.poll_quit():
            self.request_stop()
            return False
        return self.slideshow.tick(now, wall)

    def request_stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        frame_seconds = 1.0 / self._config.slideshow.fps
        self.importer.start()
        try:
            while not self._stop.is_set():
                started = clock.monotonic()
                animating = self.step(started, datetime.now().time())
                budget = frame_seconds if animating else IDLE_SECONDS
                self._stop.wait(max(0.0, budget - (clock.monotonic() - started)))
        finally:
            self.importer.stop(timeout=5)
            self.slideshow.shutdown()
            self._renderer.close()
            log.info("display stopped")


def run_display(config: Config, windowed: bool = False) -> None:
    """Entry point for the ``display`` service."""
    # Imported here so the rest of the package (and `pi-frame import`) never loads pygame.
    from pi_frame.display.pygame_renderer import PygameRenderer

    renderer = PygameRenderer(config.screen.size, fullscreen=not windowed)
    app = DisplayApp(config, renderer, make_power(config.screen.power))

    def on_signal(signum: int, _frame: FrameType | None) -> None:
        log.info("received %s, stopping", signal.Signals(signum).name)
        app.request_stop()

    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)
    app.run()
