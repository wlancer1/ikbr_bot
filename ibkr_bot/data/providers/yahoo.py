from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict, List
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from ibkr_bot.models import Bar


YAHOO_CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"


def yahoo_symbol(symbol: str) -> str:
    return symbol.strip().upper().replace(".", "-")


def yahoo_chart_url(symbol: str, range_: str = "10y", interval: str = "1d") -> str:
    query = urlencode(
        {
            "range": range_,
            "interval": interval,
            "events": "history",
            "includeAdjustedClose": "true",
        }
    )
    return "%s?%s" % (YAHOO_CHART_URL.format(symbol=yahoo_symbol(symbol)), query)


def parse_yahoo_chart_json(payload: Dict[str, Any]) -> List[Bar]:
    chart = payload.get("chart", {})
    if chart.get("error"):
        raise RuntimeError("Yahoo chart error: %s" % chart["error"])
    result = chart.get("result") or []
    if not result:
        return []

    first = result[0]
    timestamps = first.get("timestamp") or []
    quote = (first.get("indicators", {}).get("quote") or [{}])[0]
    opens = quote.get("open") or []
    highs = quote.get("high") or []
    lows = quote.get("low") or []
    closes = quote.get("close") or []
    adjusted_closes = ((first.get("indicators", {}).get("adjclose") or [{}])[0]).get("adjclose") or []

    bars: List[Bar] = []
    for index, timestamp in enumerate(timestamps):
        values = (opens[index], highs[index], lows[index], closes[index])
        if any(value is None for value in values):
            continue
        open_, high, low, close = (float(value) for value in values)
        adjusted_close = _value_at(adjusted_closes, index)
        if adjusted_close is not None and close:
            factor = float(adjusted_close) / close
            open_ *= factor
            high *= factor
            low *= factor
            close = float(adjusted_close)
        date = datetime.fromtimestamp(timestamp, tz=timezone.utc).date().isoformat()
        bars.append(Bar(date, open_, high, low, close))
    return bars


def _value_at(values: List[Any], index: int) -> Any:
    if index >= len(values):
        return None
    return values[index]


def fetch_daily_bars(symbol: str, timeout: float = 20, range_: str = "10y") -> List[Bar]:
    request = Request(
        yahoo_chart_url(symbol, range_=range_),
        headers={"User-Agent": "Mozilla/5.0"},
    )
    with urlopen(request, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))
    bars = parse_yahoo_chart_json(payload)
    if not bars:
        raise RuntimeError("No daily bars returned from Yahoo for %s" % symbol)
    return bars
