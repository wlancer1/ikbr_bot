import tempfile
import unittest
from pathlib import Path

from ibkr_bot.data.bars import aggregate_weekly
from ibkr_bot.data.providers.stooq import parse_stooq_csv, stooq_symbol
from ibkr_bot.data.providers.yahoo import parse_yahoo_chart_json, yahoo_symbol
from ibkr_bot.data.store import CsvBarStore
from ibkr_bot.models import Bar


class MarketDataTests(unittest.TestCase):
    def test_maps_us_stock_symbol_to_stooq_symbol(self):
        self.assertEqual(stooq_symbol("AAPL"), "aapl.us")

    def test_parses_stooq_daily_csv(self):
        csv_text = "\n".join(
            [
                "Date,Open,High,Low,Close,Volume",
                "2026-01-02,100,110,95,105,1000",
                "2026-01-05,105,112,101,111,2000",
            ]
        )

        bars = parse_stooq_csv(csv_text)

        self.assertEqual(len(bars), 2)
        self.assertEqual(bars[0], Bar("2026-01-02", 100, 110, 95, 105))

    def test_maps_us_stock_symbol_to_yahoo_symbol(self):
        self.assertEqual(yahoo_symbol("brk.b"), "BRK-B")

    def test_parses_yahoo_chart_json(self):
        payload = {
            "chart": {
                "result": [
                    {
                        "timestamp": [1767225600, 1767312000],
                        "indicators": {
                            "quote": [
                                {
                                    "open": [100, 105],
                                    "high": [110, 112],
                                    "low": [95, 101],
                                    "close": [105, 111],
                                }
                            ]
                        },
                    }
                ],
                "error": None,
            }
        }

        bars = parse_yahoo_chart_json(payload)

        self.assertEqual(len(bars), 2)
        self.assertEqual(bars[0], Bar("2026-01-01", 100, 110, 95, 105))

    def test_parses_yahoo_chart_json_with_adjusted_ohlc(self):
        payload = {
            "chart": {
                "result": [
                    {
                        "timestamp": [1767225600],
                        "indicators": {
                            "quote": [
                                {
                                    "open": [100],
                                    "high": [120],
                                    "low": [80],
                                    "close": [100],
                                }
                            ],
                            "adjclose": [{"adjclose": [50]}],
                        },
                    }
                ],
                "error": None,
            }
        }

        bars = parse_yahoo_chart_json(payload)

        self.assertEqual(bars, [Bar("2026-01-01", 50, 60, 40, 50)])

    def test_csv_store_round_trips_daily_bars(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = CsvBarStore(Path(tmp))
            bars = [Bar("2026-01-02", 100, 110, 95, 105)]

            store.save_daily("AAPL", bars)

            self.assertEqual(store.load_daily("AAPL"), bars)

    def test_aggregates_daily_bars_to_weekly_bars(self):
        bars = [
            Bar("2026-01-05", 100, 102, 99, 101),
            Bar("2026-01-06", 101, 105, 100, 104),
            Bar("2026-01-09", 104, 106, 103, 105),
            Bar("2026-01-12", 105, 107, 104, 106),
        ]

        weekly = aggregate_weekly(bars)

        self.assertEqual(len(weekly), 2)
        self.assertEqual(weekly[0], Bar("2026-W02", 100, 106, 99, 105))
        self.assertEqual(weekly[1], Bar("2026-W03", 105, 107, 104, 106))


if __name__ == "__main__":
    unittest.main()
