import unittest

from ibkr_bot.config import StrategyConfig
from ibkr_bot.models import Bar, PositionState
from ibkr_bot.strategy.weekly_turtle_strategy import WeeklyTurtleStrategy


def rising_bars(count):
    return [
        Bar(f"2026-W{i:02d}", 100 + i, 102 + i, 99 + i, 101 + i)
        for i in range(count)
    ]


class StrategyTests(unittest.TestCase):
    def test_enters_when_weekly_close_breaks_previous_donchian_high_and_trend_filter_passes(self):
        config = StrategyConfig(donchian_entry_weeks=3, donchian_exit_weeks=2, atr_period_weeks=2)
        strategy = WeeklyTurtleStrategy(config)
        bars = [
            Bar("w1", 10, 12, 9, 11),
            Bar("w2", 11, 13, 10, 12),
            Bar("w3", 12, 14, 11, 13),
            Bar("w4", 13, 15, 12, 15.5),
        ]

        decision = strategy.evaluate_entry(weekly_bars=bars, daily_close=5000, daily_ema=4900)

        self.assertTrue(decision.should_enter)
        self.assertEqual(decision.reason, "weekly_breakout")

    def test_does_not_enter_when_trend_filter_fails(self):
        strategy = WeeklyTurtleStrategy(StrategyConfig(donchian_entry_weeks=3, atr_period_weeks=2))
        bars = rising_bars(4)

        decision = strategy.evaluate_entry(weekly_bars=bars, daily_close=4800, daily_ema=4900)

        self.assertFalse(decision.should_enter)
        self.assertEqual(decision.reason, "trend_filter_failed")

    def test_exits_when_weekly_close_breaks_previous_exit_low(self):
        strategy = WeeklyTurtleStrategy(StrategyConfig(donchian_exit_weeks=3))
        bars = [
            Bar("w1", 10, 12, 9, 11),
            Bar("w2", 11, 13, 10, 12),
            Bar("w3", 12, 14, 8, 13),
            Bar("w4", 13, 15, 11, 7.5),
        ]

        decision = strategy.evaluate_exit(weekly_bars=bars, has_position=True)

        self.assertTrue(decision.should_exit)
        self.assertEqual(decision.reason, "weekly_exit_break")

    def test_trailing_stop_only_moves_up(self):
        strategy = WeeklyTurtleStrategy(StrategyConfig(trailing_stop_atr=3))
        position = PositionState(
            active_contract="AAPL",
            position_side="long",
            position_size=1,
            entry_price=100,
            current_stop=90,
            highest_weekly_close_since_entry=110,
            atr_at_entry=4,
        )

        updated = strategy.update_trailing_stop(position, latest_weekly_close=115, atr=4)

        self.assertEqual(updated.current_stop, 103)
        self.assertEqual(updated.highest_weekly_close_since_entry, 115)


if __name__ == "__main__":
    unittest.main()
