# 行情与交易解耦方案

## 目标

本项目不再依赖 IBKR 提供历史行情。

系统分工：

```text
免费行情 API -> 本地缓存 -> 策略信号
IBKR Gateway -> 账户 / 持仓 / 订单 / 成交
```

这样可以避免 IBKR `reqHistoricalData` 超时或行情权限问题影响策略研发。

---

## 当前实现

### 行情源

默认使用 Yahoo Finance chart endpoint。

可选保留 Stooq：

```text
Primary: Yahoo
Optional: Stooq
```

说明：

- Yahoo / Stooq 都是免费数据源，不适合高频交易。
- 本项目是周线级别中线策略，免费日线数据足够用于信号研究。
- 生产使用前要校验拆股、分红、缺失数据和异常价格。

### 本地缓存

下载后的数据保存到：

```text
data/market/
```

文件：

```text
data/market/AAPL_daily.csv
data/market/AAPL_weekly.csv
```

组合回测会读取同一目录下多个股票的周线缓存：

```text
data/market/MSFT_weekly.csv
data/market/NVDA_weekly.csv
...
```

### 交易执行

IBKR 只负责交易相关能力：

```text
账户净值
持仓
open orders
合约识别
下单
撤单
成交状态
```

IBKR 检查命令默认不需要拉历史行情。

---

## 常用命令

### 1. 下载免费行情

默认使用 Yahoo：

```bash
python3 -m ibkr_bot.data.fetch_prices --provider yahoo --symbol AAPL --data-dir data/market --range 10y --timeout 20
```

成功输出示例：

```text
symbol: AAPL
daily_bars: 2513
weekly_bars: 522
daily_path: data/market/AAPL_daily.csv
weekly_path: data/market/AAPL_weekly.csv
```

### 2. 用缓存周线跑回测

```bash
python3 -m ibkr_bot.backtest.run_backtest data/market/AAPL_weekly.csv --equity 100000 --daily-ema 1
```

### 3. 启动组合回测工作台

后端：

```bash
python3 -m ibkr_bot.web.server --host 127.0.0.1 --port 8000
```

前端：

```bash
cd frontend
npm run dev
```

组合回测 API：

```text
GET /api/portfolio?symbols=AAPL,MSFT,NVDA&refresh=0&equity=100000&maxSymbols=20&maxPositions=10
```

`refresh=1` 会逐只股票更新免费行情。完整标普 500 建议分批更新，缓存好以后再用 `refresh=0` 做组合回测。

### 4. 检查 IBKR 交易连接

只检查账户和 Gateway，不拉 IBKR 历史行情：

```bash
python3 -m ibkr_bot.live.check_connection --mode paper --client-id 11 --stock AAPL --skip-history
```

### 5. 不建议继续用 IBKR 拉历史行情

以下命令只是诊断用，不是主流程：

```bash
python3 -m ibkr_bot.live.check_connection --mode paper --client-id 12 --stock AAPL --duration "5 D" --market-data-type delayed --timeout 45
```

如果 `daily_bars_count: 0`，不影响新的行情解耦流程。

---

## 数据流

```text
fetch_prices
  -> provider yahoo/stooq
  -> daily bars
  -> aggregate weekly bars
  -> CsvBarStore
  -> strategy/backtest
```

交易流：

```text
strategy signal
  -> read IBKR account equity
  -> read IBKR positions
  -> calculate shares
  -> submit order through IBKR
  -> record state/events
```

---

## 风险与注意事项

1. **信号价和成交价不同**

```text
信号价：免费 API 的 daily/weekly close
成交价：IBKR 实际 fill price
```

实盘下单后，止损必须基于 IBKR 实际成交均价重新计算。

2. **免费 API 可能限流或变更**

Yahoo / Stooq 都不是交易所直连数据。需要缓存数据，并保留 fallback provider。

3. **复权问题**

美股存在拆股和分红。当前实现使用 Yahoo chart 的普通 OHLC，不等同于完整复权研究引擎。正式回测前需要加入 adjusted close / split 校验。

4. **IBKR 仍是交易真相**

下单前必须以 IBKR 当前状态为准：

```text
positions
open orders
account equity
buying power
```

本地状态不能覆盖 IBKR 真实账户状态。

---

## 后续建议

下一步建议实现：

```text
1. 数据完整性检查
2. adjusted close / split 处理
3. strategy signal CLI
4. paper trading dry-run
5. IBKR order reconciliation
6. 完整标普 500 成分股历史变更，避免 survivorship bias
```
