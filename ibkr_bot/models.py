from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Dict, Optional


@dataclass(frozen=True)
class Bar:
    timestamp: Any
    open: float
    high: float
    low: float
    close: float


@dataclass(frozen=True)
class PositionState:
    active_contract: str
    position_side: str
    position_size: int
    entry_price: float
    current_stop: float
    highest_weekly_close_since_entry: float
    atr_at_entry: float
    entry_commission: float = 0.0
    entry_time: Optional[str] = None
    last_signal_time: Optional[str] = None
    strategy_mode: str = "live"

    def with_updates(self, **updates: Any) -> "PositionState":
        return replace(self, **updates)


@dataclass(frozen=True)
class EntryDecision:
    should_enter: bool
    reason: str


@dataclass(frozen=True)
class ExitDecision:
    should_exit: bool
    reason: str


@dataclass(frozen=True)
class BacktestResult:
    trades: int
    metrics: Dict[str, float]
