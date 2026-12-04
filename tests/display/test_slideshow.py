from __future__ import annotations

import itertools
import random
from concurrent.futures import Executor
from datetime import time
from pathlib import Path

import pytest

from pi_frame.config import QuietHours, SlideshowConfig
from pi_frame.display.slideshow import EMPTY_MESSAGE, Slideshow
from pi_frame.library.shuffle import ShuffleDeck
from tests.display.fakes import (
    FakePower,
    FakeRenderer,
    ImmediateExecutor,
    ManualExecutor,
    fake_message,
    fake_prepare,
)

NOON = time(12, 0)
NIGHT = time(23, 30)
QUIET = QuietHours(enabled=True, start=time(23, 0), end=time(7, 0))
CROSSFADE = SlideshowConfig(slide_seconds=10, transition="crossfade", transition_seconds=2)
CUT = SlideshowConfig(slide_seconds=10, transition="none", transition_seconds=1)


class Harness:
    def __init__(
        self,
        tmp_path: Path,
        names: list[str],
        cfg: SlideshowConfig = CROSSFADE,
        executor: Executor | None = None,
    ) -> None:
        self.library = tmp_path / "library"
        self.library.mkdir()
        for name in names:
            self.add(name)
        self.renderer = FakeRenderer()
        self.power = FakePower()
        self.deck = ShuffleDeck(tmp_path / "state.json", random.Random(0))
        self.show = Slideshow(
            renderer=self.renderer,
            power=self.power,
            deck=self.deck,
            library_dir=self.library,
            config=cfg,
            quiet_hours=QUIET,
            prepare=fake_prepare,
            message=fake_message,
            executor=executor or ImmediateExecutor(),
        )

    def add(self, name: str) -> Path:
        path = self.library / name
        path.write_bytes(b"x")
        return path

    def tick(self, t: float, wall: time = NOON) -> bool:
        return self.show.tick(t, wall)

    def shown(self) -> list[str]:
        return [c[1] for c in self.renderer.calls if c[0] == "show"]


def test_first_tick_shows_a_photo(tmp_path: Path) -> None:
    h = Harness(tmp_path, ["a.jpg", "b.jpg"])
    h.tick(0)
    assert len(h.shown()) == 1
    assert h.shown()[0] in {"a.jpg", "b.jpg"}


def test_holds_photo_until_slide_time(tmp_path: Path) -> None:
    h = Harness(tmp_path, ["a.jpg", "b.jpg"])
    h.tick(0)
    h.renderer.take()
    for t in (1, 5, 7.9):
        assert h.tick(t) is False  # idle: nothing animating
    assert h.renderer.calls == []


def test_crossfade_then_next_photo(tmp_path: Path) -> None:
    h = Harness(tmp_path, ["a.jpg", "b.jpg"])
    h.tick(0)
    first = h.shown()[0]
    second = "b.jpg" if first == "a.jpg" else "a.jpg"
    h.renderer.take()

    # Transition starts transition_seconds before the slide is over, so each photo
    # is fully visible for slide_seconds - transition_seconds.
    assert h.tick(8) is True
    assert h.tick(9) is True
    assert h.tick(10) is False
    assert h.renderer.take() == [
        ("blend", first, second, 0.0),
        ("blend", first, second, 0.5),
        ("show", second),
    ]


def test_cut_transition_switches_directly(tmp_path: Path) -> None:
    h = Harness(tmp_path, ["a.jpg", "b.jpg"], cfg=CUT)
    h.tick(0)
    h.renderer.take()
    h.tick(9.9)
    assert h.renderer.take() == []
    h.tick(10)
    assert [c[0] for c in h.renderer.take()] == ["show"]


def test_cycles_through_whole_library_without_repeats(tmp_path: Path) -> None:
    names = [f"{i}.jpg" for i in range(5)]
    h = Harness(tmp_path, names, cfg=CUT)
    for i in range(5):
        h.tick(i * 10)
    assert sorted(h.shown()) == names


def test_single_photo_stays_without_transition(tmp_path: Path) -> None:
    h = Harness(tmp_path, ["only.jpg"])
    h.tick(0)
    h.renderer.take()
    for t in range(1, 40):
        h.tick(t)
    assert h.renderer.calls == []


def test_empty_library_shows_message_then_photo_when_added(tmp_path: Path) -> None:
    h = Harness(tmp_path, [])
    h.tick(0)
    assert h.renderer.take() == [("show", f"message:{EMPTY_MESSAGE}")]
    h.tick(1)
    assert h.renderer.take() == []  # message not redrawn every tick
    h.add("new.jpg")
    h.tick(6)  # library re-checked periodically
    assert h.renderer.take() == [("show", "new.jpg")]


def test_slow_preload_keeps_current_photo(tmp_path: Path) -> None:
    executor = ManualExecutor()
    h = Harness(tmp_path, ["a.jpg", "b.jpg"], executor=executor)
    h.tick(0)
    assert h.renderer.calls == []  # first photo still loading
    executor.run_pending()
    h.tick(0.1)
    assert len(h.shown()) == 1
    h.renderer.take()
    h.tick(9)  # next photo hasn't finished preloading: keep showing current
    assert h.renderer.take() == []
    executor.run_pending()
    h.tick(9.5)
    assert h.renderer.take()[0][0] == "blend"


def test_deleted_preload_is_skipped(tmp_path: Path) -> None:
    executor = ManualExecutor()
    h = Harness(tmp_path, ["a.jpg", "b.jpg", "c.jpg"], cfg=CUT, executor=executor)
    h.tick(0)
    executor.run_pending()
    h.tick(0)
    first = h.shown()[0]
    for name in ["a.jpg", "b.jpg", "c.jpg"]:
        if name != first:
            (h.library / name).unlink()
    executor.run_pending()  # preload of the next photo fails: file gone
    h.renderer.take()
    for t in range(10, 40):
        h.tick(t)
        executor.run_pending()
    assert h.renderer.take() == []  # only the current photo is left: keep showing it


def test_quiet_hours_blank_and_power_off_then_resume(tmp_path: Path) -> None:
    h = Harness(tmp_path, ["a.jpg", "b.jpg"])
    h.tick(0)
    h.renderer.take()

    assert h.power.calls == ["on"]  # always switch on at startup, in case it was left off

    assert h.tick(5, NIGHT) is False
    assert h.renderer.take() == [("blank",)]
    assert h.power.calls == ["on", "off"]

    h.tick(100, NIGHT)
    h.tick(200, time(6, 59))
    assert h.renderer.take() == []
    assert h.power.calls == ["on", "off"]

    h.tick(300, time(7, 0))
    assert h.power.calls == ["on", "off", "on"]
    calls = h.renderer.take()
    assert [c[0] for c in calls] == ["show"]  # fresh photo, no crossfade from black


def test_starting_inside_quiet_hours(tmp_path: Path) -> None:
    h = Harness(tmp_path, ["a.jpg"])
    h.tick(0, NIGHT)
    assert h.renderer.take() == [("blank",)]
    assert h.power.calls == ["off"]


def test_protected_paths_cover_current_and_next(tmp_path: Path) -> None:
    h = Harness(tmp_path, ["a.jpg", "b.jpg", "c.jpg"])
    h.tick(0)
    protected = h.show.protected_paths()
    assert len(protected) == 2
    assert all(p.parent == h.library for p in protected)
    assert h.library / h.shown()[0] in protected


@pytest.mark.parametrize("names", [["a.jpg", "b.jpg"]])
def test_new_cycle_does_not_repeat_last_photo(tmp_path: Path, names: list[str]) -> None:
    h = Harness(tmp_path, names, cfg=CUT)
    for i in range(10):
        h.tick(i * 10)
    shown = h.shown()
    assert all(x != y for x, y in itertools.pairwise(shown))
