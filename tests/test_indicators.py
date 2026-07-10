import unittest

from ibkr_bot.indicators.atr import average_true_range
from ibkr_bot.indicators.donchian import donchian_bounds
from ibkr_bot.indicators.ema import ema
from ibkr_bot.models import Bar


class IndicatorTests(unittest.TestCase):
    def test_donchian_excludes_current_bar(self):
        bars = [
            Bar("2026-01-02", 10, 11, 9, 10),
            Bar("2026-01-09", 10, 12, 8, 11),
            Bar("2026-01-16", 11, 13, 10, 12),
            Bar("2026-01-23", 12, 99, 7, 98),
        ]

        upper, lower = donchian_bounds(bars, period=3)

        self.assertEqual(upper, 13)
        self.assertEqual(lower, 8)

    def test_atr_uses_true_range_average(self):
        bars = [
            Bar("2026-01-02", 10, 12, 9, 11),
            Bar("2026-01-09", 11, 14, 10, 13),
            Bar("2026-01-16", 13, 15, 12, 14),
        ]

        self.assertAlmostEqual(average_true_range(bars, period=2), 3.5)

    def test_ema_returns_last_ema_value(self):
        self.assertAlmostEqual(ema([10, 12, 14], period=3), 12.5)


if __name__ == "__main__":
    unittest.main()
