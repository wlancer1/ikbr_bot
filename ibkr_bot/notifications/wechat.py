from __future__ import annotations

import json
import os
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Mapping, Optional


Sender = Callable[[str, bytes, float], None]


@dataclass(frozen=True)
class TradeNotification:
    event_type: str
    symbol: Optional[str] = None
    action: Optional[str] = None
    quantity: Optional[int] = None
    order_type: Optional[str] = None
    order_id: Optional[int] = None
    stop_price: Optional[float] = None
    limit_price: Optional[float] = None
    filled_quantity: Optional[int] = None
    cumulative_quantity: Optional[int] = None
    remaining_quantity: Optional[int] = None
    average_fill_price: Optional[float] = None
    entry_price: Optional[float] = None
    realized_pnl: Optional[float] = None
    pnl_percent: Optional[float] = None
    account_snapshot: Optional[Dict[str, float]] = None


class NullNotifier:
    def notify(self, notification: TradeNotification) -> None:
        return None


class WeChatWebhookError(RuntimeError):
    pass


class WeChatWebhookNotifier:
    def __init__(
        self,
        webhook_url: str,
        *,
        sender: Optional[Sender] = None,
        timeout: float = 10,
    ):
        self.webhook_url = webhook_url
        self.sender = sender or _send_http_request
        self.timeout = timeout

    def notify(self, notification: TradeNotification) -> None:
        payload = json.dumps(
            {
                "msgtype": "text",
                "text": {"content": _format_message(notification)},
            },
            ensure_ascii=False,
        ).encode("utf-8")
        self.sender(self.webhook_url, payload, self.timeout)


def build_notifier_from_env(
    env: Optional[Mapping[str, str]] = None,
    *,
    dotenv_path: Optional[Path] = None,
) -> object:
    values = os.environ if env is None else env
    webhook_url = values.get("WECHAT_WEBHOOK_URL")
    if not webhook_url:
        for dotenv in _dotenv_paths(dotenv_path):
            webhook_url = _read_dotenv_value(dotenv, "WECHAT_WEBHOOK_URL")
            if webhook_url:
                break
    if not webhook_url:
        return NullNotifier()
    return WeChatWebhookNotifier(webhook_url)


def _format_message(notification: TradeNotification) -> str:
    lines = [_event_title(notification.event_type)]
    if notification.symbol:
        lines.append(f"股票：{notification.symbol}")
    if notification.action:
        lines.append(f"方向：{_action_label(notification.action)}")
    if notification.quantity is not None:
        lines.append(f"数量：{notification.quantity}")
    if notification.order_type:
        lines.append(f"类型：{notification.order_type}")
    if notification.order_id is not None:
        lines.append(f"订单号：{notification.order_id}")
    if notification.limit_price is not None:
        lines.append(f"限价：{_format_number(notification.limit_price)}")
    if notification.stop_price is not None:
        lines.append(f"止损价：{_format_number(notification.stop_price)}")
    if notification.filled_quantity is not None:
        label = "本次成交" if notification.event_type == "order_partially_filled" else "成交数量"
        lines.append(f"{label}：{notification.filled_quantity}")
    if notification.cumulative_quantity is not None:
        total = notification.quantity if notification.quantity is not None else "?"
        lines.append(f"累计成交：{notification.cumulative_quantity} / {total}")
    if notification.remaining_quantity is not None:
        lines.append(f"剩余数量：{notification.remaining_quantity}")
    if notification.average_fill_price is not None:
        lines.append(f"成交均价：{_format_number(notification.average_fill_price)}")
    if notification.entry_price is not None:
        lines.append(f"买入均价：{_format_number(notification.entry_price)}")
    if notification.realized_pnl is not None:
        currency = _snapshot_currency(notification.account_snapshot)
        lines.append(f"本次盈亏：{_format_signed_money(notification.realized_pnl, currency)}")
    if notification.pnl_percent is not None:
        lines.append(f"收益率：{_format_signed_percent(notification.pnl_percent)}")
    _append_account_snapshot(lines, notification.account_snapshot)
    return "\n".join(lines)


def _event_title(event_type: str) -> str:
    return {
        "market_order_submitted": "已提交订单",
        "stop_order_submitted": "已提交订单",
        "order_cancelled": "订单已撤销",
        "order_filled": "订单已成交",
        "order_partially_filled": "订单部分成交",
        "order_error": "订单异常",
    }.get(event_type, f"交易通知：{event_type}")


def _action_label(action: str) -> str:
    return {
        "BUY": "买入",
        "SELL": "卖出",
    }.get(action.upper(), action)


def _format_number(value: float) -> str:
    return f"{value:,.2f}"


def _format_money(value: float, currency: str) -> str:
    return f"{value:,.2f} {currency}"


def _format_signed_money(value: float, currency: str) -> str:
    sign = "+" if value >= 0 else ""
    return f"{sign}{value:,.2f} {currency}"


def _format_signed_percent(value: float) -> str:
    sign = "+" if value >= 0 else ""
    return f"{sign}{value:,.2f}%"


def _snapshot_currency(snapshot: Optional[Dict[str, float]]) -> str:
    if snapshot is None:
        return "USD"
    return str(snapshot.get("currency", "USD"))


def _append_account_snapshot(lines: list, snapshot: Optional[Dict[str, float]]) -> None:
    if snapshot is None:
        return
    currency = _snapshot_currency(snapshot)
    if snapshot.get("net_liquidation") is not None:
        lines.append(f"账户净值：{_format_money(snapshot['net_liquidation'], currency)}")
    if snapshot.get("available_funds") is not None:
        lines.append(f"可用资金：{_format_money(snapshot['available_funds'], currency)}")
    if snapshot.get("cash_balance") is not None:
        lines.append(f"现金余额：{_format_money(snapshot['cash_balance'], currency)}")


def _read_dotenv_value(path: Path, key: str) -> Optional[str]:
    if not path.exists():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        name, value = stripped.split("=", 1)
        if name.strip() == key:
            return value.strip().strip('"').strip("'")
    return None


def _dotenv_paths(dotenv_path: Optional[Path]) -> list:
    if dotenv_path is not None:
        return [dotenv_path]
    project_root = Path(__file__).resolve().parents[2]
    paths = [Path.cwd() / ".env", project_root / ".env"]
    unique_paths = []
    for path in paths:
        if path not in unique_paths:
            unique_paths.append(path)
    return unique_paths


def validate_wechat_response(payload: bytes) -> None:
    try:
        body = json.loads(payload.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise WeChatWebhookError("Invalid WeChat webhook response") from exc
    errcode = body.get("errcode")
    if errcode not in (None, 0):
        errmsg = body.get("errmsg") or "unknown error"
        raise WeChatWebhookError("WeChat webhook error %s: %s" % (errcode, errmsg))


def _send_http_request(url: str, payload: bytes, timeout: float) -> None:
    request = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        validate_wechat_response(response.read())
