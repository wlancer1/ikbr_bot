from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple


def fetch_live_positions(
    *,
    host: str,
    port: int,
    client_id: int,
    timeout: float = 10,
    readonly: bool = True,
    ib_factory: Optional[Callable[[], Any]] = None,
) -> Dict[str, Any]:
    _ensure_event_loop()
    ib = _build_ib(ib_factory)
    try:
        ib.connect(host, port, clientId=client_id, readonly=readonly, timeout=timeout)
        account_values = list(ib.accountValues())
        positions = list(ib.positions())
        portfolio_items = list(ib.portfolio())
        open_orders = list(ib.openOrders())
        accounts = list(ib.managedAccounts())
        portfolio_by_key = _portfolio_lookup(portfolio_items)
        rows = [
            serialize_position(position, portfolio_by_key.get(_position_key(position)))
            for position in positions
        ]

        return {
            "connected": bool(ib.isConnected()),
            "readonly": readonly,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "host": host,
            "port": port,
            "client_id": client_id,
            "accounts": accounts,
            "account": accounts[0] if accounts else None,
            "account_summary": account_summary(account_values),
            "metrics": {
                "positions": len(rows),
                "open_orders": len(open_orders),
                "gross_position_value": _summary_float(account_values, "GrossPositionValue"),
                "net_liquidation": _summary_float(account_values, "NetLiquidation"),
                "unrealized_pnl": sum(float(row.get("unrealized_pnl") or 0) for row in rows),
                "market_value": sum(float(row.get("market_value") or 0) for row in rows),
            },
            "positions": rows,
        }
    finally:
        if getattr(ib, "isConnected", lambda: False)():
            ib.disconnect()


def serialize_position(position: Any, portfolio_item: Optional[Any] = None) -> Dict[str, Any]:
    contract = _value_for(position, "contract")
    quantity = float(_value_for(position, "position") or 0)
    avg_cost = _float_or_none(_value_for(position, "avgCost"))
    market_price = _float_or_none(_value_for(portfolio_item, "marketPrice")) if portfolio_item is not None else None
    market_value = _float_or_none(_value_for(portfolio_item, "marketValue")) if portfolio_item is not None else None
    unrealized_pnl = _float_or_none(_value_for(portfolio_item, "unrealizedPNL")) if portfolio_item is not None else None
    realized_pnl = _float_or_none(_value_for(portfolio_item, "realizedPNL")) if portfolio_item is not None else None
    if market_value is None and market_price is not None:
        market_value = quantity * market_price

    return {
        "account": _value_for(position, "account"),
        "symbol": _value_for(contract, "symbol") or _value_for(contract, "localSymbol"),
        "local_symbol": _value_for(contract, "localSymbol"),
        "sec_type": _value_for(contract, "secType"),
        "exchange": _value_for(contract, "exchange"),
        "currency": _value_for(contract, "currency"),
        "con_id": _value_for(contract, "conId"),
        "quantity": quantity,
        "avg_cost": avg_cost,
        "market_price": market_price,
        "market_value": market_value,
        "unrealized_pnl": unrealized_pnl,
        "realized_pnl": realized_pnl,
        "pnl_percent": _pnl_percent(unrealized_pnl, market_value),
    }


def account_summary(account_values: Iterable[Any]) -> Dict[str, Any]:
    wanted = {
        "NetLiquidation": "net_liquidation",
        "BuyingPower": "buying_power",
        "AvailableFunds": "available_funds",
        "GrossPositionValue": "gross_position_value",
        "UnrealizedPnL": "unrealized_pnl",
        "RealizedPnL": "realized_pnl",
        "TotalCashValue": "cash",
    }
    summary: Dict[str, Any] = {}
    for row in account_values:
        tag = _value_for(row, "tag")
        key = wanted.get(tag)
        if not key:
            continue
        value = _float_or_none(_value_for(row, "value"))
        summary[key] = value
        currency = _value_for(row, "currency")
        if currency:
            summary["currency"] = currency
    return summary


def _build_ib(ib_factory: Optional[Callable[[], Any]]) -> Any:
    if ib_factory is not None:
        return ib_factory()
    try:
        from ib_insync import IB
    except ImportError as exc:
        raise RuntimeError("ib_insync is required for live positions. Install dependencies first.") from exc
    return IB()


def _ensure_event_loop() -> None:
    try:
        asyncio.get_event_loop()
    except RuntimeError:
        asyncio.set_event_loop(asyncio.new_event_loop())


def _portfolio_lookup(portfolio_items: Iterable[Any]) -> Dict[Tuple[Any, Any], Any]:
    lookup: Dict[Tuple[Any, Any], Any] = {}
    for item in portfolio_items:
        contract = _value_for(item, "contract")
        lookup[_contract_key(contract)] = item
    return lookup


def _position_key(position: Any) -> Tuple[Any, Any]:
    return _contract_key(_value_for(position, "contract"))


def _contract_key(contract: Any) -> Tuple[Any, Any]:
    con_id = _value_for(contract, "conId")
    symbol = _value_for(contract, "symbol") or _value_for(contract, "localSymbol")
    return con_id, symbol


def _summary_float(account_values: Iterable[Any], tag: str) -> Optional[float]:
    for row in account_values:
        if _value_for(row, "tag") == tag:
            return _float_or_none(_value_for(row, "value"))
    return None


def _pnl_percent(unrealized_pnl: Optional[float], market_value: Optional[float]) -> Optional[float]:
    if unrealized_pnl is None or market_value in (None, 0):
        return None
    cost_basis = market_value - unrealized_pnl
    if cost_basis == 0:
        return None
    return round(unrealized_pnl / cost_basis * 100, 2)


def _value_for(item: Any, field: str) -> Any:
    if item is None:
        return None
    if isinstance(item, dict):
        return item.get(field)
    return getattr(item, field, None)


def _float_or_none(value: Any) -> Optional[float]:
    if value in (None, ""):
        return None
    return float(value)
