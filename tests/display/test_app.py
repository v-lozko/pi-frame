from __future__ import annotations

from datetime import time
from pathlib import Path

from pi_frame.config import Config, LibraryConfig, ScreenConfig
from pi_frame.display.app import DisplayApp
from tests.conftest import MakeImage
from tests.display.fakes import FakePower, FakeRenderer, ImmediateExecutor


class QuittingRenderer(FakeRenderer):
    def __init__(self, quit_after: int) -> None:
        super().__init__()
        self.polls = 0
        self.quit_after = quit_after

    def poll_quit(self) -> bool:
        self.polls += 1
        return self.polls > self.quit_after


def make_config(tmp_path: Path) -> Config:
    return Config(
        library=LibraryConfig(
            photo_dir=tmp_path / "library",
            inbox_dir=tmp_path / "inbox",
            state_dir=tmp_path / "state",
        ),
        screen=ScreenConfig(width=64, height=36, power="blank"),
    )


def test_inbox_photo_flows_to_screen(tmp_path: Path, make_image: MakeImage) -> None:
    cfg = make_config(tmp_path)
    renderer = FakeRenderer()
    app = DisplayApp(cfg, renderer, FakePower(), executor=ImmediateExecutor())
    make_image(name="holiday.jpg", directory=cfg.library.inbox_dir, size=(200, 100))

    app.step(0, time(12))
    assert renderer.take() == [("show", "untagged")]  # the "No photos yet" message
    assert app.slideshow.protected_paths() == frozenset()

    app.importer.run_once()  # sees the file
    app.importer.run_once()  # file is stable: processed into the library
    (photo,) = cfg.library.photo_dir.iterdir()

    app.step(10, time(12))
    assert renderer.take() == [("show", "untagged")]
    assert app.slideshow.protected_paths() == {photo}
    assert (cfg.library.state_dir / "shuffle.json").exists()


def test_run_stops_on_quit_and_cleans_up(tmp_path: Path) -> None:
    renderer = QuittingRenderer(quit_after=3)
    app = DisplayApp(make_config(tmp_path), renderer, FakePower(), executor=ImmediateExecutor())
    app.run()
    assert renderer.polls == 4
    assert ("close",) in renderer.calls
    assert not app.importer.is_alive()


def test_stop_event_ends_run(tmp_path: Path) -> None:
    renderer = QuittingRenderer(quit_after=10**9)
    app = DisplayApp(make_config(tmp_path), renderer, FakePower(), executor=ImmediateExecutor())
    app.request_stop()
    app.run()
    assert ("close",) in renderer.calls
