# WeChat Trade Notifications Design

## Goal

Send a WeChat Work group robot message whenever the bot submits or cancels a trade order.

## Architecture

Add a small notification boundary under `ibkr_bot/notifications`. The live order path stays responsible for IBKR calls, while the notifier only formats and delivers messages to a configured WeChat Work webhook.

`OrderManager` accepts an optional notifier. After a successful `placeOrder` or `cancelOrder` call, it sends a best-effort notification. Notification failures must not block the order operation.

## Configuration

Use the environment variable `WECHAT_WEBHOOK_URL`.

The webhook URL is treated as a secret and must not be committed to source files or docs.

If `WECHAT_WEBHOOK_URL` is not set, a no-op notifier is used and trading behavior is unchanged.

## Components

- `ibkr_bot/notifications/wechat.py`
  - `TradeNotification`: structured order notification data.
  - `NullNotifier`: no-op notifier for unconfigured environments.
  - `WeChatWebhookNotifier`: sends `msgtype=text` payloads with Python standard library HTTP APIs.
  - `build_notifier_from_env`: returns a webhook notifier when configured, otherwise `NullNotifier`.

- `ibkr_bot/execution/order_manager.py`
  - Accepts `notifier`.
  - Sends notifications after market orders, stop orders, and cancellations succeed.
  - Swallows notification exceptions so notification outages do not interrupt IBKR trading calls.

## Message Content

Each notification includes:

- event type: market order submitted, stop order submitted, or order cancelled
- symbol when available
- action when available
- quantity when available
- stop price for stop orders

## Testing

Use TDD:

- Add failing unit tests for market order notification.
- Add failing unit tests for stop order notification.
- Add failing unit tests for cancellation notification.
- Add notifier payload tests using an injected HTTP sender instead of real network calls.
- Add no-op notifier behavior for missing environment configuration.

## Risks

The first version is best effort only. If WeChat delivery fails, the order call still returns successfully. Durable retries can be added later by recording notification events to SQLite and sending from a worker.
