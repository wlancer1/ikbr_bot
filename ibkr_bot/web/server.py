from __future__ import annotations

import argparse
import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Mapping, Optional, Sequence
from urllib.parse import parse_qs, urlparse

from ibkr_bot.backtest.portfolio import build_portfolio_report
from ibkr_bot.backtest.report import build_report
from ibkr_bot.config import DEFAULT_CONFIG, StrategyConfig
from ibkr_bot.data.bars import aggregate_weekly
from ibkr_bot.data.providers.yahoo import fetch_daily_bars
from ibkr_bot.data.store import CsvBarStore
from ibkr_bot.data.watchlist import default_sp500_symbols, parse_symbols
from ibkr_bot.env_config import env_float, env_int, env_str, load_app_env
from ibkr_bot.live.check_connection import gateway_defaults
from ibkr_bot.live.positions import fetch_live_positions


ROOT = Path(__file__).resolve().parents[2]
WEB_ROOT = ROOT / "web" / "dashboard"
APP_ENV = load_app_env()


def parse_bool(value: Optional[str]) -> bool:
    return str(value or "").lower() in ("1", "true", "yes", "y")


def parse_args(argv: Optional[Sequence[str]] = None, env: Optional[Mapping[str, str]] = None) -> argparse.Namespace:
    values = load_app_env(env)
    parser = argparse.ArgumentParser(description="Run the interactive React backtest dashboard.")
    parser.add_argument("--host", default=env_str(values, "IBKR_BOT_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=env_int(values, "IBKR_BOT_PORT", 8000))
    return parser.parse_args(argv)


def ensure_market_data(symbol: str, data_dir: str, refresh: bool, range_: str, timeout: float) -> Path:
    store = CsvBarStore(Path(data_dir))
    weekly_path = store.weekly_path(symbol)
    if refresh or not weekly_path.exists():
        daily = fetch_daily_bars(symbol, timeout=timeout, range_=range_)
        weekly = aggregate_weekly(daily)
        store.save_daily(symbol, daily)
        store.save_weekly(symbol, weekly)
    return weekly_path


def report_from_cache(symbol: str, data_dir: str, equity: float, daily_ema: float) -> Dict[str, Any]:
    store = CsvBarStore(Path(data_dir))
    weekly = store.load_weekly(symbol)
    config = StrategyConfig(
        symbol=symbol.upper(),
        risk_percent=DEFAULT_CONFIG.risk_percent,
        max_shares=DEFAULT_CONFIG.max_shares,
        min_stop_points=DEFAULT_CONFIG.min_stop_points,
        ema_period=DEFAULT_CONFIG.ema_period,
        donchian_entry_weeks=DEFAULT_CONFIG.donchian_entry_weeks,
        donchian_exit_weeks=DEFAULT_CONFIG.donchian_exit_weeks,
        atr_period_weeks=DEFAULT_CONFIG.atr_period_weeks,
        initial_stop_atr=DEFAULT_CONFIG.initial_stop_atr,
        trailing_stop_atr=DEFAULT_CONFIG.trailing_stop_atr,
    )
    return build_report(
        symbol=symbol,
        weekly_bars=weekly,
        config=config,
        account_equity=equity,
        daily_ema=daily_ema,
    )


def ensure_market_data_for_symbols(
    symbols: list[str],
    data_dir: str,
    refresh: bool,
    range_: str,
    timeout: float,
) -> Dict[str, str]:
    errors: Dict[str, str] = {}
    for symbol in symbols:
        try:
            ensure_market_data(symbol, data_dir, refresh, range_, timeout)
        except Exception as exc:
            errors[symbol] = str(exc)
    return errors


def portfolio_from_cache(
    symbols: list[str],
    data_dir: str,
    equity: float,
    daily_ema: float,
    max_positions: int,
) -> Dict[str, Any]:
    return build_portfolio_report(
        symbols=symbols,
        data_dir=data_dir,
        account_equity=equity,
        daily_ema=daily_ema,
        max_positions=max_positions,
    )


class DashboardHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args: Any, **kwargs: Any):
        super().__init__(*args, directory=str(WEB_ROOT), **kwargs)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/report":
            self._handle_report(parsed.query)
            return
        if parsed.path == "/api/portfolio":
            self._handle_portfolio(parsed.query)
            return
        if parsed.path == "/api/watchlist/default":
            self._handle_default_watchlist(parsed.query)
            return
        if parsed.path == "/api/live/positions":
            self._handle_live_positions(parsed.query)
            return
        if parsed.path == "/api/health":
            self._send_json({"ok": True})
            return
        if parsed.path == "/":
            self.path = "/index.html"
        super().do_GET()

    def _handle_report(self, query: str) -> None:
        params = parse_qs(query)
        symbol = (params.get("symbol") or [env_str(APP_ENV, "BACKTEST_SYMBOL", "AAPL")])[0].upper()
        data_dir = (params.get("dataDir") or [env_str(APP_ENV, "MARKET_DATA_DIR", "data/market")])[0]
        refresh = parse_bool((params.get("refresh") or [None])[0])
        range_ = (params.get("range") or [env_str(APP_ENV, "MARKET_DATA_RANGE", "10y")])[0]
        equity = float((params.get("equity") or [str(env_float(APP_ENV, "BACKTEST_EQUITY", 100_000))])[0])
        daily_ema = float((params.get("dailyEma") or [str(env_float(APP_ENV, "BACKTEST_DAILY_EMA", 1.0))])[0])
        timeout = float((params.get("timeout") or [str(env_float(APP_ENV, "MARKET_DATA_TIMEOUT", 20))])[0])

        try:
            ensure_market_data(symbol, data_dir, refresh, range_, timeout)
            report = report_from_cache(symbol, data_dir, equity, daily_ema)
            report["data"] = {
                "provider": "yahoo",
                "data_dir": data_dir,
                "range": range_,
                "refreshed": refresh,
            }
            self._send_json(report)
        except Exception as exc:
            self._send_json({"error": str(exc)}, status=500)

    def _handle_portfolio(self, query: str) -> None:
        params = parse_qs(query)
        max_symbols = int((params.get("maxSymbols") or [str(env_int(APP_ENV, "PORTFOLIO_MAX_SYMBOLS", 20))])[0])
        raw_symbols = (params.get("symbols") or [""])[0]
        symbols = parse_symbols(raw_symbols) if raw_symbols.strip() else default_sp500_symbols(limit=max_symbols)
        symbols = symbols[:max(1, max_symbols)]
        data_dir = (params.get("dataDir") or [env_str(APP_ENV, "MARKET_DATA_DIR", "data/market")])[0]
        refresh = parse_bool((params.get("refresh") or [None])[0])
        range_ = (params.get("range") or [env_str(APP_ENV, "MARKET_DATA_RANGE", "10y")])[0]
        equity = float((params.get("equity") or [str(env_float(APP_ENV, "BACKTEST_EQUITY", 100_000))])[0])
        daily_ema = float((params.get("dailyEma") or [str(env_float(APP_ENV, "BACKTEST_DAILY_EMA", 1.0))])[0])
        max_positions = int((params.get("maxPositions") or [str(env_int(APP_ENV, "PORTFOLIO_MAX_POSITIONS", 20))])[0])
        timeout = float((params.get("timeout") or [str(env_float(APP_ENV, "MARKET_DATA_TIMEOUT", 20))])[0])

        try:
            provider_errors = ensure_market_data_for_symbols(symbols, data_dir, refresh, range_, timeout)
            report = portfolio_from_cache(
                symbols=symbols,
                data_dir=data_dir,
                equity=equity,
                daily_ema=daily_ema,
                max_positions=max_positions,
            )
            report["data"] = {
                "provider": "yahoo",
                "data_dir": data_dir,
                "range": range_,
                "refreshed": refresh,
                "max_symbols": max_symbols,
                "provider_errors": provider_errors,
            }
            self._send_json(report)
        except Exception as exc:
            self._send_json({"error": str(exc)}, status=500)

    def _handle_default_watchlist(self, query: str) -> None:
        params = parse_qs(query)
        limit = int((params.get("limit") or [str(env_int(APP_ENV, "WATCHLIST_LIMIT", 60))])[0])
        self._send_json({"symbols": default_sp500_symbols(limit=limit)})

    def _handle_live_positions(self, query: str) -> None:
        params = parse_qs(query)
        mode = (params.get("mode") or [env_str(APP_ENV, "IBKR_MODE", "paper")])[0]
        defaults = gateway_defaults(mode)
        host = (params.get("host") or [env_str(APP_ENV, "IBKR_HOST", defaults["host"])])[0]
        port = int((params.get("port") or [str(env_int(APP_ENV, "IBKR_PORT", defaults["port"]))])[0])
        client_id = int((params.get("clientId") or [str(env_int(APP_ENV, "IBKR_CLIENT_ID", defaults["client_id"]))])[0])
        timeout = float((params.get("timeout") or [str(env_float(APP_ENV, "IBKR_TIMEOUT", 10))])[0])

        try:
            snapshot = fetch_live_positions(
                host=host,
                port=port,
                client_id=client_id,
                timeout=timeout,
                readonly=True,
            )
            snapshot["mode"] = mode
            self._send_json(snapshot)
        except Exception as exc:
            message = str(exc) or exc.__class__.__name__
            self._send_json({"error": message, "mode": mode, "host": host, "port": port}, status=500)

    def _send_json(self, payload: Dict[str, Any], status: int = 200) -> None:
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main() -> None:
    args = parse_args()

    server = ThreadingHTTPServer((args.host, args.port), DashboardHandler)
    print("Dashboard: http://%s:%s" % (args.host, args.port), flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
