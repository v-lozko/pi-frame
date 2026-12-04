"""Test doubles for the display layer."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import Executor, Future
from pathlib import Path
from typing import Any, ParamSpec, TypeVar

from PIL import Image

P = ParamSpec("P")
T = TypeVar("T")

Call = tuple[Any, ...]


class FakeRenderer:
    """Frames are the tag string stored in the image's ``info`` ("untagged" for real images)."""

    def __init__(self, size: tuple[int, int] = (16, 9)) -> None:
        self.size = size
        self.calls: list[Call] = []

    def load(self, image: Image.Image) -> str:
        return str(image.info.get("tag", "untagged"))

    def show(self, frame: str) -> None:
        self.calls.append(("show", frame))

    def blend(self, old: str, new: str, alpha: float) -> None:
        self.calls.append(("blend", old, new, round(alpha, 3)))

    def blank(self) -> None:
        self.calls.append(("blank",))

    def poll_quit(self) -> bool:
        return False

    def close(self) -> None:
        self.calls.append(("close",))

    def take(self) -> list[Call]:
        calls, self.calls = self.calls, []
        return calls


class FakePower:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def on(self) -> None:
        self.calls.append("on")

    def off(self) -> None:
        self.calls.append("off")


def fake_prepare(path: Path, size: tuple[int, int]) -> Image.Image:
    if not path.exists():
        raise FileNotFoundError(path)
    img = Image.new("RGB", size)
    img.info["tag"] = path.name
    return img


def fake_message(text: str, size: tuple[int, int]) -> Image.Image:
    img = Image.new("RGB", size)
    img.info["tag"] = f"message:{text}"
    return img


class ImmediateExecutor(Executor):
    """Runs work synchronously inside ``submit``."""

    def submit(self, fn: Callable[P, T], /, *args: P.args, **kwargs: P.kwargs) -> Future[T]:
        future: Future[T] = Future()
        try:
            future.set_result(fn(*args, **kwargs))
        except Exception as exc:
            future.set_exception(exc)
        return future


class ManualExecutor(Executor):
    """Queues work until ``run_pending()`` is called, to simulate slow preloading."""

    def __init__(self) -> None:
        self.pending: list[Callable[[], None]] = []

    def submit(self, fn: Callable[P, T], /, *args: P.args, **kwargs: P.kwargs) -> Future[T]:
        future: Future[T] = Future()

        def run() -> None:
            try:
                future.set_result(fn(*args, **kwargs))
            except Exception as exc:
                future.set_exception(exc)

        self.pending.append(run)
        return future

    def run_pending(self) -> None:
        pending, self.pending = self.pending, []
        for run in pending:
            run()
