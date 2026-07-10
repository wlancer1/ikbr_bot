from __future__ import annotations

from ibkr_bot.config import StrategyConfig


def commission_for(shares: int, config: StrategyConfig) -> float:
    return shares * config.commission_per_share


def fill_price(price: float, side: str, config: StrategyConfig) -> float:
    slippage = config.slippage_bps / 10_000
    if side.lower() == "buy":
        return price * (1 + slippage)
    if side.lower() == "sell":
        return price * (1 - slippage)
    raise ValueError("side must be buy or sell")


def long_stop_price(bar_open: float, stop_price: float) -> float:
    return min(bar_open, stop_price)


def long_trade_pnl(
    *,
    entry_price: float,
    exit_price: float,
    shares: int,
    entry_commission: float,
    exit_commission: float,
) -> float:
    return ((exit_price - entry_price) * shares) - entry_commission - exit_commission
