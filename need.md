# PRD：美股现货周线级别中线自动交易系统（Codex 开发规格）

## 目标

建立一套可部署于 Interactive Brokers (IBKR) 的美股现货中线自动交易系统。

系统定位：

- 周线级别做交易决策
- 日线级别做执行与风控检查
- 第一版只做多，不做空
- 第一版不加码，先保证单仓位策略稳定
- 完全量化，无主观判断
- 可回测
- 可实盘连接 IB Gateway / Paper Trading
- 模块化设计，方便后续加入 AI 或其他策略

核心思想：

> 只追踪已经形成的趋势，不预测市场方向。

---

## 技术栈

- Python 3.9+
- ib_insync
- pandas
- numpy
- loguru
- pydantic
- SQLite

---

## 交易品种

美股现货和 ETF。

默认股票池：

```text
AAPL
MSFT
NVDA
AMZN
GOOGL
META
TSLA
SPY
QQQ
```

IBKR 合约类型：

```text
secType = STK
exchange = SMART
currency = USD
```

示例：

```python
Stock("AAPL", "SMART", "USD")
```

交易方向：

```text
V1：Long only
```

---

## 时间周期

本系统是周线级别中线策略。

```text
主信号周期：Weekly
执行周期：Daily / next session open
趋势过滤周期：Daily
```

默认配置：

```text
Entry Signal：Weekly bar close
Exit Signal：Weekly bar close
Risk Update：Daily close
Order Execution：next session open
```

说明：

- 周线负责判断是否出现中线趋势突破。
- 日线负责执行、止损更新、订单状态检查和风险控制。
- 不做日内交易。

---

## 数据定义

必须统一以下定义：

```text
Timezone：America/New_York
Daily close：IBKR 官方日线 close
Weekly bar：由 Daily bar 聚合，周五收盘后确认
```

周线 K 线规则：

```text
Weekly Open = 本周第一根 daily open
Weekly High = 本周 daily high 最大值
Weekly Low = 本周 daily low 最小值
Weekly Close = 本周最后一根 daily close
```

所有信号只能使用已经完成的 K 线，禁止使用未完成 bar。

---

## 策略概述

策略类型：

```text
Trend Following
Donchian Breakout
ATR Risk Sizing
```

第一版策略特征：

```text
US stocks only
Long only
Single position per symbol
No pyramiding in V1
No discretionary override
```

---

## 指标

### 1. 趋势过滤：EMA

默认使用：

```text
Daily EMA200
```

允许做多条件：

```text
Daily Close > Daily EMA200
```

禁止开多条件：

```text
Daily Close <= Daily EMA200
```

### 2. Donchian Channel

入场通道：

```text
Donchian Entry Period = 20 weeks
Entry Upper = Highest High of previous 20 completed weekly bars
```

出场通道：

```text
Donchian Exit Period = 10 weeks
Exit Lower = Lowest Low of previous 10 completed weekly bars
```

关键要求：

```text
Donchian channel must exclude current bar.
```

也就是说，当前周线收盘价只能和“此前 N 根完整周线”的通道比较，避免 look-ahead bias。

### 3. ATR

默认使用：

```text
ATR Period = 20 weeks
ATR Source = Weekly bars
```

用途：

- 初始止损
- 仓位大小
- 移动止损
- 最小波动过滤

---

## 入场规则

只有同时满足以下条件，才允许开多：

```text
1. 当前 symbol 无持仓
2. Daily Close > Daily EMA200
3. Weekly Close > previous 20-week Donchian Upper
4. 系统未触发风控暂停
5. ATR 有效且不低于最小阈值
6. 股票不在禁止交易清单中
```

执行规则：

```text
Signal confirmed：weekly bar close
Order submitted：next session open
Order type：market order 或 limit-with-protection，配置决定
```

---

## 出场规则

出场分为策略出场和保护性止损。

### 1. 策略出场

当满足：

```text
Weekly Close < previous 10-week Donchian Lower
```

执行：

```text
next session open 全部平仓
```

### 2. 保护性止损

实盘持仓后，必须始终存在 IBKR stop order。

保护性止损优先级高于策略出场：

```text
如果 stop order 先触发，以 stop 成交为准
如果 weekly exit 先确认，下一个交易时段主动平仓，并取消原 stop order
```

---

## 止损规则

### 初始止损

```text
Initial Stop = Entry Price - 2 × Weekly ATR(20)
```

### 移动止损

V1 使用简单、可回测、可实盘一致的 ATR trailing stop：

```text
Trailing Stop = Highest Weekly Close Since Entry - 3 × Weekly ATR(20)
Current Stop = max(Current Stop, Trailing Stop)
```

止损只能上移，不能下移。

---

## 仓位管理

风险预算：

```text
Total Trade Risk = Account Equity × risk_percent
Default risk_percent = 1%
```

美股现货按股数计算：

```text
Stop Distance = Entry Price - Initial Stop
Risk Per Share = Stop Distance
Shares = floor(Total Trade Risk / Risk Per Share)
```

示例：

```text
Account Equity = 100,000 USD
risk_percent = 1%
Risk Budget = 1,000 USD
Entry Price = 100 USD
Initial Stop = 90 USD
Risk Per Share = 10 USD
Shares = floor(1000 / 10) = 100
```

硬限制：

```text
Shares >= 1 才允许交易
Shares <= max_shares
Total initial risk <= Account Equity × risk_percent
```

如果计算结果为 0：

```text
不交易
```

---

## 加码规则

V1 不加码。

V2 可考虑加入：

```text
最多 2 Units
只有当前 stop 已经移动到 breakeven 或锁定盈利后才允许加码
整笔仓位总风险仍不得超过 Account Equity × 1%
```

---

## 不交易条件

以下任一条件满足时，禁止新开仓：

```text
Daily Close <= Daily EMA200
Weekly ATR(20) is None
Weekly ATR(20) <= 0
Stop Distance < min_stop_points
达到日亏损、周亏损、最大回撤或系统异常限制
缺少足够 weekly bars
缺少 EMA200 所需 daily bars
当前 bar 未完成
IBKR 数据返回异常
```

---

## 风控限制

必须支持以下配置：

```text
risk_percent = 0.01
max_shares
max_positions
max_position_value_percent
max_daily_loss
max_weekly_loss
max_account_drawdown
min_stop_points
emergency_flatten_enabled
```

建议默认：

```text
单笔总风险 <= 1% equity
同一 symbol 最多 1 个方向性持仓
触发 max_daily_loss 后，当天禁止新开仓
触发 max_weekly_loss 后，本周禁止新开仓
触发 max_account_drawdown 后，进入 safe mode
```

---

## 订单规则

OrderManager 负责：

- Market Order
- Limit-with-protection Order（可选）
- Stop Order
- Cancel Order
- Modify Order
- Order status reconciliation

全部通过：

```text
ib_insync.IB()
```

开仓：

```text
1. 构造 Stock(symbol, "SMART", "USD")
2. 计算 shares
3. 提交 entry order
4. 等待成交确认
5. 根据实际 average fill price 计算 initial stop
6. 提交保护性 stop order
7. 写入 SQLite event log
```

---

## 状态管理

使用 SQLite，不使用 JSON 作为主要状态存储。

但实盘中：

```text
IBKR current positions 和 open orders 是最终真相。
SQLite 是策略状态和事件记录。
```

Strategy 必须保存：

```text
symbol
position_side
position_size
entry_price
entry_time
current_stop
highest_weekly_close_since_entry
atr_at_entry
last_signal_time
strategy_mode
```

---

## 系统架构

```text
project/
├── config.py
├── strategy/
│   └── weekly_turtle_strategy.py
├── indicators/
│   ├── donchian.py
│   ├── atr.py
│   └── ema.py
├── broker/
│   └── ib_gateway.py
├── risk/
│   └── position_sizer.py
├── execution/
│   └── order_manager.py
├── data/
│   └── bar_aggregator.py
├── state/
│   └── sqlite_store.py
├── backtest/
│   └── run_backtest.py
├── live/
│   ├── check_connection.py
│   └── run_live.py
└── logs/
```

---

## V1 范围

V1 必须完成：

```text
1. Weekly Donchian breakout long-only stock strategy
2. Daily EMA200 trend filter
3. Weekly ATR share sizing
4. Initial stop + ATR trailing stop
5. Single position per symbol
6. IB Gateway paper connection check
7. Simple backtest runner
8. SQLite state and event log
```

V1 不做：

```text
Short selling
Pyramiding
Options
Futures
Margin leverage logic
Intraday trading
```
