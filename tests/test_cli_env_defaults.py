import unittest
from pathlib import Path

from ibkr_bot.backtest.run_backtest import parse_args as parse_backtest_args
from ibkr_bot.backtest.run_report import parse_args as parse_report_args
from ibkr_bot.data.fetch_prices import parse_args as parse_fetch_args


class CliEnvDefaultsTests(unittest.TestCase):
    def test_backtest_args_use_env_defaults_and_cli_overrides(self):
        env = {"BACKTEST_EQUITY": "250000", "BACKTEST_DAILY_EMA": "0.8"}

        defaults = parse_backtest_args(["examples/weekly_stock_sample.csv"], env=env)
        override = parse_backtest_args(
            ["examples/weekly_stock_sample.csv", "--equity", "300000"],
            env=env,
        )

        self.assertEqual(defaults.equity, 250000)
        self.assertEqual(defaults.daily_ema, 0.8)
        self.assertEqual(override.equity, 300000)

    def test_report_args_use_env_defaults_and_cli_overrides(self):
        env = {
            "BACKTEST_SYMBOL": "MSFT",
            "BACKTEST_EQUITY": "250000",
            "BACKTEST_DAILY_EMA": "0.8",
            "REPORT_OUTPUT_DIR": "reports/custom",
        }

        defaults = parse_report_args(["data/market/MSFT_weekly.csv"], env=env)
        override = parse_report_args(
            ["data/market/MSFT_weekly.csv", "--symbol", "AAPL"],
            env=env,
        )

        self.assertEqual(defaults.symbol, "MSFT")
        self.assertEqual(defaults.equity, 250000)
        self.assertEqual(defaults.daily_ema, 0.8)
        self.assertEqual(defaults.output_dir, Path("reports/custom"))
        self.assertEqual(override.symbol, "AAPL")

    def test_fetch_args_use_env_defaults_and_cli_overrides(self):
        env = {
            "MARKET_DATA_PROVIDER": "stooq",
            "MARKET_DATA_SYMBOL": "MSFT",
            "MARKET_DATA_DIR": "data/custom",
            "MARKET_DATA_TIMEOUT": "30",
            "MARKET_DATA_RANGE": "5y",
        }

        defaults = parse_fetch_args([], env=env)
        override = parse_fetch_args(["--symbol", "AAPL", "--provider", "yahoo"], env=env)

        self.assertEqual(defaults.provider, "stooq")
        self.assertEqual(defaults.symbol, "MSFT")
        self.assertEqual(defaults.data_dir, Path("data/custom"))
        self.assertEqual(defaults.timeout, 30)
        self.assertEqual(defaults.range, "5y")
        self.assertEqual(override.symbol, "AAPL")
        self.assertEqual(override.provider, "yahoo")


if __name__ == "__main__":
    unittest.main()
