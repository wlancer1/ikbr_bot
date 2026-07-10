from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StrategyConfig:
    symbol: str = "AAPL"
    risk_percent: float = 0.01
    max_shares: int = 10_000
    min_stop_points: float = 5.0
    ema_period: int = 200
    donchian_entry_weeks: int = 20
    donchian_exit_weeks: int = 10
    atr_period_weeks: int = 20
    initial_stop_atr: float = 2.0
    trailing_stop_atr: float = 3.0
    slippage_bps: float = 0.0
    commission_per_share: float = 0.0
    max_gross_exposure: float = 1.0


DEFAULT_CONFIG = StrategyConfig()
