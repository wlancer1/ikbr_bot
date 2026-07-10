import tempfile
import unittest
from pathlib import Path

from ibkr_bot.backtest.portfolio import build_portfolio_report, build_portfolio_report_from_bars
from ibkr_bot.config import StrategyConfig
from ibkr_bot.data.store import CsvBarStore
from ibkr_bot.models import Bar


def sample_breakout_bars(prefix: str = "w"):
    return [
        Bar(f"{prefix}1", 10, 12, 9, 11),
        Bar(f"{prefix}2", 11, 13, 10, 12),
        Bar(f"{prefix}3", 12, 14, 11, 13),
        Bar(f"{prefix}4", 13, 15, 12, 15.5),
        Bar(f"{prefix}5", 15, 16, 14, 15),
        Bar(f"{prefix}6", 15, 15.5, 8, 8.5),
    ]


class PortfolioBacktestTests(unittest.TestCase):
    def test_build_portfolio_report_from_bars_returns_trades_and_curves(self):
        config = StrategyConfig(
            donchian_entry_weeks=3,
            donchian_exit_weeks=2,
            atr_period_weeks=2,
            max_shares=10,
            min_stop_points=0,
        )
        report = build_portfolio_report_from_bars(
            bars_by_symbol={"AAPL": sample_breakout_bars(), "MSFT": sample_breakout_bars()},
            requested_symbols=["AAPL", "MSFT"],
            account_equity=100_000,
            daily_ema=1,
            max_positions=1,
            config=config,
        )

        self.assertEqual(report["scope"], "portfolio")
        self.assertEqual(report["metrics"]["scanned_symbols"], 2)
        self.assertEqual(report["metrics"]["trades"], 1)
        self.assertGreaterEqual(len(report["equity_curve"]), 1)
        self.assertIn(report["trades"][0]["symbol"], ["AAPL", "MSFT"])

    def test_build_portfolio_report_loads_cached_weekly_data_and_skips_missing(self):
        config = StrategyConfig(
            donchian_entry_weeks=3,
            donchian_exit_weeks=2,
            atr_period_weeks=2,
            max_shares=10,
            min_stop_points=0,
        )
        with tempfile.TemporaryDirectory() as tmp:
            store = CsvBarStore(Path(tmp))
            store.save_weekly("AAPL", sample_breakout_bars())

            report = build_portfolio_report(
                symbols=["AAPL", "MSFT"],
                data_dir=tmp,
                account_equity=100_000,
                daily_ema=1,
                max_positions=5,
                config=config,
            )

            self.assertEqual(report["symbols"], ["AAPL"])
            self.assertEqual(report["skipped_symbols"], ["MSFT"])

    def test_portfolio_backtest_fills_next_open_and_stop_gap_at_open(self):
        config = StrategyConfig(
            donchian_entry_weeks=2,
            donchian_exit_weeks=2,
            atr_period_weeks=2,
            initial_stop_atr=2,
            trailing_stop_atr=3,
            max_shares=1,
            min_stop_points=0,
        )
        bars = [
            Bar("w1", 8, 10, 8, 9),
            Bar("w2", 9, 11, 9, 10),
            Bar("w3", 10, 12, 10, 13),
            Bar("w4", 20, 22, 18, 21),
            Bar("w5", 15, 17, 14, 16),
        ]

        report = build_portfolio_report_from_bars(
            bars_by_symbol={"AAPL": bars},
            requested_symbols=["AAPL"],
            account_equity=100_000,
            daily_ema=1,
            max_positions=1,
            config=config,
        )

        self.assertEqual(report["metrics"]["ending_equity"], 99_995)
        self.assertEqual(report["trades"][0]["entry_price"], 20)
        self.assertEqual(report["trades"][0]["exit_price"], 15)

    def test_portfolio_backtest_uses_dynamic_daily_ema_filter_when_daily_bars_are_available(self):
        config = StrategyConfig(
            donchian_entry_weeks=2,
            donchian_exit_weeks=2,
            atr_period_weeks=2,
            ema_period=3,
            max_shares=1,
            min_stop_points=0,
        )
        weekly = [
            Bar("2026-W01", 8, 10, 8, 9),
            Bar("2026-W02", 9, 11, 9, 10),
            Bar("2026-W03", 10, 12, 10, 13),
            Bar("2026-W04", 20, 22, 18, 21),
        ]
        daily = [
            Bar("2026-01-05", 20, 21, 19, 20),
            Bar("2026-01-06", 20, 21, 19, 19),
            Bar("2026-01-16", 10, 13, 10, 13),
        ]

        report = build_portfolio_report_from_bars(
            bars_by_symbol={"AAPL": weekly},
            daily_bars_by_symbol={"AAPL": daily},
            requested_symbols=["AAPL"],
            account_equity=100_000,
            daily_ema=1,
            max_positions=1,
            config=config,
        )

        self.assertEqual(report["metrics"]["trades"], 0)

    def test_portfolio_backtest_caps_entries_by_cash_and_gross_exposure(self):
        config = StrategyConfig(
            risk_percent=0.12,
            donchian_entry_weeks=2,
            donchian_exit_weeks=2,
            atr_period_weeks=2,
            initial_stop_atr=1,
            trailing_stop_atr=3,
            max_shares=100,
            min_stop_points=0,
        )
        bars = [
            Bar("w1", 80, 100, 80, 90),
            Bar("w2", 90, 100, 80, 90),
            Bar("w3", 90, 110, 90, 111),
            Bar("w4", 100, 105, 95, 100),
        ]

        report = build_portfolio_report_from_bars(
            bars_by_symbol={"AAPL": bars, "MSFT": bars},
            requested_symbols=["AAPL", "MSFT"],
            account_equity=1_000,
            daily_ema=1,
            max_positions=2,
            config=config,
        )

        self.assertLessEqual(report["metrics"]["gross_exposure_percent"], 100)
        self.assertEqual(sum(position["market_value"] for position in report["open_positions"]), 1_000)


if __name__ == "__main__":
    unittest.main()
