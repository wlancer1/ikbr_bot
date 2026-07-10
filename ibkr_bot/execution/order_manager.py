from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from ibkr_bot.notifications.wechat import TradeNotification, build_notifier_from_env


@dataclass
class OrderManager:
    gateway: Any
    notifier: Any = None

    def __post_init__(self) -> None:
        if self.notifier is None:
            self.notifier = build_notifier_from_env()

    def submit_market_order(self, contract: Any, action: str, quantity: int) -> Any:
        from ib_insync import MarketOrder

        order = MarketOrder(action, quantity)
        result = self.gateway.ib.placeOrder(contract, order)
        self._notify(
            TradeNotification(
                event_type="market_order_submitted",
                symbol=_contract_symbol(contract),
                action=action,
                quantity=quantity,
                order_type="市价单",
                account_snapshot=self._account_snapshot(),
            )
        )
        return result

    def submit_stop_order(self, contract: Any, action: str, quantity: int, stop_price: float) -> Any:
        from ib_insync import StopOrder

        order = StopOrder(action, quantity, stop_price)
        result = self.gateway.ib.placeOrder(contract, order)
        self._notify(
            TradeNotification(
                event_type="stop_order_submitted",
                symbol=_contract_symbol(contract),
                action=action,
                quantity=quantity,
                order_type="止损单",
                stop_price=stop_price,
                account_snapshot=self._account_snapshot(),
            )
        )
        return result

    def cancel_order(self, order: Any) -> Any:
        result = self.gateway.ib.cancelOrder(order)
        self._notify(
            TradeNotification(
                event_type="order_cancelled",
                order_id=_value_for(order, "orderId"),
                account_snapshot=self._account_snapshot(),
            )
        )
        return result

    def notify_order_status(self, contract: Any, trade: Any, *, entry_price: Optional[float] = None) -> None:
        order = _value_for(trade, "order")
        status = _value_for(trade, "orderStatus")
        status_name = str(_value_for(status, "status") or "")
        filled = _number_or_none(_value_for(status, "filled"))
        remaining = _number_or_none(_value_for(status, "remaining"))
        average_fill_price = _number_or_none(_value_for(status, "avgFillPrice"))
        total_quantity = _number_or_none(_value_for(order, "totalQuantity"))

        if filled is None or filled <= 0:
            return

        event_type = "order_filled" if status_name == "Filled" or remaining == 0 else "order_partially_filled"
        action = _value_for(order, "action")
        realized_pnl = None
        pnl_percent = None
        if action == "SELL" and entry_price is not None and average_fill_price is not None:
            realized_pnl = round((average_fill_price - entry_price) * filled, 2)
            pnl_percent = round((average_fill_price / entry_price - 1) * 100, 2)

        self._notify(
            TradeNotification(
                event_type=event_type,
                symbol=_contract_symbol(contract),
                action=action,
                quantity=_int_or_none(total_quantity),
                order_id=_value_for(order, "orderId"),
                filled_quantity=_int_or_none(filled),
                cumulative_quantity=_int_or_none(filled),
                remaining_quantity=_int_or_none(remaining),
                average_fill_price=average_fill_price,
                entry_price=entry_price,
                realized_pnl=realized_pnl,
                pnl_percent=pnl_percent,
                account_snapshot=self._account_snapshot(),
            )
        )

    def _notify(self, notification: TradeNotification) -> None:
        try:
            self.notifier.notify(notification)
        except Exception:
            return None

    def _account_snapshot(self) -> Optional[dict]:
        account_summary = getattr(self.gateway.ib, "accountSummary", None)
        if account_summary is None:
            return None
        try:
            rows = account_summary()
        except Exception:
            return None

        snapshot = {}
        currency = "USD"
        for row in rows:
            tag = _value_for(row, "tag")
            value = _number_or_none(_value_for(row, "value"))
            if value is None:
                continue
            row_currency = _value_for(row, "currency")
            if row_currency:
                currency = row_currency
            if tag == "NetLiquidation":
                snapshot["net_liquidation"] = value
            elif tag == "AvailableFunds":
                snapshot["available_funds"] = value
            elif tag == "TotalCashValue":
                snapshot["cash_balance"] = value
        if not snapshot:
            return None
        snapshot["currency"] = currency
        return snapshot


def _contract_symbol(contract: Any) -> Optional[str]:
    if isinstance(contract, dict):
        return contract.get("symbol")
    return getattr(contract, "symbol", None)


def _value_for(item: Any, field: str) -> Any:
    if item is None:
        return None
    if isinstance(item, dict):
        return item.get(field)
    return getattr(item, field, None)


def _number_or_none(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _int_or_none(value: Optional[float]) -> Optional[int]:
    if value is None:
        return None
    return int(value)
