from __future__ import annotations

import csv
from io import StringIO
from typing import List
from urllib.parse import urlencode
from urllib.request import urlopen

from ibkr_bot.models import Bar


STOOQ_DAILY_URL = "https://stooq.com/q/d/l/"


def stooq_symbol(symbol: str) -> str:
    normalized = symbol.strip().lower()
    if "." in normalized:
        return normalized
    return "%s.us" % normalized


def stooq_daily_url(symbol: str) -> str:
    query = urlencode({"s": stooq_symbol(symbol), "i": "d"})
    return "%s?%s" % (STOOQ_DAILY_URL, query)


def parse_stooq_csv(csv_text: str) -> List[Bar]:
    reader = csv.DictReader(StringIO(csv_text.strip()))
    bars: List[Bar] = []
    for row in reader:
        if not row or row.get("Date") in (None, "No data"):
            continue
        bars.append(
            Bar(
                row["Date"],
                float(row["Open"]),
                float(row["High"]),
                float(row["Low"]),
                float(row["Close"]),
            )
        )
    return bars


def fetch_daily_bars(symbol: str, timeout: float = 20) -> List[Bar]:
    with urlopen(stooq_daily_url(symbol), timeout=timeout) as response:
        text = response.read().decode("utf-8")
    bars = parse_stooq_csv(text)
    if not bars:
        raise RuntimeError("No daily bars returned from Stooq for %s" % symbol)
    return bars
