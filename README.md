# IBKR 美股周线趋势交易机器人

本项目是一个基于 `need.md` 设计的 V1 版本中期美股趋势跟踪机器人。当前重点是研究、回测、组合分析和 IBKR 纸盘联通验证；实盘交易路径只保留了受保护的适配骨架。

## 当前功能

- 周线 Donchian 突破策略，只做多。
- 日线 EMA 趋势过滤。
- 周线 ATR 仓位 sizing 和移动止损。
- 单标的回测 API。
- 类 S&P 股票池组合回测 API。
- 组合回测支持多个多头持仓，并可限制最大同时持仓数量。
- SQLite 状态和事件持久化。
- 轻量级回测运行器。
- IBKR 适配器骨架，用于后续实盘接入。

## 环境要求

- Python 3.9+
- Node.js 和 npm，用于启动前端 dashboard
- 如需连接 IBKR：IB Gateway 或 TWS，建议先使用纸盘账户

## 首次安装

在项目根目录安装 Python 依赖：

```bash
python3 -m pip install -e .
```

安装前端依赖：

```bash
cd frontend
npm install
```

如果只想运行 IB Gateway 连接检查，也可以只安装 `ib_insync`：

```bash
python3 -m pip install --user ib_insync
```

## 配置 `.env`

项目会自动读取根目录 `.env`。常用参数已经放在 `.env` 中，日常启动时不需要在命令后面写一长串参数。

常用配置项：

```env
IBKR_BOT_HOST=127.0.0.1
IBKR_BOT_PORT=8000

BACKTEST_SYMBOL=AAPL
BACKTEST_EQUITY=100000
BACKTEST_DAILY_EMA=1
PORTFOLIO_MAX_SYMBOLS=20
PORTFOLIO_MAX_POSITIONS=20
REPORT_OUTPUT_DIR=reports

MARKET_DATA_PROVIDER=yahoo
MARKET_DATA_SYMBOL=AAPL
MARKET_DATA_DIR=data/market
MARKET_DATA_RANGE=10y
MARKET_DATA_TIMEOUT=20

IBKR_MODE=paper
IBKR_HOST=127.0.0.1
IBKR_PORT=4002
IBKR_CLIENT_ID=1
IBKR_STOCK=AAPL
IBKR_SKIP_HISTORY=false
IBKR_MARKET_DATA_TYPE=delayed
```

命令行参数仍然可以临时覆盖 `.env`。例如：

```bash
python3 -m ibkr_bot.web.server --port 9000
```

## 启动项目

### 1. 启动后端 API

在项目根目录运行：

```bash
python3 -m ibkr_bot.web.server
```

后端默认提供这些接口：

```text
GET /api/portfolio
GET /api/portfolio?symbols=AAPL,MSFT,NVDA&refresh=1
GET /api/watchlist/default?limit=60
GET /api/report
GET /api/report?symbol=AAPL&refresh=1
GET /api/health
```

如果接口没有传 `equity`、`range`、`maxSymbols`、`maxPositions`、`dataDir` 等参数，会使用 `.env` 中的默认值。

### 2. 启动前端 Dashboard

另开一个终端：

```bash
cd frontend
npm run dev
```

浏览器打开命令输出的 Vite 地址，默认通常是：

```text
http://127.0.0.1:8801
```

前端是一个中文组合研究工作台，可以编辑股票池、刷新 Yahoo 免费行情、运行组合回测、限制扫描标的数量和最大同时持仓数量，并查看权益曲线、回撤曲线、已平仓交易、当前持仓、信号、缺失标的和数据源错误。

## 运行测试

在项目根目录运行：

```bash
python3 -m unittest discover -v
```

## 运行示例回测

使用示例周线数据运行单标的回测：

```bash
python3 -m ibkr_bot.backtest.run_backtest examples/weekly_stock_sample.csv
```

## 拉取免费行情数据

市场数据和 IBKR 交易执行是解耦的：免费数据源用于生成日线和周线 bar，IBKR 只用于交易连接和执行路径。

拉取 AAPL 日线数据，并聚合为周线数据：

```bash
python3 -m ibkr_bot.data.fetch_prices
```

使用缓存的周线数据运行回测：

```bash
python3 -m ibkr_bot.backtest.run_backtest data/market/AAPL_weekly.csv
```

生成可视化 HTML 回测报告：

```bash
python3 -m ibkr_bot.backtest.run_report data/market/AAPL_weekly.csv
```

报告文件会生成在：

```text
reports/AAPL_backtest_report.html
```

免费行情源可能限流，也可能缺少部分标的数据。完整扫描 S&P 500 股票池时，建议先分批刷新行情缓存，再用缓存数据运行组合回测。缺失缓存或刷新失败的标的会显示在 UI 中，不会中断整次组合回测。

更多架构说明见 [docs/market-data-execution-split.md](docs/market-data-execution-split.md)。

## IB Gateway 纸盘连接检查

IB Gateway 默认端口：

```text
纸盘: 4002
实盘: 4001
```

首次检查建议只使用纸盘账户：

```bash
python3 -m ibkr_bot.live.check_connection
```

该命令以只读方式连接，不会下单。输出内容包括：

- 连接状态
- 管理账户
- 净清算价值
- 持仓数量
- 未完成订单数量

如果只想验证美股合约，不请求 IBKR 历史数据：

```bash
python3 -m ibkr_bot.live.check_connection --skip-history
```

运行检查前，请在 IB Gateway 中确认：

```text
API -> Settings
Enable ActiveX and Socket Clients: enabled
Read-Only API: enabled for first checks
Trusted IPs: localhost / 127.0.0.1
```

不要直接使用实盘模式。必须先确认纸盘连接、合约识别、市场数据、持仓、未完成订单和历史数据检查全部通过。

### 历史数据排查

如果美股合约识别成功，但历史数据请求超时，可以尝试：

```bash
python3 -m ibkr_bot.live.check_connection --skip-history
python3 -m ibkr_bot.live.check_connection --client-id 12 --duration "5 D" --timeout 45
```

同时运行多个检查时，请使用不同的 `--client-id`。IBKR 会用错误码 `326` 拒绝重复 client id。

历史数据超时的常见原因：

- IB Gateway 历史数据 farm 还没有准备好。
- 纸盘账户没有可用的美股市场数据权限。
- 修改市场数据权限后，IB Gateway 需要重启。
- 其他 API 客户端正在使用相同 client id。
- IBKR 当前 session 只返回延迟行情，但没有返回历史 bar。

遇到这种情况时，先用同一个纸盘账户在 TWS 或 IB Gateway 图表中查看 AAPL 日线 K 线是否可见。如果手动图表也没有数据，API 通常也无法获取。

## 微信交易通知

运行实盘相关代码前，可以配置企业微信群机器人 webhook，用于接收下单和撤单通知：

```bash
export WECHAT_WEBHOOK_URL="https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=..."
```

Webhook URL 是敏感信息，不要提交到源码仓库。未设置该环境变量时，交易代码会正常运行，但不会发送微信通知。

## 重要说明

当前组合回测仍是研究型 MVP，尚未完整建模佣金、滑点、现金占用、公司行为、无幸存者偏差的 S&P 成分股历史变化，也没有模拟精确 IBKR 成交。实盘使用前，必须先与 IBKR 纸盘交易核对信号，并补充生产级风控。
