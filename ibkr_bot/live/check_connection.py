from __future__ import annotations

import argparse
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

from ibkr_bot.env_config import env_bool, env_float, env_int, env_str, load_app_env


def gateway_defaults(mode: str) -> Dict[str, Any]:
    if mode == "paper":
        return {"host": "127.0.0.1", "port": 4002, "client_id": 1}
    if mode == "live":
        return {"host": "127.0.0.1", "port": 4001, "client_id": 1}
    raise ValueError("mode must be paper or live")


def build_stock_contract(symbol: str) -> Dict[str, str]:
    return {
        "symbol": symbol.upper(),
        "secType": "STK",
        "exchange": "SMART",
        "currency": "USD",
    }


def market_data_type_code(name: str) -> int:
    mapping = {
        "live": 1,
        "frozen": 2,
        "delayed": 3,
        "delayed-frozen": 4,
    }
    if name not in mapping:
        raise ValueError("market data type must be live, frozen, delayed, or delayed-frozen")
    return mapping[name]


def extract_net_liquidation(account_values: Iterable[Any]) -> Optional[float]:
    for item in account_values:
        tag = _value_for(item, "tag")
        currency = _value_for(item, "currency")
        if tag == "NetLiquidation" and currency in ("USD", ""):
            return float(_value_for(item, "value"))
    return None


def _value_for(item: Any, field: str) -> Any:
    if isinstance(item, dict):
        return item.get(field)
    return getattr(item, field)


def run_check(
    *,
    host: str,
    port: int,
    client_id: int,
    stock: Optional[str],
    duration: str,
    what_to_show: str = "TRADES",
    use_rth: bool = True,
    market_data_type: str = "delayed",
    skip_history: bool = False,
    readonly: bool = True,
    timeout: float = 15,
    verbose: bool = False,
) -> Dict[str, Any]:
    try:
        from ib_insync import IB, Stock
    except ImportError as exc:
        raise RuntimeError("ib_insync is required. Install dependencies before IBKR checks.") from exc

    ib = IB()
    errors: List[str] = []

    def on_error(req_id: int, error_code: int, error_string: str, contract: Any) -> None:
        errors.append(f"{req_id} {error_code} {error_string} {contract}")

    ib.errorEvent += on_error
    try:
        _progress(verbose, "Connecting to IB Gateway...")
        ib.connect(host, port, clientId=client_id, readonly=readonly, timeout=timeout)
        ib.reqMarketDataType(market_data_type_code(market_data_type))
        _progress(verbose, "Connected. Reading account state...")
        accounts = ib.managedAccounts()
        account_values = ib.accountValues()
        positions = ib.positions()
        open_orders = ib.openOrders()
        _progress(verbose, "Account state read.")

        result: Dict[str, Any] = {
            "connected": ib.isConnected(),
            "accounts": accounts,
            "net_liquidation": extract_net_liquidation(account_values),
            "positions_count": len(positions),
            "open_orders_count": len(open_orders),
            "stock_contract": None,
            "daily_bars_count": None,
            "ib_errors": errors,
        }

        if stock:
            _progress(verbose, "Building stock contract...")
            contract_spec = build_stock_contract(stock)
            contract = Stock(
                symbol=contract_spec["symbol"],
                exchange=contract_spec["exchange"],
                currency=contract_spec["currency"],
            )
            _progress(verbose, "Qualifying stock contract...")
            qualified = ib.qualifyContracts(contract)
            result["stock_contract"] = str(qualified[0]) if qualified else None
            _progress(verbose, "Contract qualification finished.")

            if qualified and not skip_history:
                _progress(verbose, "Requesting historical daily bars...")
                bars = ib.reqHistoricalData(
                    qualified[0],
                    endDateTime="",
                    durationStr=duration,
                    barSizeSetting="1 day",
                    whatToShow=what_to_show,
                    useRTH=use_rth,
                    formatDate=1,
                    timeout=timeout,
                )
                result["daily_bars_count"] = len(bars)
                _progress(verbose, "Historical data request finished.")

        return result
    finally:
        if ib.isConnected():
            ib.disconnect()


def _progress(enabled: bool, message: str) -> None:
    if enabled:
        print(message, flush=True)


def parse_args(argv: Optional[Sequence[str]] = None, env: Optional[Mapping[str, str]] = None) -> argparse.Namespace:
    values = load_app_env(env)
    parser = argparse.ArgumentParser(description="Check IB Gateway connectivity without placing orders.")
    parser.add_argument("--mode", choices=["paper", "live"], default=env_str(values, "IBKR_MODE", "paper"))
    parser.add_argument("--host", default=env_str(values, "IBKR_HOST", ""))
    parser.add_argument("--port", type=int, default=env_int(values, "IBKR_PORT", 0))
    parser.add_argument("--client-id", type=int, default=env_int(values, "IBKR_CLIENT_ID", 0))
    parser.add_argument("--stock", default=env_str(values, "IBKR_STOCK", ""), help="US stock symbol, e.g. AAPL")
    parser.add_argument("--duration", default=env_str(values, "IBKR_DURATION", "30 D"))
    parser.add_argument("--what-to-show", default=env_str(values, "IBKR_WHAT_TO_SHOW", "TRADES"))
    parser.add_argument("--use-rth", action="store_true", default=env_bool(values, "IBKR_USE_RTH", True))
    parser.add_argument("--include-eth", dest="use_rth", action="store_false")
    parser.add_argument(
        "--market-data-type",
        choices=["live", "frozen", "delayed", "delayed-frozen"],
        default=env_str(values, "IBKR_MARKET_DATA_TYPE", "delayed"),
    )
    parser.add_argument("--skip-history", action="store_true", default=env_bool(values, "IBKR_SKIP_HISTORY", False))
    parser.add_argument("--timeout", type=float, default=env_float(values, "IBKR_TIMEOUT", 15))
    parser.add_argument(
        "--allow-trading",
        action="store_true",
        default=env_bool(values, "IBKR_ALLOW_TRADING", False),
        help="Connect without readonly mode.",
    )
    args = parser.parse_args(argv)
    defaults = gateway_defaults(args.mode)
    if not args.host:
        args.host = defaults["host"]
    if not args.port:
        args.port = defaults["port"]
    if not args.client_id:
        args.client_id = defaults["client_id"]
    if not args.stock:
        args.stock = None
    return args


def main() -> None:
    args = parse_args()
    result = run_check(
        host=args.host,
        port=args.port,
        client_id=args.client_id,
        stock=args.stock,
        duration=args.duration,
        what_to_show=args.what_to_show,
        use_rth=args.use_rth,
        market_data_type=args.market_data_type,
        skip_history=args.skip_history,
        readonly=not args.allow_trading,
        timeout=args.timeout,
        verbose=True,
    )

    for key, value in result.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
