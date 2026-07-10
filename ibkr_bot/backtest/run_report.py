from __future__ import annotations

import argparse
from pathlib import Path
from typing import Mapping, Optional, Sequence

from ibkr_bot.backtest.report import build_report, save_report_files
from ibkr_bot.backtest.run_backtest import load_weekly_csv
from ibkr_bot.config import DEFAULT_CONFIG, StrategyConfig
from ibkr_bot.env_config import env_float, env_path, env_str, load_app_env


def parse_args(argv: Optional[Sequence[str]] = None, env: Optional[Mapping[str, str]] = None) -> argparse.Namespace:
    values = load_app_env(env)
    parser = argparse.ArgumentParser(description="Generate a visual HTML backtest report.")
    parser.add_argument("csv", type=Path, help="Weekly CSV with timestamp,open,high,low,close columns")
    parser.add_argument("--symbol", default=env_str(values, "BACKTEST_SYMBOL", "AAPL"))
    parser.add_argument("--equity", type=float, default=env_float(values, "BACKTEST_EQUITY", 100_000))
    parser.add_argument("--daily-ema", type=float, default=env_float(values, "BACKTEST_DAILY_EMA", 1.0))
    parser.add_argument("--output-dir", type=Path, default=env_path(values, "REPORT_OUTPUT_DIR", Path("reports")))
    return parser.parse_args(argv)


def main() -> None:
    args = parse_args()

    config = StrategyConfig(
        symbol=args.symbol.upper(),
        risk_percent=DEFAULT_CONFIG.risk_percent,
        max_shares=DEFAULT_CONFIG.max_shares,
        min_stop_points=DEFAULT_CONFIG.min_stop_points,
        ema_period=DEFAULT_CONFIG.ema_period,
        donchian_entry_weeks=DEFAULT_CONFIG.donchian_entry_weeks,
        donchian_exit_weeks=DEFAULT_CONFIG.donchian_exit_weeks,
        atr_period_weeks=DEFAULT_CONFIG.atr_period_weeks,
        initial_stop_atr=DEFAULT_CONFIG.initial_stop_atr,
        trailing_stop_atr=DEFAULT_CONFIG.trailing_stop_atr,
    )
    report = build_report(
        symbol=args.symbol,
        weekly_bars=load_weekly_csv(args.csv),
        config=config,
        account_equity=args.equity,
        daily_ema=args.daily_ema,
    )
    paths = save_report_files(report, args.output_dir)
    print("json_path: %s" % paths["json"])
    print("html_path: %s" % paths["html"])


if __name__ == "__main__":
    main()
