import unittest

from ibkr_bot.backtest.simple_backtest import run_simple_backtest
from ibkr_bot.config import StrategyConfig
from ibkr_bot.models import Bar


class BacktestTests(unittest.TestCase):
    def test_runs_basic_breakout_backtest(self):
        config = StrategyConfig(
            donchian_entry_weeks=3,
            donchian_exit_weeks=2,
            atr_period_weeks=2,
            max_shares=1,
        )
        bars = [
            Bar("w1", 10, 12, 9, 11),
            Bar("w2", 11, 13, 10, 12),
            Bar("w3", 12, 14, 11, 13),
            Bar("w4", 13, 15, 12, 15.5),
            Bar("w5", 15, 16, 14, 15),
            Bar("w6", 15, 15.5, 8, 8.5),
        ]

        result = run_simple_backtest(bars, config=config, account_equity=100_000, daily_ema=1)

        self.assertGreaterEqual(result.trades, 1)
        self.assertIn("ending_equity", result.metrics)

    def test_fills_entry_next_bar_open_and_stop_gap_at_open(self):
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

        result = run_simple_backtest(bars, config=config, account_equity=100_000, daily_ema=1)

        self.assertEqual(result.trades, 1)
        self.assertEqual(result.metrics["ending_equity"], 99_995)


if __name__ == "__main__":
    unittest.main()
