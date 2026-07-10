from __future__ import annotations

from pathlib import Path
from typing import Iterable, List, Optional


DEFAULT_SP500_SYMBOLS = [
    "AAPL",
    "MSFT",
    "NVDA",
    "AMZN",
    "META",
    "GOOGL",
    "GOOG",
    "BRK.B",
    "AVGO",
    "LLY",
    "JPM",
    "TSLA",
    "V",
    "UNH",
    "XOM",
    "MA",
    "COST",
    "WMT",
    "PG",
    "HD",
    "JNJ",
    "ORCL",
    "ABBV",
    "BAC",
    "KO",
    "NFLX",
    "MRK",
    "CVX",
    "CRM",
    "AMD",
    "PEP",
    "ADBE",
    "TMO",
    "LIN",
    "MCD",
    "CSCO",
    "ACN",
    "ABT",
    "WFC",
    "QCOM",
    "TXN",
    "GE",
    "INTU",
    "IBM",
    "AMGN",
    "NOW",
    "PM",
    "ISRG",
    "VZ",
    "CAT",
    "DIS",
    "GS",
    "SPGI",
    "RTX",
    "UBER",
    "PFE",
    "LOW",
    "BKNG",
    "AXP",
    "NEE",
]


def normalize_symbol(symbol: str) -> str:
    return symbol.strip().upper()


def unique_symbols(symbols: Iterable[str]) -> List[str]:
    seen = set()
    result: List[str] = []
    for symbol in symbols:
        normalized = normalize_symbol(symbol)
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        result.append(normalized)
    return result


def parse_symbols(text: str) -> List[str]:
    tokens = text.replace("\n", ",").replace(";", ",").split(",")
    return unique_symbols(tokens)


def read_symbols(path: Path) -> List[str]:
    return parse_symbols(path.read_text(encoding="utf-8"))


def default_sp500_symbols(limit: Optional[int] = None) -> List[str]:
    symbols = list(DEFAULT_SP500_SYMBOLS)
    if limit is not None:
        return symbols[: max(0, limit)]
    return symbols
