from __future__ import annotations

from datetime import time

import pytest

from pi_frame.config import QuietHours
from pi_frame.schedule import is_quiet

OVERNIGHT = QuietHours(enabled=True, start=time(23, 0), end=time(7, 0))
DAYTIME = QuietHours(enabled=True, start=time(9, 0), end=time(17, 0))


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        (time(22, 59), False),
        (time(23, 0), True),
        (time(2, 0), True),
        (time(6, 59), True),
        (time(7, 0), False),
        (time(12, 0), False),
    ],
)
def test_overnight_window(now: time, expected: bool) -> None:
    assert is_quiet(now, OVERNIGHT) is expected


@pytest.mark.parametrize(
    ("now", "expected"),
    [(time(8, 59), False), (time(9, 0), True), (time(16, 59), True), (time(17, 0), False)],
)
def test_same_day_window(now: time, expected: bool) -> None:
    assert is_quiet(now, DAYTIME) is expected


def test_disabled_is_never_quiet() -> None:
    qh = QuietHours(enabled=False, start=time(0, 0), end=time(23, 59))
    assert is_quiet(time(12, 0), qh) is False


def test_equal_start_and_end_is_never_quiet() -> None:
    qh = QuietHours(enabled=True, start=time(8, 0), end=time(8, 0))
    assert is_quiet(time(8, 0), qh) is False
