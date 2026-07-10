from __future__ import annotations

import csv
from pathlib import Path
from typing import List

from ibkr_bot.models import Bar


class CsvBarStore:
    def __init__(self, root: Path):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def daily_path(self, symbol: str) -> Path:
        return self.root / ("%s_daily.csv" % symbol.upper())

    def weekly_path(self, symbol: str) -> Path:
        return self.root / ("%s_weekly.csv" % symbol.upper())

    def save_daily(self, symbol: str, bars: List[Bar]) -> Path:
        return self._save(self.daily_path(symbol), bars)

    def save_weekly(self, symbol: str, bars: List[Bar]) -> Path:
        return self._save(self.weekly_path(symbol), bars)

    def load_daily(self, symbol: str) -> List[Bar]:
        return self._load(self.daily_path(symbol))

    def load_weekly(self, symbol: str) -> List[Bar]:
        return self._load(self.weekly_path(symbol))

    def _save(self, path: Path, bars: List[Bar]) -> Path:
        with path.open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["timestamp", "open", "high", "low", "close"])
            writer.writeheader()
            for bar in bars:
                writer.writerow(
                    {
                        "timestamp": bar.timestamp,
                        "open": bar.open,
                        "high": bar.high,
                        "low": bar.low,
                        "close": bar.close,
                    }
                )
        return path

    def _load(self, path: Path) -> List[Bar]:
        bars: List[Bar] = []
        with path.open(newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                bars.append(
                    Bar(
                        row["timestamp"],
                        float(row["open"]),
                        float(row["high"]),
                        float(row["low"]),
                        float(row["close"]),
                    )
                )
        return bars
