import unittest

from ibkr_bot.risk.position_sizer import PositionSizer


class RiskTests(unittest.TestCase):
    def test_calculates_shares_from_total_trade_risk(self):
        sizer = PositionSizer(account_equity=100_000, risk_percent=0.01, max_shares=10_000)

        self.assertEqual(sizer.shares_for(entry_price=100, stop_price=90), 100)

    def test_caps_shares_at_max_shares(self):
        sizer = PositionSizer(account_equity=100_000, risk_percent=0.01, max_shares=50)

        self.assertEqual(sizer.shares_for(entry_price=100, stop_price=90), 50)

    def test_rejects_too_small_stop_distance(self):
        sizer = PositionSizer(
            account_equity=100_000,
            risk_percent=0.01,
            max_shares=10_000,
            min_stop_points=5,
        )

        self.assertEqual(sizer.shares_for(entry_price=100, stop_price=98), 0)


if __name__ == "__main__":
    unittest.main()
