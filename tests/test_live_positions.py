import unittest
from types import SimpleNamespace

from ibkr_bot.live.positions import account_summary, fetch_live_positions, serialize_position


class FakeIB:
    def __init__(self):
        self.connected = False

    def connect(self, host, port, clientId, readonly, timeout):
        self.connected = True

    def isConnected(self):
        return self.connected

    def disconnect(self):
        self.connected = False

    def managedAccounts(self):
        return ["DU123"]

    def accountValues(self):
        return [
            {"tag": "NetLiquidation", "value": "100000.5", "currency": "USD"},
            {"tag": "BuyingPower", "value": "50000", "currency": "USD"},
            {"tag": "GrossPositionValue", "value": "25000", "currency": "USD"},
        ]

    def positions(self):
        contract = SimpleNamespace(
            symbol="AAPL",
            localSymbol="AAPL",
            secType="STK",
            exchange="NASDAQ",
            currency="USD",
            conId=123,
        )
        return [SimpleNamespace(account="DU123", contract=contract, position=10, avgCost=150)]

    def portfolio(self):
        contract = SimpleNamespace(symbol="AAPL", localSymbol="AAPL", conId=123)
        return [
            SimpleNamespace(
                contract=contract,
                marketPrice=160,
                marketValue=1600,
                unrealizedPNL=100,
                realizedPNL=0,
            )
        ]

    def openOrders(self):
        return [object()]


class LivePositionsTests(unittest.TestCase):
    def test_account_summary_extracts_core_values(self):
        summary = account_summary([
            {"tag": "NetLiquidation", "value": "100000", "currency": "USD"},
            {"tag": "AvailableFunds", "value": "30000", "currency": "USD"},
        ])

        self.assertEqual(summary["net_liquidation"], 100000)
        self.assertEqual(summary["available_funds"], 30000)
        self.assertEqual(summary["currency"], "USD")

    def test_serialize_position_combines_position_and_portfolio_item(self):
        contract = SimpleNamespace(symbol="MSFT", secType="STK", currency="USD", conId=456)
        position = SimpleNamespace(account="DU123", contract=contract, position=5, avgCost=200)
        portfolio = SimpleNamespace(marketPrice=220, marketValue=1100, unrealizedPNL=100, realizedPNL=0)

        row = serialize_position(position, portfolio)

        self.assertEqual(row["symbol"], "MSFT")
        self.assertEqual(row["quantity"], 5)
        self.assertEqual(row["market_value"], 1100)
        self.assertEqual(row["unrealized_pnl"], 100)
        self.assertEqual(row["pnl_percent"], 10)

    def test_fetch_live_positions_returns_snapshot(self):
        snapshot = fetch_live_positions(
            host="127.0.0.1",
            port=4002,
            client_id=9,
            ib_factory=FakeIB,
        )

        self.assertTrue(snapshot["connected"])
        self.assertEqual(snapshot["account"], "DU123")
        self.assertEqual(snapshot["metrics"]["positions"], 1)
        self.assertEqual(snapshot["metrics"]["open_orders"], 1)
        self.assertEqual(snapshot["positions"][0]["symbol"], "AAPL")


if __name__ == "__main__":
    unittest.main()
