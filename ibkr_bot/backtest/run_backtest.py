from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import List, Mapping, Optional, Sequence

from ibkr_bot.backtest.simple_backtest import run_simple_backtest
from ibkr_bot.config import DEFAULT_CONFIG
from ibkr_bot.env_config import env_float, load_app_env
from ibkr_bot.models import Bar


def load_weekly_csv(path: Path) -> List[Bar]:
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


def parse_args(argv: Optional[Sequence[str]] = None, env: Optional[Mapping[str, str]] = None) -> argparse.Namespace:
    values = load_app_env(env)
    parser = argparse.ArgumentParser(description="Run a simple weekly US stock backtest.")
    parser.add_argument("csv", type=Path, help="CSV with timestamp,open,high,low,close columns")
    parser.add_argument("--equity", type=float, default=env_float(values, "BACKTEST_EQUITY", 100_000))
    parser.add_argument("--daily-ema", type=float, default=env_float(values, "BACKTEST_DAILY_EMA", 1.0))
    return parser.parse_args(argv)


def main() -> None:
    args = parse_args()

    result = run_simple_backtest(
        load_weekly_csv(args.csv),
        config=DEFAULT_CONFIG,
        account_equity=args.equity,
        daily_ema=args.daily_ema,
    )

    for key, value in result.metrics.items():
        print(f"{key}: {value:.2f}")
    print(f"trades: {result.trades}")


if __name__ == "__main__":
    main()
