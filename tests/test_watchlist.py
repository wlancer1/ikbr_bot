import unittest

from ibkr_bot.data.watchlist import default_sp500_symbols, parse_symbols, unique_symbols


class WatchlistTests(unittest.TestCase):
    def test_parse_symbols_accepts_commas_semicolons_and_lines(self):
        self.assertEqual(parse_symbols("aapl, msft\nnvda;AAPL"), ["AAPL", "MSFT", "NVDA"])

    def test_unique_symbols_removes_empty_values_and_duplicates(self):
        self.assertEqual(unique_symbols([" aapl ", "", "AAPL", "msft"]), ["AAPL", "MSFT"])

    def test_default_sp500_symbols_can_be_limited(self):
        symbols = default_sp500_symbols(limit=3)

        self.assertEqual(len(symbols), 3)
        self.assertEqual(symbols[0], "AAPL")


if __name__ == "__main__":
    unittest.main()
