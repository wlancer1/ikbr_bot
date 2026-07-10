from __future__ import annotations

from collections import OrderedDict
from datetime import datetime
from typing import Iterable, List

from ibkr_bot.models import Bar


def aggregate_weekly(daily_bars: Iterable[Bar]) -> List[Bar]:
    grouped = OrderedDict()
    for bar in daily_bars:
        date = datetime.strptime(str(bar.timestamp), "%Y-%m-%d").date()
        iso_year, iso_week, _ = date.isocalendar()
        key = "%04d-W%02d" % (iso_year, iso_week)
        grouped.setdefault(key, []).append(bar)

    weekly: List[Bar] = []
    for key, bars in grouped.items():
        weekly.append(
            Bar(
                key,
                bars[0].open,
                max(bar.high for bar in bars),
                min(bar.low for bar in bars),
                bars[-1].close,
            )
        )
    return weekly
