from __future__ import annotations

import itertools
import random
from pathlib import Path

from pi_frame.library.shuffle import ShuffleDeck


def photos(*names: str) -> list[Path]:
    return [Path("/lib") / n for n in names]


def deck(tmp_path: Path, seed: int = 0) -> ShuffleDeck:
    return ShuffleDeck(tmp_path / "state" / "shuffle.json", random.Random(seed))


def draw(d: ShuffleDeck, available: list[Path], n: int) -> list[Path]:
    picks: list[Path] = []
    for _ in range(n):
        pick = d.next(available)
        assert pick is not None
        picks.append(pick)
    return picks


def test_empty_library_returns_none(tmp_path: Path) -> None:
    assert deck(tmp_path).next([]) is None


def test_every_photo_shown_once_per_cycle(tmp_path: Path) -> None:
    available = photos(*(f"{i}.jpg" for i in range(10)))
    d = deck(tmp_path)
    assert sorted(draw(d, available, 10)) == sorted(available)


def test_no_immediate_repeat_across_cycles(tmp_path: Path) -> None:
    available = photos("a.jpg", "b.jpg", "c.jpg")
    for seed in range(50):
        d = deck(tmp_path / str(seed), seed)
        picks = draw(d, available, 30)
        assert all(x != y for x, y in itertools.pairwise(picks))


def test_single_photo_repeats(tmp_path: Path) -> None:
    d = deck(tmp_path)
    only = photos("only.jpg")
    assert draw(d, only, 3) == only * 3


def test_state_persists_across_instances(tmp_path: Path) -> None:
    available = photos(*(f"{i}.jpg" for i in range(6)))
    first = deck(tmp_path, seed=1)
    seen = draw(first, available, 3)
    second = deck(tmp_path, seed=2)  # e.g. after a reboot
    rest = draw(second, available, 3)
    assert sorted(seen + rest) == sorted(available)


def test_new_photo_joins_current_cycle(tmp_path: Path) -> None:
    d = deck(tmp_path)
    available = photos("a.jpg", "b.jpg")
    picks = draw(d, available, 1)
    available = [*available, Path("/lib/new.jpg")]
    picks += draw(d, available, 2)
    assert sorted(picks) == sorted(available)


def test_deleted_photo_is_never_returned(tmp_path: Path) -> None:
    d = deck(tmp_path)
    available = photos("a.jpg", "b.jpg", "c.jpg")
    d.next(available)
    remaining = available[1:]
    for _ in range(10):
        assert d.next(remaining) in remaining


def test_corrupt_state_file_starts_fresh(tmp_path: Path) -> None:
    state = tmp_path / "state" / "shuffle.json"
    state.parent.mkdir(parents=True)
    state.write_text("{garbage")
    d = ShuffleDeck(state, random.Random(0))
    available = photos("a.jpg", "b.jpg")
    assert sorted(draw(d, available, 2)) == sorted(available)


def test_wrong_shape_state_starts_fresh(tmp_path: Path) -> None:
    state = tmp_path / "shuffle.json"
    state.write_text('{"shown": 5, "last": ["x"]}')
    d = ShuffleDeck(state, random.Random(0))
    assert d.next(photos("a.jpg")) == Path("/lib/a.jpg")
