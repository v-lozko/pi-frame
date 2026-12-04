"""Quiet-hours logic (pure)."""

from __future__ import annotations

from datetime import time

from pi_frame.config import QuietHours


def is_quiet(now: time, quiet: QuietHours) -> bool:
    """True if ``now`` falls in the quiet window. Start is inclusive, end exclusive.

    Windows may wrap past midnight (e.g. 23:00-07:00). An empty window (start == end)
    is never quiet.
    """
    if not quiet.enabled or quiet.start == quiet.end:
        return False
    if quiet.start < quiet.end:
        return quiet.start <= now < quiet.end
    return now >= quiet.start or now < quiet.end
