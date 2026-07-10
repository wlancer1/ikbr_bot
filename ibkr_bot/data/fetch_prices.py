from __future__ import annotations

import argparse
from pathlib import Path
from typing import Mapping, Optional, Sequence

from ibkr_bot.data.bars import aggregate_weekly
from ibkr_bot.data.providers.stooq import fetch_daily_bars as fetch_stooq_daily_bars
from ibkr_bot.data.providers.yahoo import fetch_daily_bars as fetch_yahoo_daily_bars
from ibkr_bot.data.store import CsvBarStore
from ibkr_bot.env_config import env_float, env_path, env_str, load_app_env


def parse_args(argv: Optional[Sequence[str]] = None, env: Optional[Mapping[str, str]] = None) -> argparse.Namespace:
    values = load_app_env(env)
    parser = argparse.ArgumentParser(description="Fetch free daily stock data and cache daily/weekly CSVs.")
    parser.add_argument("--provider", choices=["yahoo", "stooq"], default=env_str(values, "MARKET_DATA_PROVIDER", "yahoo"))
    parser.add_argument("--symbol", default=env_str(values, "MARKET_DATA_SYMBOL", "AAPL"))
    parser.add_argument("--data-dir", type=Path, default=env_path(values, "MARKET_DATA_DIR", Path("data/market")))
    parser.add_argument("--timeout", type=float, default=env_float(values, "MARKET_DATA_TIMEOUT", 20))
    parser.add_argument("--range", default=env_str(values, "MARKET_DATA_RANGE", "10y"), help="Yahoo range, for example 1y, 5y, 10y, max")
    return parser.parse_args(argv)


def main() -> None:
    args = parse_args()

    if args.provider == "yahoo":
        daily = fetch_yahoo_daily_bars(args.symbol, timeout=args.timeout, range_=args.range)
    else:
        daily = fetch_stooq_daily_bars(args.symbol, timeout=args.timeout)
    weekly = aggregate_weekly(daily)
    store = CsvBarStore(args.data_dir)
    daily_path = store.save_daily(args.symbol, daily)
    weekly_path = store.save_weekly(args.symbol, weekly)

    print("symbol: %s" % args.symbol.upper())
    print("daily_bars: %s" % len(daily))
    print("weekly_bars: %s" % len(weekly))
    print("daily_path: %s" % daily_path)
    print("weekly_path: %s" % weekly_path)


if __name__ == "__main__":
    main()
