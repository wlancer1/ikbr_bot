from __future__ import annotations

from ibkr_bot.backtest.execution import commission_for, fill_price, long_stop_price, long_trade_pnl
from ibkr_bot.config import StrategyConfig
from ibkr_bot.indicators.atr import average_true_range
from ibkr_bot.models import BacktestResult, PositionState
from ibkr_bot.risk.position_sizer import PositionSizer
from ibkr_bot.strategy.weekly_turtle_strategy import WeeklyTurtleStrategy


def run_simple_backtest(
    weekly_bars,
    *,
    config: StrategyConfig,
    account_equity: float,
    daily_ema: float,
) -> BacktestResult:
    strategy = WeeklyTurtleStrategy(config)
    equity = account_equity
    position = None
    pending_entry = None
    pending_exit = False
    trades = 0

    for index in range(1, len(weekly_bars)):
        history = weekly_bars[: index + 1]
        latest = history[-1]

        if position is not None and pending_exit:
            exit_price = fill_price(latest.open, "sell", config)
            exit_commission = commission_for(position.position_size, config)
            equity += long_trade_pnl(
                entry_price=position.entry_price,
                exit_price=exit_price,
                shares=position.position_size,
                entry_commission=position.entry_commission,
                exit_commission=exit_commission,
            )
            position = None
            pending_exit = False

        if position is None and pending_entry is not None:
            entry_price = fill_price(latest.open, "buy", config)
            sizer = PositionSizer(
                account_equity=equity,
                risk_percent=config.risk_percent,
                max_shares=config.max_shares,
                min_stop_points=config.min_stop_points,
            )
            stop = sizer.initial_stop(entry_price, pending_entry["atr"], config.initial_stop_atr)
            shares = sizer.shares_for(entry_price, stop)
            if shares > 0:
                position = PositionState(
                    active_contract=config.symbol,
                    position_side="long",
                    position_size=shares,
                    entry_price=entry_price,
                    current_stop=stop,
                    highest_weekly_close_since_entry=entry_price,
                    atr_at_entry=pending_entry["atr"],
                    entry_commission=commission_for(shares, config),
                )
                trades += 1
            pending_entry = None

        if position is not None:
            if latest.low <= position.current_stop:
                exit_price = fill_price(long_stop_price(latest.open, position.current_stop), "sell", config)
                exit_commission = commission_for(position.position_size, config)
                equity += long_trade_pnl(
                    entry_price=position.entry_price,
                    exit_price=exit_price,
                    shares=position.position_size,
                    entry_commission=position.entry_commission,
                    exit_commission=exit_commission,
                )
                position = None
            else:
                atr = average_true_range(history, min(config.atr_period_weeks, len(history)))
                position = strategy.update_trailing_stop(position, latest_weekly_close=latest.close, atr=atr)
                exit_decision = strategy.evaluate_exit(weekly_bars=history, has_position=True)
                pending_exit = exit_decision.should_exit

        if position is None and pending_entry is None:
            entry_decision = strategy.evaluate_entry(
                weekly_bars=history,
                daily_close=latest.close,
                daily_ema=daily_ema,
            )
            if entry_decision.should_enter:
                atr = average_true_range(history, config.atr_period_weeks)
                pending_entry = {"atr": atr}

    return BacktestResult(
        trades=trades,
        metrics={
            "starting_equity": account_equity,
            "ending_equity": equity,
            "net_pnl": equity - account_equity,
        },
    )
