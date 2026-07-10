import tempfile
import unittest
from pathlib import Path

from ibkr_bot.backtest.report import build_report, render_report_html, save_report_files
from ibkr_bot.config import StrategyConfig
from ibkr_bot.models import Bar


class BacktestReportTests(unittest.TestCase):
    def test_build_report_contains_equity_curve_and_trades(self):
        config = StrategyConfig(
            donchian_entry_weeks=3,
            donchian_exit_weeks=2,
            atr_period_weeks=2,
            max_shares=10,
            min_stop_points=0,
        )
        bars = [
            Bar("w1", 10, 12, 9, 11),
            Bar("w2", 11, 13, 10, 12),
            Bar("w3", 12, 14, 11, 13),
            Bar("w4", 13, 15, 12, 15.5),
            Bar("w5", 15, 16, 14, 15),
            Bar("w6", 15, 15.5, 8, 8.5),
        ]

        report = build_report(
            symbol="AAPL",
            weekly_bars=bars,
            config=config,
            account_equity=100_000,
            daily_ema=1,
        )

        self.assertEqual(report["symbol"], "AAPL")
        self.assertGreaterEqual(len(report["equity_curve"]), 1)
        self.assertGreaterEqual(len(report["trades"]), 1)
        self.assertIn("ending_equity", report["metrics"])
        self.assertIn("max_drawdown", report["metrics"])

    def test_render_report_html_embeds_report_payload(self):
        report = {
            "symbol": "AAPL",
            "metrics": {"ending_equity": 101000, "net_pnl": 1000, "trades": 1, "max_drawdown": 0},
            "equity_curve": [{"timestamp": "w1", "equity": 100000}],
            "drawdown_curve": [{"timestamp": "w1", "drawdown": 0}],
            "trades": [],
        }

        html = render_report_html(report)

        self.assertIn("Backtest Dashboard", html)
        self.assertIn("window.BACKTEST_REPORT", html)
        self.assertIn("AAPL", html)

    def test_save_report_files_writes_json_and_html(self):
        report = {
            "symbol": "AAPL",
            "metrics": {"ending_equity": 101000, "net_pnl": 1000, "trades": 1, "max_drawdown": 0},
            "equity_curve": [{"timestamp": "w1", "equity": 100000}],
            "drawdown_curve": [{"timestamp": "w1", "drawdown": 0}],
            "trades": [],
        }

        with tempfile.TemporaryDirectory() as tmp:
            paths = save_report_files(report, Path(tmp))

            self.assertTrue(paths["json"].exists())
            self.assertTrue(paths["html"].exists())


if __name__ == "__main__":
    unittest.main()
