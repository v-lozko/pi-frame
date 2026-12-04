"""Shuffle that shows every photo once before any repeats, persisted across restarts."""

from __future__ import annotations

import logging
import random
from collections.abc import Sequence
from pathlib import Path

from pi_frame.fsutil import atomic_write_json, read_json

log = logging.getLogger(__name__)


class ShuffleDeck:
    """Pick photos at random without repeats until the whole library has been shown.

    State (names shown in the current cycle, plus the last pick) is written to
    ``state_file`` after every pick so a reboot continues the same cycle. Photos are
    identified by file name, so the library folder can move without losing state.
    """

    def __init__(self, state_file: Path, rng: random.Random | None = None) -> None:
        self._state_file = state_file
        self._rng = rng or random.Random()
        self._shown: set[str] = set()
        self._last: str | None = None
        self._load()

    def next(self, available: Sequence[Path]) -> Path | None:
        """Return the next photo to show from ``available``, or ``None`` if it is empty."""
        if not available:
            return None
        by_name = {p.name: p for p in available}
        candidates = sorted(by_name.keys() - self._shown)
        if not candidates:
            # Cycle complete: start over, but never repeat the photo just shown.
            self._shown.clear()
            candidates = sorted(n for n in by_name if n != self._last) or sorted(by_name)
        pick = self._rng.choice(candidates)
        self._shown.add(pick)
        self._last = pick
        self._save()
        return by_name[pick]

    def _load(self) -> None:
        if not self._state_file.exists():
            return
        data = read_json(self._state_file)
        shown = data.get("shown") if isinstance(data, dict) else None
        last = data.get("last") if isinstance(data, dict) else None
        if not isinstance(shown, list) or not all(isinstance(n, str) for n in shown):
            log.warning("ignoring unreadable shuffle state %s", self._state_file)
            return
        self._shown = set(shown)
        self._last = last if isinstance(last, str) else None

    def _save(self) -> None:
        atomic_write_json(self._state_file, {"shown": sorted(self._shown), "last": self._last})
