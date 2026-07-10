import unittest

from ibkr_bot.live.check_connection import (
    build_stock_contract,
    market_data_type_code,
    extract_net_liquidation,
    gateway_defaults,
    parse_args,
)


class LiveCheckConnectionTests(unittest.TestCase):
    def test_gateway_defaults_use_ib_gateway_paper_port(self):
        defaults = gateway_defaults("paper")

        self.assertEqual(defaults["host"], "127.0.0.1")
        self.assertEqual(defaults["port"], 4002)

    def test_gateway_defaults_use_ib_gateway_live_port(self):
        defaults = gateway_defaults("live")

        self.assertEqual(defaults["port"], 4001)

    def test_parse_args_uses_env_defaults_and_cli_overrides(self):
        env = {
            "IBKR_MODE": "paper",
            "IBKR_HOST": "192.0.2.10",
            "IBKR_PORT": "4102",
            "IBKR_CLIENT_ID": "7",
            "IBKR_STOCK": "MSFT",
            "IBKR_TIMEOUT": "25",
        }

        defaults = parse_args([], env=env)
        override = parse_args(["--stock", "AAPL", "--client-id", "8"], env=env)

        self.assertEqual(defaults.host, "192.0.2.10")
        self.assertEqual(defaults.port, 4102)
        self.assertEqual(defaults.client_id, 7)
        self.assertEqual(defaults.stock, "MSFT")
        self.assertEqual(defaults.timeout, 25)
        self.assertEqual(override.stock, "AAPL")
        self.assertEqual(override.client_id, 8)

    def test_extracts_net_liquidation_value(self):
        rows = [
            {"tag": "BuyingPower", "value": "50000", "currency": "USD"},
            {"tag": "NetLiquidation", "value": "100000.50", "currency": "USD"},
        ]

        self.assertEqual(extract_net_liquidation(rows), 100000.50)

    def test_builds_us_stock_contract_spec(self):
        contract = build_stock_contract("AAPL")

        self.assertEqual(contract["symbol"], "AAPL")
        self.assertEqual(contract["secType"], "STK")
        self.assertEqual(contract["exchange"], "SMART")
        self.assertEqual(contract["currency"], "USD")

    def test_maps_market_data_type_names_to_ib_codes(self):
        self.assertEqual(market_data_type_code("live"), 1)
        self.assertEqual(market_data_type_code("frozen"), 2)
        self.assertEqual(market_data_type_code("delayed"), 3)
        self.assertEqual(market_data_type_code("delayed-frozen"), 4)


if __name__ == "__main__":
    unittest.main()
