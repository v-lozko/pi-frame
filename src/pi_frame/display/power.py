"""Turn the screen off and on for quiet hours."""

from __future__ import annotations

import logging
import subprocess
from collections.abc import Callable, Sequence
from typing import Protocol

from pi_frame.config import PowerMode

log = logging.getLogger(__name__)

Runner = Callable[[Sequence[str]], object]


class ScreenPower(Protocol):
    def on(self) -> None: ...
    def off(self) -> None: ...


def _run(cmd: Sequence[str]) -> None:
    subprocess.run(list(cmd), check=True, capture_output=True, timeout=10)


class VcgencmdPower:
    """HDMI power via ``vcgencmd display_power``.

    Works with the legacy/fake-KMS display driver. If it has no effect under full KMS on
    your setup, set ``screen.power = "blank"``.
    """

    def __init__(self, runner: Runner = _run) -> None:
        self._runner = runner

    def on(self) -> None:
        self._set(1)

    def off(self) -> None:
        self._set(0)

    def _set(self, state: int) -> None:
        cmd = ["vcgencmd", "display_power", str(state)]
        try:
            self._runner(cmd)
        except (OSError, subprocess.SubprocessError) as exc:
            log.warning("%s failed: %s", " ".join(cmd), exc)


class NullPower:
    """Leave HDMI powered; the slideshow just paints the screen black during quiet hours."""

    def on(self) -> None:
        pass

    def off(self) -> None:
        pass


def make_power(mode: PowerMode) -> ScreenPower:
    return VcgencmdPower() if mode == "vcgencmd" else NullPower()
