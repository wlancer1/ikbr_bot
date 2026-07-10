from __future__ import annotations

from dataclasses import dataclass
from math import floor


@dataclass(frozen=True)
class PositionSizer:
    account_equity: float
    risk_percent: float
    max_shares: int
    min_stop_points: float = 0.0

    def initial_stop(self, entry_price: float, atr: float, atr_multiple: float) -> float:
        if atr <= 0:
            raise ValueError("atr must be positive")
        return entry_price - (atr * atr_multiple)

    def shares_for(self, entry_price: float, stop_price: float) -> int:
        stop_distance = entry_price - stop_price
        if stop_distance < self.min_stop_points or stop_distance <= 0:
            return 0

        risk_budget = self.account_equity * self.risk_percent
        risk_per_share = stop_distance
        if risk_per_share <= 0:
            return 0

        return min(floor(risk_budget / risk_per_share), self.max_shares)

    def validate_trade_risk(self, shares: int, entry_price: float, stop_price: float) -> bool:
        if shares <= 0:
            return False
        total_risk = (entry_price - stop_price) * shares
        return 0 < total_risk <= self.account_equity * self.risk_percent
