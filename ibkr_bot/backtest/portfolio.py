from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union

from ibkr_bot.backtest.execution import commission_for, fill_price, long_stop_price, long_trade_pnl
from ibkr_bot.config import DEFAULT_CONFIG, StrategyConfig
from ibkr_bot.data.store import CsvBarStore
from ibkr_bot.indicators.atr import average_true_range
from ibkr_bot.indicators.donchian import donchian_bounds
from ibkr_bot.indicators.ema import ema
from ibkr_bot.models import Bar, PositionState
from ibkr_bot.risk.position_sizer import PositionSizer
from ibkr_bot.strategy.weekly_turtle_strategy import WeeklyTurtleStrategy


def symbol_config(symbol: str, base: StrategyConfig = DEFAULT_CONFIG) -> StrategyConfig:
    return replace(base, symbol=symbol.upper())


def load_cached_weekly_bars(symbols: List[str], data_dir: Union[str, Path]) -> Tuple[Dict[str, List[Bar]], List[str]]:
    store = CsvBarStore(Path(data_dir))
    bars_by_symbol: Dict[str, List[Bar]] = {}
    skipped: List[str] = []
    for symbol in symbols:
        path = store.weekly_path(symbol)
        if not path.exists():
            skipped.append(symbol)
            continue
        bars = store.load_weekly(symbol)
        if not bars:
            skipped.append(symbol)
            continue
        bars_by_symbol[symbol] = bars
    return bars_by_symbol, skipped


def load_cached_daily_bars(symbols: List[str], data_dir: Union[str, Path]) -> Dict[str, List[Bar]]:
    store = CsvBarStore(Path(data_dir))
    bars_by_symbol: Dict[str, List[Bar]] = {}
    for symbol in symbols:
        path = store.daily_path(symbol)
        if path.exists():
            bars_by_symbol[symbol] = store.load_daily(symbol)
    return bars_by_symbol


def build_portfolio_report(
    *,
    symbols: List[str],
    data_dir: Union[str, Path],
    account_equity: float,
    daily_ema: float,
    max_positions: int = 20,
    config: StrategyConfig = DEFAULT_CONFIG,
) -> Dict[str, Any]:
    bars_by_symbol, skipped_symbols = load_cached_weekly_bars(symbols, data_dir)
    daily_bars_by_symbol = load_cached_daily_bars(list(bars_by_symbol), data_dir)
    return build_portfolio_report_from_bars(
        bars_by_symbol=bars_by_symbol,
        daily_bars_by_symbol=daily_bars_by_symbol,
        requested_symbols=symbols,
        skipped_symbols=skipped_symbols,
        account_equity=account_equity,
        daily_ema=daily_ema,
        max_positions=max_positions,
        config=config,
    )


def build_portfolio_report_from_bars(
    *,
    bars_by_symbol: Dict[str, List[Bar]],
    daily_bars_by_symbol: Optional[Dict[str, List[Bar]]] = None,
    requested_symbols: List[str],
    skipped_symbols: Optional[List[str]] = None,
    account_equity: float,
    daily_ema: float,
    max_positions: int = 20,
    config: StrategyConfig = DEFAULT_CONFIG,
) -> Dict[str, Any]:
    daily_bars_by_symbol = daily_bars_by_symbol or {}
    cash = account_equity
    peak_equity = account_equity
    positions: Dict[str, PositionState] = {}
    open_trades: Dict[str, Dict[str, Any]] = {}
    pending_entries: Dict[str, Dict[str, Any]] = {}
    pending_exits: Set[str] = set()
    last_prices: Dict[str, float] = {}
    trades: List[Dict[str, Any]] = []
    equity_curve: List[Dict[str, Any]] = []
    drawdown_curve: List[Dict[str, Any]] = []
    signals: List[Dict[str, Any]] = []

    timestamps = sorted({bar.timestamp for bars in bars_by_symbol.values() for bar in bars})
    index_by_symbol = {
        symbol: {bar.timestamp: index for index, bar in enumerate(bars)}
        for symbol, bars in bars_by_symbol.items()
    }

    for timestamp in timestamps:
        current_symbols = [
            symbol for symbol, index_map in index_by_symbol.items() if timestamp in index_map
        ]
        for symbol in current_symbols:
            bar = bars_by_symbol[symbol][index_by_symbol[symbol][timestamp]]
            last_prices[symbol] = bar.close

        for symbol in list(pending_exits):
            if symbol not in current_symbols or symbol not in positions:
                continue
            position = positions[symbol]
            latest = bars_by_symbol[symbol][index_by_symbol[symbol][timestamp]]
            exit_price = fill_price(latest.open, "sell", config)
            exit_commission = commission_for(position.position_size, config)
            pnl = long_trade_pnl(
                entry_price=position.entry_price,
                exit_price=exit_price,
                shares=position.position_size,
                entry_commission=position.entry_commission,
                exit_commission=exit_commission,
            )
            cash += (exit_price * position.position_size) - exit_commission
            trade = dict(open_trades.get(symbol, {}))
            trade.update(
                {
                    "symbol": symbol,
                    "exit_time": latest.timestamp,
                    "exit_price": round(exit_price, 4),
                    "exit_reason": "weekly_exit_break",
                    "pnl": round(pnl, 2),
                    "return_percent": round((exit_price / position.entry_price - 1) * 100, 2),
                }
            )
            trades.append(trade)
            del positions[symbol]
            open_trades.pop(symbol, None)
            pending_exits.discard(symbol)
            signals.append({"timestamp": timestamp, "symbol": symbol, "side": "sell", "reason": "weekly_exit_break"})

        for symbol in list(pending_entries):
            if symbol not in current_symbols or symbol in positions:
                continue
            if len(positions) >= max_positions:
                break
            pending = pending_entries.pop(symbol)
            latest = bars_by_symbol[symbol][index_by_symbol[symbol][timestamp]]
            entry_price = fill_price(latest.open, "buy", config)
            mark_to_market_equity = _mark_to_market(cash, positions, last_prices)
            gross_exposure = _gross_exposure(positions, last_prices)
            sizer = PositionSizer(
                account_equity=mark_to_market_equity,
                risk_percent=config.risk_percent,
                max_shares=config.max_shares,
                min_stop_points=config.min_stop_points,
            )
            stop = sizer.initial_stop(entry_price, pending["atr"], config.initial_stop_atr)
            shares = sizer.shares_for(entry_price, stop)
            shares = _cap_shares_for_cash_and_exposure(
                shares=shares,
                entry_price=entry_price,
                cash=cash,
                equity=mark_to_market_equity,
                gross_exposure=gross_exposure,
                config=config,
            )
            if shares <= 0:
                continue
            entry_commission = commission_for(shares, config)
            cash -= (entry_price * shares) + entry_commission
            positions[symbol] = PositionState(
                active_contract=symbol,
                position_side="long",
                position_size=shares,
                entry_price=entry_price,
                current_stop=stop,
                highest_weekly_close_since_entry=entry_price,
                atr_at_entry=pending["atr"],
                entry_commission=entry_commission,
                entry_time=str(latest.timestamp),
                strategy_mode="backtest",
            )
            open_trades[symbol] = {
                "symbol": symbol,
                "entry_time": latest.timestamp,
                "entry_price": round(entry_price, 4),
                "shares": shares,
                "initial_stop": round(stop, 4),
                "entry_reason": pending["reason"],
                "breakout_strength": round(pending["breakout_strength"] * 100, 2),
            }
            signals.append({"timestamp": timestamp, "symbol": symbol, "side": "buy", "reason": pending["reason"]})

        for symbol in list(positions):
            if symbol not in current_symbols:
                continue
            position = positions[symbol]
            bars = bars_by_symbol[symbol]
            index = index_by_symbol[symbol][timestamp]
            history = bars[: index + 1]
            latest = history[-1]
            strategy = WeeklyTurtleStrategy(symbol_config(symbol, config))

            exit_price = None
            exit_reason = None
            if latest.low <= position.current_stop:
                exit_price = fill_price(long_stop_price(latest.open, position.current_stop), "sell", config)
                exit_reason = "stop"

            if exit_price is not None:
                exit_commission = commission_for(position.position_size, config)
                pnl = long_trade_pnl(
                    entry_price=position.entry_price,
                    exit_price=exit_price,
                    shares=position.position_size,
                    entry_commission=position.entry_commission,
                exit_commission=exit_commission,
            )
                cash += (exit_price * position.position_size) - exit_commission
                trade = dict(open_trades.get(symbol, {}))
                trade.update(
                    {
                        "symbol": symbol,
                        "exit_time": latest.timestamp,
                        "exit_price": round(exit_price, 4),
                        "exit_reason": exit_reason,
                        "pnl": round(pnl, 2),
                        "return_percent": round((exit_price / position.entry_price - 1) * 100, 2),
                    }
                )
                trades.append(trade)
                del positions[symbol]
                open_trades.pop(symbol, None)
                pending_exits.discard(symbol)
                signals.append({"timestamp": timestamp, "symbol": symbol, "side": "sell", "reason": exit_reason})
            else:
                atr = average_true_range(history, min(config.atr_period_weeks, len(history)))
                positions[symbol] = strategy.update_trailing_stop(
                    position,
                    latest_weekly_close=latest.close,
                    atr=atr,
                )
                exit_decision = strategy.evaluate_exit(weekly_bars=history, has_position=True)
                if exit_decision.should_exit:
                    pending_exits.add(symbol)

        available_slots = max(0, max_positions - len(positions) - len(pending_entries))
        if available_slots:
            candidates = _entry_candidates(
                current_symbols=current_symbols,
                positions=positions,
                bars_by_symbol=bars_by_symbol,
                index_by_symbol=index_by_symbol,
                timestamp=timestamp,
                account_equity=_mark_to_market(cash, positions, last_prices),
                daily_ema=daily_ema,
                daily_bars=daily_bars_by_symbol,
                config=config,
            )
            for candidate in candidates[:available_slots]:
                symbol = candidate["symbol"]
                pending_entries[symbol] = candidate

        mark_to_market_equity = _mark_to_market(cash, positions, last_prices)
        peak_equity = max(peak_equity, mark_to_market_equity)
        drawdown = mark_to_market_equity - peak_equity
        equity_curve.append({"timestamp": timestamp, "equity": round(mark_to_market_equity, 2)})
        drawdown_curve.append({"timestamp": timestamp, "drawdown": round(drawdown, 2)})

    ending_equity = equity_curve[-1]["equity"] if equity_curve else account_equity
    wins = [trade for trade in trades if trade["pnl"] > 0]
    losses = [trade for trade in trades if trade["pnl"] <= 0]
    gross_win = sum(trade["pnl"] for trade in wins)
    gross_loss = abs(sum(trade["pnl"] for trade in losses))
    max_drawdown = min((point["drawdown"] for point in drawdown_curve), default=0)
    ending_gross_exposure = _gross_exposure(positions, last_prices)

    return {
        "scope": "portfolio",
        "symbols": list(bars_by_symbol.keys()),
        "requested_symbols": requested_symbols,
        "skipped_symbols": skipped_symbols or [],
        "metrics": {
            "starting_equity": round(account_equity, 2),
            "ending_equity": round(ending_equity, 2),
            "net_pnl": round(ending_equity - account_equity, 2),
            "net_return_percent": round((ending_equity / account_equity - 1) * 100, 2),
            "trades": len(trades),
            "win_rate": round((len(wins) / len(trades) * 100) if trades else 0, 2),
            "profit_factor": round((gross_win / gross_loss) if gross_loss else 0, 2),
            "max_drawdown": round(max_drawdown, 2),
            "cash": round(cash, 2),
            "gross_exposure": round(ending_gross_exposure, 2),
            "gross_exposure_percent": round(
                (ending_gross_exposure / ending_equity * 100) if ending_equity else 0,
                2,
            ),
            "scanned_symbols": len(bars_by_symbol),
            "open_positions": len(positions),
            "traded_symbols": len({trade["symbol"] for trade in trades}),
        },
        "equity_curve": equity_curve,
        "drawdown_curve": drawdown_curve,
        "trades": trades,
        "open_positions": _serialize_positions(positions, last_prices),
        "signals": signals,
    }


def _entry_candidates(
    *,
    current_symbols: List[str],
    positions: Dict[str, PositionState],
    bars_by_symbol: Dict[str, List[Bar]],
    index_by_symbol: Dict[str, Dict[Any, int]],
    timestamp: Any,
    account_equity: float,
    daily_ema: float,
    daily_bars: Dict[str, List[Bar]],
    config: StrategyConfig,
) -> List[Dict[str, Any]]:
    candidates: List[Dict[str, Any]] = []
    for symbol in current_symbols:
        if symbol in positions:
            continue
        bars = bars_by_symbol[symbol]
        index = index_by_symbol[symbol][timestamp]
        history = bars[: index + 1]
        latest = history[-1]
        strategy = WeeklyTurtleStrategy(symbol_config(symbol, config))
        daily_close, trend_ema = _trend_filter_values(
            symbol=symbol,
            weekly_timestamp=latest.timestamp,
            weekly_close=latest.close,
            fallback_daily_ema=daily_ema,
            daily_bars=daily_bars,
            config=config,
        )
        entry = strategy.evaluate_entry(weekly_bars=history, daily_close=daily_close, daily_ema=trend_ema)
        if not entry.should_enter:
            continue
        try:
            upper, _ = donchian_bounds(history, config.donchian_entry_weeks)
            atr = average_true_range(history, config.atr_period_weeks)
        except ValueError:
            continue
        sizer = PositionSizer(
            account_equity=account_equity,
            risk_percent=config.risk_percent,
            max_shares=config.max_shares,
            min_stop_points=config.min_stop_points,
        )
        stop = sizer.initial_stop(latest.close, atr, config.initial_stop_atr)
        shares = sizer.shares_for(latest.close, stop)
        if shares <= 0:
            continue
        candidates.append(
            {
                "symbol": symbol,
                "latest": latest,
                "atr": atr,
                "stop": stop,
                "shares": shares,
                "reason": entry.reason,
                "breakout_strength": (latest.close / upper - 1) if upper else 0,
            }
        )
    return sorted(candidates, key=lambda candidate: candidate["breakout_strength"], reverse=True)


def _cap_shares_for_cash_and_exposure(
    *,
    shares: int,
    entry_price: float,
    cash: float,
    equity: float,
    gross_exposure: float,
    config: StrategyConfig,
) -> int:
    if shares <= 0 or entry_price <= 0:
        return 0
    commission_per_share = config.commission_per_share
    affordable = int(cash // (entry_price + commission_per_share))
    remaining_exposure = max(0.0, (equity * config.max_gross_exposure) - gross_exposure)
    exposure_limited = int(remaining_exposure // entry_price)
    return max(0, min(shares, affordable, exposure_limited))


def _trend_filter_values(
    *,
    symbol: str,
    weekly_timestamp: Any,
    weekly_close: float,
    fallback_daily_ema: float,
    daily_bars: Dict[str, List[Bar]],
    config: StrategyConfig,
) -> Tuple[float, float]:
    bars = daily_bars.get(symbol)
    if not bars:
        return weekly_close, fallback_daily_ema

    closes = [bar.close for bar in bars if _daily_bar_is_not_after_week(bar, weekly_timestamp)]
    if len(closes) < config.ema_period:
        return weekly_close, float("inf")
    return closes[-1], ema(closes, config.ema_period)


def _daily_bar_is_not_after_week(bar: Bar, weekly_timestamp: Any) -> bool:
    week_key = _weekly_key(weekly_timestamp)
    if week_key is None:
        return True
    daily_key = _weekly_key_from_daily_timestamp(bar.timestamp)
    return daily_key is not None and daily_key <= week_key


def _weekly_key(timestamp: Any) -> Optional[str]:
    value = str(timestamp)
    if len(value) == 8 and value[4:6] == "-W":
        return value
    return _weekly_key_from_daily_timestamp(value)


def _weekly_key_from_daily_timestamp(timestamp: Any) -> Optional[str]:
    from datetime import datetime

    try:
        date = datetime.strptime(str(timestamp), "%Y-%m-%d").date()
    except ValueError:
        return None
    iso_year, iso_week, _ = date.isocalendar()
    return "%04d-W%02d" % (iso_year, iso_week)


def _mark_to_market(
    cash: float,
    positions: Dict[str, PositionState],
    last_prices: Dict[str, float],
) -> float:
    equity = cash
    for symbol, position in positions.items():
        last_price = last_prices.get(symbol, position.entry_price)
        equity += last_price * position.position_size
    return equity


def _gross_exposure(
    positions: Dict[str, PositionState],
    last_prices: Dict[str, float],
) -> float:
    exposure = 0.0
    for symbol, position in positions.items():
        last_price = last_prices.get(symbol, position.entry_price)
        exposure += last_price * position.position_size
    return exposure


def _serialize_positions(
    positions: Dict[str, PositionState],
    last_prices: Dict[str, float],
) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for symbol, position in sorted(positions.items()):
        last_price = last_prices.get(symbol, position.entry_price)
        pnl = (last_price - position.entry_price) * position.position_size
        market_value = last_price * position.position_size
        rows.append(
            {
                "symbol": symbol,
                "entry_time": position.entry_time,
                "shares": position.position_size,
                "entry_price": round(position.entry_price, 4),
                "last_price": round(last_price, 4),
                "market_value": round(market_value, 2),
                "current_stop": round(position.current_stop, 4),
                "unrealized_pnl": round(pnl, 2),
                "return_percent": round((last_price / position.entry_price - 1) * 100, 2),
            }
        )
    return rows
