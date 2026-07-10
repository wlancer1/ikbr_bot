# Weekly MES Bot Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a runnable V1 Python package for the weekly MES trend-following strategy described in `need.md`.

**Architecture:** Implement the testable strategy core without broker dependencies first: indicators, risk sizing, weekly strategy decisions, SQLite state, and backtest simulation. Add IBKR and Backtrader-facing entry points as guarded adapters so the package imports and tests pass even when external services are unavailable.

**Tech Stack:** Python 3.12+, standard library, optional pandas/backtrader/ib_insync integration, unittest tests.

---

## Chunk 1: Core Strategy MVP

### Task 1: Project Skeleton

**Files:**
- Create: `pyproject.toml`
- Create: `ibkr_bot/__init__.py`
- Create: `ibkr_bot/config.py`
- Create: `tests/__init__.py`

- [ ] Create package metadata and default configuration.
- [ ] Verify imports with `python3 -m unittest discover`.

### Task 2: Indicators

**Files:**
- Create: `ibkr_bot/indicators/donchian.py`
- Create: `ibkr_bot/indicators/atr.py`
- Create: `ibkr_bot/indicators/ema.py`
- Test: `tests/test_indicators.py`

- [ ] Write failing indicator tests.
- [ ] Implement Donchian excluding current bar, ATR, and EMA.
- [ ] Run `python3 -m unittest tests.test_indicators -v`.

### Task 3: Risk Sizing

**Files:**
- Create: `ibkr_bot/risk/position_sizer.py`
- Test: `tests/test_risk.py`

- [ ] Write failing risk sizing tests.
- [ ] Implement initial stop, contract sizing, and max-contract caps.
- [ ] Run `python3 -m unittest tests.test_risk -v`.

### Task 4: Weekly Strategy

**Files:**
- Create: `ibkr_bot/models.py`
- Create: `ibkr_bot/strategy/weekly_turtle_strategy.py`
- Test: `tests/test_strategy.py`

- [ ] Write failing strategy tests for entry, exit, and trailing stop.
- [ ] Implement single-position long-only weekly strategy decisions.
- [ ] Run `python3 -m unittest tests.test_strategy -v`.

### Task 5: SQLite State

**Files:**
- Create: `ibkr_bot/state/sqlite_store.py`
- Test: `tests/test_state.py`

- [ ] Write failing SQLite state tests.
- [ ] Implement state snapshot and event log persistence.
- [ ] Run `python3 -m unittest tests.test_state -v`.

### Task 6: Backtest and Live Skeleton

**Files:**
- Create: `ibkr_bot/backtest/simple_backtest.py`
- Create: `ibkr_bot/broker/ib_gateway.py`
- Create: `ibkr_bot/execution/order_manager.py`
- Create: `ibkr_bot/live/run_live.py`
- Create: `ibkr_bot/data/contract_roll.py`
- Test: `tests/test_backtest.py`

- [ ] Write failing backtest smoke test.
- [ ] Implement dependency-light backtest runner and guarded IBKR adapters.
- [ ] Run `python3 -m unittest discover -v`.
