from __future__ import annotations

from ibkr_bot.config import StrategyConfig
from ibkr_bot.indicators.donchian import donchian_bounds
from ibkr_bot.models import EntryDecision, ExitDecision, PositionState


class WeeklyTurtleStrategy:
    def __init__(self, config: StrategyConfig):
        self.config = config

    def evaluate_entry(self, *, weekly_bars, daily_close: float, daily_ema: float) -> EntryDecision:
        if daily_close <= daily_ema:
            return EntryDecision(False, "trend_filter_failed")

        try:
            upper, _ = donchian_bounds(weekly_bars, self.config.donchian_entry_weeks)
        except ValueError:
            return EntryDecision(False, "insufficient_data")

        if weekly_bars[-1].close > upper:
            return EntryDecision(True, "weekly_breakout")
        return EntryDecision(False, "no_breakout")

    def evaluate_exit(self, *, weekly_bars, has_position: bool) -> ExitDecision:
        if not has_position:
            return ExitDecision(False, "no_position")

        try:
            _, lower = donchian_bounds(weekly_bars, self.config.donchian_exit_weeks)
        except ValueError:
            return ExitDecision(False, "insufficient_data")

        if weekly_bars[-1].close < lower:
            return ExitDecision(True, "weekly_exit_break")
        return ExitDecision(False, "hold")

    def update_trailing_stop(
        self,
        position: PositionState,
        *,
        latest_weekly_close: float,
        atr: float,
    ) -> PositionState:
        highest_close = max(position.highest_weekly_close_since_entry, latest_weekly_close)
        trailing_stop = highest_close - (self.config.trailing_stop_atr * atr)
        current_stop = max(position.current_stop, trailing_stop)
        return position.with_updates(
            current_stop=current_stop,
            highest_weekly_close_since_entry=highest_close,
        )
