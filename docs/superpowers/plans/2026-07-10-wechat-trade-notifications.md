# WeChat Trade Notifications Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Send WeChat Work group robot notifications when live order operations are submitted or cancelled.

**Architecture:** Add a focused notification module that can be configured from `WECHAT_WEBHOOK_URL` and injected into `OrderManager`. `OrderManager` emits best-effort notifications after successful IBKR calls without making notification delivery part of the trading transaction.

**Tech Stack:** Python 3.9+, `unittest`, Python standard library `urllib.request`, existing `ib_insync` order classes.

---

## File Structure

- Create `ibkr_bot/notifications/__init__.py`: package exports.
- Create `ibkr_bot/notifications/wechat.py`: notification data model, no-op notifier, WeChat webhook notifier, env factory.
- Modify `ibkr_bot/execution/order_manager.py`: optional notifier injection and notification calls.
- Create `tests/test_wechat_notifications.py`: payload and env factory tests.
- Create `tests/test_order_manager_notifications.py`: order manager notification behavior.
- Modify `README.md`: document `WECHAT_WEBHOOK_URL`.

## Chunk 1: Notification Module

### Task 1: WeChat Payload and Env Factory

**Files:**
- Create: `ibkr_bot/notifications/__init__.py`
- Create: `ibkr_bot/notifications/wechat.py`
- Test: `tests/test_wechat_notifications.py`

- [ ] **Step 1: Write failing tests**

Test that a `WeChatWebhookNotifier` sends WeChat Work `msgtype=text` JSON using an injected sender, and that `build_notifier_from_env({})` returns `NullNotifier`.

- [ ] **Step 2: Verify tests fail**

Run: `python3 -m unittest tests.test_wechat_notifications -v`

Expected: FAIL because `ibkr_bot.notifications` does not exist.

- [ ] **Step 3: Implement minimal notification module**

Create `TradeNotification`, `NullNotifier`, `WeChatWebhookNotifier`, and `build_notifier_from_env`.

- [ ] **Step 4: Verify tests pass**

Run: `python3 -m unittest tests.test_wechat_notifications -v`

Expected: PASS.

## Chunk 2: OrderManager Integration

### Task 2: Notify After Successful Order Operations

**Files:**
- Modify: `ibkr_bot/execution/order_manager.py`
- Test: `tests/test_order_manager_notifications.py`

- [ ] **Step 1: Write failing tests**

Test that `submit_market_order`, `submit_stop_order`, and `cancel_order` notify after the IBKR gateway method returns.

- [ ] **Step 2: Verify tests fail**

Run: `python3 -m unittest tests.test_order_manager_notifications -v`

Expected: FAIL because `OrderManager` does not accept or call a notifier.

- [ ] **Step 3: Implement minimal integration**

Add an optional `notifier` field with `NullNotifier` default. Build `TradeNotification` objects after successful order calls and call `notify`.

- [ ] **Step 4: Verify tests pass**

Run: `python3 -m unittest tests.test_order_manager_notifications -v`

Expected: PASS.

## Chunk 3: Documentation and Regression

### Task 3: Document Configuration and Run Suite

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Document environment variable**

Add a short section showing `WECHAT_WEBHOOK_URL` usage without including any real webhook value.

- [ ] **Step 2: Run focused tests**

Run:

```bash
python3 -m unittest tests.test_wechat_notifications tests.test_order_manager_notifications -v
```

Expected: PASS.

- [ ] **Step 3: Run full test suite**

Run:

```bash
python3 -m unittest discover -v
```

Expected: PASS.
