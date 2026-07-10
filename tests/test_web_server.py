import unittest

from ibkr_bot.web.server import parse_args, parse_bool, report_from_cache


class WebServerTests(unittest.TestCase):
    def test_parse_bool(self):
        self.assertTrue(parse_bool("1"))
        self.assertTrue(parse_bool("true"))
        self.assertFalse(parse_bool("0"))
        self.assertFalse(parse_bool(None))

    def test_parse_args_uses_env_defaults_and_cli_overrides(self):
        env = {"IBKR_BOT_HOST": "0.0.0.0", "IBKR_BOT_PORT": "9000"}

        defaults = parse_args([], env=env)
        override = parse_args(["--port", "9001"], env=env)

        self.assertEqual(defaults.host, "0.0.0.0")
        self.assertEqual(defaults.port, 9000)
        self.assertEqual(override.port, 9001)

    def test_report_from_cache_uses_cached_weekly_data(self):
        report = report_from_cache("AAPL", data_dir="data/market", equity=100_000, daily_ema=1)

        self.assertEqual(report["symbol"], "AAPL")
        self.assertIn("metrics", report)
        self.assertIn("equity_curve", report)


if __name__ == "__main__":
    unittest.main()
