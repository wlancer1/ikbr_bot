from __future__ import annotations

from typing import List


def ema(values: List[float], period: int) -> float:
    if period <= 0:
        raise ValueError("period must be positive")
    if not values:
        raise ValueError("values cannot be empty")

    alpha = 2 / (period + 1)
    current = values[0]
    for value in values[1:]:
        current = (value * alpha) + (current * (1 - alpha))
    return current
