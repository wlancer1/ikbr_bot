import unittest
from unittest.mock import patch

from ibkr_bot.execution.order_manager import OrderManager
from ibkr_bot.notifications.wechat import WeChatWebhookNotifier


class FakeIB:
    def __init__(self):
        self.placed_orders = []
        self.cancelled_orders = []
        self.account_summary_rows = []

    def placeOrder(self, contract, order):
        self.placed_orders.append((contract, order))
        return {"status": "submitted"}

    def cancelOrder(self, order):
        self.cancelled_orders.append(order)
        return {"status": "cancelled"}

    def accountSummary(self):
        return self.account_summary_rows


class FakeGateway:
    def __init__(self):
        self.ib = FakeIB()


class RecordingNotifier:
    def __init__(self):
        self.notifications = []

    def notify(self, notification):
        self.notifications.append(notification)


class OrderManagerNotificationTests(unittest.TestCase):
    def test_market_order_notifies_after_successful_submit(self):
        gateway = FakeGateway()
        notifier = RecordingNotifier()
        manager = OrderManager(gateway=gateway, notifier=notifier)
        contract = type("Contract", (), {"symbol": "AAPL"})()

        with patch("ib_insync.MarketOrder", lambda action, quantity: ("market", action, quantity)):
            result = manager.submit_market_order(contract, "BUY", 10)

        self.assertEqual(result, {"status": "submitted"})
        self.assertEqual(len(notifier.notifications), 1)
        notification = notifier.notifications[0]
        self.assertEqual(notification.event_type, "market_order_submitted")
        self.assertEqual(notification.symbol, "AAPL")
        self.assertEqual(notification.action, "BUY")
        self.assertEqual(notification.quantity, 10)
        self.assertEqual(notification.order_type, "市价单")

    def test_market_order_notification_includes_account_snapshot(self):
        gateway = FakeGateway()
        gateway.ib.account_summary_rows = [
            {"tag": "NetLiquidation", "value": "100532.18", "currency": "USD"},
            {"tag": "AvailableFunds", "value": "82410.55", "currency": "USD"},
            {"tag": "TotalCashValue", "value": "85203.11", "currency": "USD"},
        ]
        notifier = RecordingNotifier()
        manager = OrderManager(gateway=gateway, notifier=notifier)
        contract = {"symbol": "AAPL"}

        with patch("ib_insync.MarketOrder", lambda action, quantity: ("market", action, quantity)):
            manager.submit_market_order(contract, "BUY", 10)

        self.assertEqual(
            notifier.notifications[0].account_snapshot,
            {
                "net_liquidation": 100532.18,
                "available_funds": 82410.55,
                "cash_balance": 85203.11,
                "currency": "USD",
            },
        )

    def test_stop_order_notifies_after_successful_submit(self):
        gateway = FakeGateway()
        notifier = RecordingNotifier()
        manager = OrderManager(gateway=gateway, notifier=notifier)
        contract = {"symbol": "MSFT"}

        with patch("ib_insync.StopOrder", lambda action, quantity, stop_price: ("stop", action, quantity, stop_price)):
            result = manager.submit_stop_order(contract, "SELL", 5, 123.45)

        self.assertEqual(result, {"status": "submitted"})
        self.assertEqual(len(notifier.notifications), 1)
        notification = notifier.notifications[0]
        self.assertEqual(notification.event_type, "stop_order_submitted")
        self.assertEqual(notification.symbol, "MSFT")
        self.assertEqual(notification.action, "SELL")
        self.assertEqual(notification.quantity, 5)
        self.assertEqual(notification.order_type, "止损单")
        self.assertEqual(notification.stop_price, 123.45)

    def test_cancel_order_notifies_after_successful_cancel(self):
        gateway = FakeGateway()
        notifier = RecordingNotifier()
        manager = OrderManager(gateway=gateway, notifier=notifier)
        order = type("Order", (), {"orderId": 42})()

        result = manager.cancel_order(order)

        self.assertEqual(result, {"status": "cancelled"})
        self.assertEqual(len(notifier.notifications), 1)
        notification = notifier.notifications[0]
        self.assertEqual(notification.event_type, "order_cancelled")

    def test_filled_order_status_notifies_with_realized_pnl(self):
        gateway = FakeGateway()
        notifier = RecordingNotifier()
        manager = OrderManager(gateway=gateway, notifier=notifier)
        contract = {"symbol": "AAPL"}
        trade = type(
            "Trade",
            (),
            {
                "order": type("Order", (), {"orderId": 123456, "action": "SELL", "totalQuantity": 10})(),
                "orderStatus": type(
                    "OrderStatus",
                    (),
                    {"status": "Filled", "filled": 10, "remaining": 0, "avgFillPrice": 205.4},
                )(),
            },
        )()

        manager.notify_order_status(contract, trade, entry_price=192.35)

        notification = notifier.notifications[0]
        self.assertEqual(notification.event_type, "order_filled")
        self.assertEqual(notification.action, "SELL")
        self.assertEqual(notification.filled_quantity, 10)
        self.assertEqual(notification.average_fill_price, 205.4)
        self.assertEqual(notification.realized_pnl, 130.5)
        self.assertEqual(notification.pnl_percent, 6.78)

    def test_partially_filled_order_status_notifies_remaining_quantity(self):
        gateway = FakeGateway()
        notifier = RecordingNotifier()
        manager = OrderManager(gateway=gateway, notifier=notifier)
        contract = {"symbol": "AAPL"}
        trade = type(
            "Trade",
            (),
            {
                "order": type("Order", (), {"orderId": 123456, "action": "BUY", "totalQuantity": 10})(),
                "orderStatus": type(
                    "OrderStatus",
                    (),
                    {"status": "Submitted", "filled": 3, "remaining": 7, "avgFillPrice": 192.35},
                )(),
            },
        )()

        manager.notify_order_status(contract, trade)

        notification = notifier.notifications[0]
        self.assertEqual(notification.event_type, "order_partially_filled")
        self.assertEqual(notification.filled_quantity, 3)
        self.assertEqual(notification.cumulative_quantity, 3)
        self.assertEqual(notification.remaining_quantity, 7)

    def test_notification_failure_does_not_block_order_result(self):
        class FailingNotifier:
            def notify(self, notification):
                raise RuntimeError("wechat unavailable")

        gateway = FakeGateway()
        manager = OrderManager(gateway=gateway, notifier=FailingNotifier())
        contract = {"symbol": "AAPL"}

        with patch("ib_insync.MarketOrder", lambda action, quantity: ("market", action, quantity)):
            result = manager.submit_market_order(contract, "BUY", 10)

        self.assertEqual(result, {"status": "submitted"})

    def test_default_notifier_uses_wechat_webhook_environment_variable(self):
        with patch.dict(
            "os.environ",
            {"WECHAT_WEBHOOK_URL": "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=test"},
            clear=True,
        ):
            manager = OrderManager(gateway=FakeGateway())

        self.assertIsInstance(manager.notifier, WeChatWebhookNotifier)
        self.assertEqual(
            manager.notifier.webhook_url,
            "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=test",
        )


if __name__ == "__main__":
    unittest.main()
