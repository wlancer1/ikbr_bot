from __future__ import annotations

from typing import List, Tuple

from ibkr_bot.models import Bar


def donchian_bounds(bars: List[Bar], period: int) -> Tuple[float, float]:
    """Return previous-period Donchian upper/lower, excluding the current bar."""
    if period <= 0:
        raise ValueError("period must be positive")
    if len(bars) <= period:
        raise ValueError("not enough bars to exclude current bar")

    window = bars[-period - 1 : -1]
    return max(bar.high for bar in window), min(bar.low for bar in window)
