from __future__ import annotations

from typing import List

from ibkr_bot.models import Bar


def true_ranges(bars: List[Bar]) -> List[float]:
    if not bars:
        return []

    ranges = [bars[0].high - bars[0].low]
    for previous, current in zip(bars, bars[1:]):
        ranges.append(
            max(
                current.high - current.low,
                abs(current.high - previous.close),
                abs(current.low - previous.close),
            )
        )
    return ranges


def average_true_range(bars: List[Bar], period: int) -> float:
    if period <= 0:
        raise ValueError("period must be positive")
    if len(bars) < period:
        raise ValueError("not enough bars")

    ranges = true_ranges(bars)
    return sum(ranges[-period:]) / period
