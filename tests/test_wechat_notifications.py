import json
import os
import tempfile
import unittest
from pathlib import Path

from ibkr_bot.notifications.wechat import (
    NullNotifier,
    TradeNotification,
    WeChatWebhookNotifier,
    build_notifier_from_env,
)


class WeChatNotificationTests(unittest.TestCase):
    def test_sends_text_payload_to_wechat_webhook(self):
        sent = []

        def sender(url, payload, timeout):
            sent.append((url, payload, timeout))

        notifier = WeChatWebhookNotifier(
            webhook_url="https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=test",
            sender=sender,
            timeout=3,
        )

        notifier.notify(
            TradeNotification(
                event_type="market_order_submitted",
                symbol="AAPL",
                action="BUY",
                quantity=10,
            )
        )

        self.assertEqual(len(sent), 1)
        url, payload, timeout = sent[0]
        self.assertEqual(url, "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=test")
        self.assertEqual(timeout, 3)

        body = json.loads(payload.decode("utf-8"))
        self.assertEqual(body["msgtype"], "text")
        self.assertIn("已提交订单", body["text"]["content"])
        self.assertIn("AAPL", body["text"]["content"])
        self.assertIn("买入", body["text"]["content"])
        self.assertIn("10", body["text"]["content"])

    def test_submitted_order_message_includes_account_snapshot(self):
        sent = []
        notifier = WeChatWebhookNotifier(
            webhook_url="https://example.test/webhook",
            sender=lambda url, payload, timeout: sent.append(payload),
        )

        notifier.notify(
            TradeNotification(
                event_type="market_order_submitted",
                symbol="AAPL",
                action="BUY",
                quantity=10,
                order_type="市价单",
                account_snapshot={
                    "net_liquidation": 100532.18,
                    "available_funds": 82410.55,
                    "cash_balance": 85203.11,
                    "currency": "USD",
                },
            )
        )

        content = json.loads(sent[0].decode("utf-8"))["text"]["content"]
        self.assertIn("账户净值：100,532.18 USD", content)
        self.assertIn("可用资金：82,410.55 USD", content)
        self.assertIn("现金余额：85,203.11 USD", content)

    def test_sell_fill_message_includes_realized_profit(self):
        sent = []
        notifier = WeChatWebhookNotifier(
            webhook_url="https://example.test/webhook",
            sender=lambda url, payload, timeout: sent.append(payload),
        )

        notifier.notify(
            TradeNotification(
                event_type="order_filled",
                symbol="AAPL",
                action="SELL",
                filled_quantity=10,
                average_fill_price=205.4,
                entry_price=192.35,
                realized_pnl=130.5,
                pnl_percent=6.78,
                order_id=123456,
                account_snapshot={"net_liquidation": 100612.7, "currency": "USD"},
            )
        )

        content = json.loads(sent[0].decode("utf-8"))["text"]["content"]
        self.assertIn("订单已成交", content)
        self.assertIn("方向：卖出", content)
        self.assertIn("成交均价：205.40", content)
        self.assertIn("买入均价：192.35", content)
        self.assertIn("本次盈亏：+130.50 USD", content)
        self.assertIn("收益率：+6.78%", content)

    def test_partial_fill_message_includes_remaining_quantity(self):
        sent = []
        notifier = WeChatWebhookNotifier(
            webhook_url="https://example.test/webhook",
            sender=lambda url, payload, timeout: sent.append(payload),
        )

        notifier.notify(
            TradeNotification(
                event_type="order_partially_filled",
                symbol="AAPL",
                action="BUY",
                filled_quantity=3,
                cumulative_quantity=3,
                quantity=10,
                remaining_quantity=7,
                average_fill_price=192.35,
            )
        )

        content = json.loads(sent[0].decode("utf-8"))["text"]["content"]
        self.assertIn("订单部分成交", content)
        self.assertIn("本次成交：3", content)
        self.assertIn("累计成交：3 / 10", content)
        self.assertIn("剩余数量：7", content)

    def test_sender_raises_when_wechat_returns_error_code(self):
        from ibkr_bot.notifications.wechat import WeChatWebhookError, validate_wechat_response

        with self.assertRaises(WeChatWebhookError):
            validate_wechat_response(b'{"errcode":93000,"errmsg":"invalid webhook"}')

    def test_stop_order_message_includes_stop_price(self):
        sent = []
        notifier = WeChatWebhookNotifier(
            webhook_url="https://example.test/webhook",
            sender=lambda url, payload, timeout: sent.append(payload),
        )

        notifier.notify(
            TradeNotification(
                event_type="stop_order_submitted",
                symbol="MSFT",
                action="SELL",
                quantity=5,
                stop_price=123.45,
            )
        )

        body = json.loads(sent[0].decode("utf-8"))
        self.assertIn("123.45", body["text"]["content"])

    def test_env_factory_returns_null_notifier_when_webhook_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            notifier = build_notifier_from_env({}, dotenv_path=Path(directory) / ".env")

        self.assertIsInstance(notifier, NullNotifier)

    def test_env_factory_returns_wechat_notifier_when_webhook_configured(self):
        notifier = build_notifier_from_env({"WECHAT_WEBHOOK_URL": "https://example.test/webhook"})

        self.assertIsInstance(notifier, WeChatWebhookNotifier)

    def test_env_factory_reads_webhook_from_dotenv_when_environment_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            dotenv_path = Path(directory) / ".env"
            dotenv_path.write_text(
                "WECHAT_WEBHOOK_URL=https://example.test/from-dotenv\n",
                encoding="utf-8",
            )

            notifier = build_notifier_from_env({}, dotenv_path=dotenv_path)

        self.assertIsInstance(notifier, WeChatWebhookNotifier)
        self.assertEqual(notifier.webhook_url, "https://example.test/from-dotenv")

    def test_env_factory_reads_dotenv_from_current_directory_by_default(self):
        original_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as directory:
            try:
                os.chdir(directory)
                Path(".env").write_text(
                    "WECHAT_WEBHOOK_URL=https://example.test/from-default-dotenv\n",
                    encoding="utf-8",
                )

                notifier = build_notifier_from_env({})
            finally:
                os.chdir(original_cwd)

        self.assertIsInstance(notifier, WeChatWebhookNotifier)
        self.assertEqual(notifier.webhook_url, "https://example.test/from-default-dotenv")


if __name__ == "__main__":
    unittest.main()
