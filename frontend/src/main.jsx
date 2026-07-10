import React, { useEffect, useMemo, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  Alert,
  App as AntApp,
  Badge,
  Button,
  Card,
  ConfigProvider,
  Empty as AntEmpty,
  Input,
  Select,
  Segmented,
  Space,
  Statistic,
  Switch,
  Table,
  Tabs,
  Tag,
  Typography,
  theme as antdTheme,
} from 'antd'
import 'antd/dist/reset.css'
import './styles.css'

const { Text, Title } = Typography

const DEFAULT_SYMBOLS = [
  'AAPL', 'MSFT', 'NVDA', 'AMZN', 'META', 'GOOGL', 'BRK.B', 'AVGO',
  'LLY', 'JPM', 'TSLA', 'V', 'UNH', 'XOM', 'MA', 'COST', 'WMT', 'PG',
  'HD', 'JNJ',
]

const PRESETS = [
  ['标普样例', DEFAULT_SYMBOLS],
  ['科技龙头', ['AAPL', 'MSFT', 'NVDA', 'AMZN', 'META', 'GOOGL', 'AVGO']],
  ['金融', ['JPM', 'BAC', 'WFC', 'GS', 'AXP', 'MS']],
  ['防御', ['PG', 'KO', 'WMT', 'COST', 'JNJ', 'MRK']],
]

const RANGE_OPTIONS = ['1y', '5y', '10y', 'max'].map((value) => ({ value, label: value }))

const MODULES = [
  { key: 'research', path: '/research', label: '策略研究', description: '股票池回测与信号分析' },
  { key: 'live', path: '/live-positions', label: '实时持仓', description: 'IBKR 账户与持仓快照' },
]

function moduleFromPath(pathname) {
  if (pathname.startsWith('/live-positions')) return 'live'
  return 'research'
}

function pathForModule(moduleKey) {
  return MODULES.find((item) => item.key === moduleKey)?.path || '/research'
}

function formatMoney(value) {
  return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(value || 0)
}

function formatPercent(value) {
  return `${Number(value || 0).toFixed(2)}%`
}

function formatNumber(value) {
  return new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 }).format(value || 0)
}

function formatBacktestTime(value) {
  const text = String(value || '')
  const weekMatch = text.match(/^(\d{4})-W(\d{2})$/)
  if (!weekMatch) return text || '-'

  const year = Number(weekMatch[1])
  const week = Number(weekMatch[2])
  const weekStart = isoWeekStart(year, week)
  const weekEnd = new Date(weekStart)
  weekEnd.setDate(weekStart.getDate() + 6)
  return `${formatDate(weekStart)} 至 ${formatDate(weekEnd)}`
}

function isoWeekStart(year, week) {
  const jan4 = new Date(Date.UTC(year, 0, 4))
  const jan4Day = jan4.getUTCDay() || 7
  const weekOneMonday = new Date(jan4)
  weekOneMonday.setUTCDate(jan4.getUTCDate() - jan4Day + 1)
  const target = new Date(weekOneMonday)
  target.setUTCDate(weekOneMonday.getUTCDate() + ((week - 1) * 7))
  return target
}

function formatDate(date) {
  return date.toISOString().slice(0, 10)
}

function App() {
  const [symbolsText, setSymbolsText] = useState(DEFAULT_SYMBOLS.join(', '))
  const [range, setRange] = useState('10y')
  const [equity, setEquity] = useState('100000')
  const [maxSymbols, setMaxSymbols] = useState('20')
  const [maxPositions, setMaxPositions] = useState('10')
  const [activeTab, setActiveTab] = useState('trades')
  const [activeModule, setActiveModule] = useState(() => moduleFromPath(window.location.pathname))
  const [density, setDensity] = useState('tight')
  const [isDark, setIsDark] = useState(false)
  const [report, setReport] = useState(null)
  const [loading, setLoading] = useState(false)
  const [status, setStatus] = useState('')
  const [error, setError] = useState('')
  const [liveSnapshot, setLiveSnapshot] = useState(null)
  const [liveLoading, setLiveLoading] = useState(false)
  const [liveError, setLiveError] = useState('')
  const [autoRefresh, setAutoRefresh] = useState(false)

  useEffect(() => {
    if (window.location.pathname === '/') {
      window.history.replaceState({}, '', pathForModule(activeModule))
    }
    const onPopState = () => setActiveModule(moduleFromPath(window.location.pathname))
    window.addEventListener('popstate', onPopState)
    return () => window.removeEventListener('popstate', onPopState)
  }, [])

  function navigateModule(moduleKey) {
    setActiveModule(moduleKey)
    const nextPath = pathForModule(moduleKey)
    if (window.location.pathname !== nextPath) {
      window.history.pushState({}, '', nextPath)
    }
  }

  async function loadPortfolio({ refresh = false } = {}) {
    setLoading(true)
    setError('')
    setStatus(refresh ? '正在批量更新行情...' : '正在读取缓存并回测...')
    const params = new URLSearchParams({
      symbols: symbolsText,
      range,
      equity,
      maxSymbols,
      maxPositions,
      dailyEma: '1',
      refresh: refresh ? '1' : '0',
      timeout: '25',
    })
    try {
      const response = await fetch(`/api/portfolio?${params.toString()}`)
      const data = await response.json()
      if (!response.ok || data.error) throw new Error(data.error || `HTTP ${response.status}`)
      setReport(data)
      const errors = Object.keys(data.data?.provider_errors || {}).length
      setStatus(`扫描 ${data.metrics.scanned_symbols} 只，交易 ${data.trades.length} 笔，持仓 ${data.open_positions.length} 只${errors ? `，行情失败 ${errors} 只` : ''}`)
    } catch (err) {
      setError(err.message)
      setStatus('')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (activeModule === 'research' && !report && !loading) {
      loadPortfolio({ refresh: false })
    }
  }, [activeModule])

  async function loadLivePositions() {
    setLiveLoading(true)
    setLiveError('')
    try {
      const response = await fetch('/api/live/positions?mode=paper&timeout=10')
      const data = await response.json()
      if (!response.ok || data.error) throw new Error(data.error || `HTTP ${response.status}`)
      setLiveSnapshot(data)
    } catch (err) {
      setLiveError(err.message)
    } finally {
      setLiveLoading(false)
    }
  }

  useEffect(() => {
    if (activeModule === 'live' && !liveSnapshot && !liveLoading) {
      loadLivePositions()
    }
  }, [activeModule])

  useEffect(() => {
    if (activeModule !== 'live' || !autoRefresh) return undefined
    const timer = window.setInterval(() => {
      loadLivePositions()
    }, 15000)
    return () => window.clearInterval(timer)
  }, [activeModule, autoRefresh])

  const metrics = report?.metrics || {}
  const providerErrors = report?.data?.provider_errors || {}
  const skippedSymbols = report?.skipped_symbols || []
  const parsedSymbols = useMemo(() => parseSymbols(symbolsText), [symbolsText])
  const latestSignal = report?.signals?.length ? report.signals[report.signals.length - 1] : null
  const returnState = Number(metrics.net_return_percent || 0) >= 0 ? 'positive' : 'negative'
  const tableSize = density === 'comfortable' ? 'middle' : 'small'

  // antd ConfigProvider — 与自定义 CSS 变量对齐
  const antdConfig = {
    algorithm: isDark ? antdTheme.darkAlgorithm : antdTheme.defaultAlgorithm,
    token: {
      colorPrimary:        isDark ? '#3d80a8' : '#1a5c8a',
      colorSuccess:        isDark ? '#3dc98a' : '#0d7a42',
      colorError:          isDark ? '#f06b60' : '#c0312a',
      colorWarning:        isDark ? '#e8a83a' : '#b45309',
      colorLink:           isDark ? '#3d80a8' : '#1a5c8a',
      colorBgContainer:    isDark ? '#0d1520' : '#ffffff',
      colorBgElevated:     isDark ? '#111c28' : '#ffffff',
      colorBgLayout:       isDark ? '#070c12' : '#f0f4f8',
      colorBorder:         isDark ? '#1e2f42' : '#c8d6e4',
      colorBorderSecondary:isDark ? '#172332' : '#dde8f0',
      colorText:           isDark ? '#edf2f8' : '#0d1b2a',
      colorTextSecondary:  isDark ? '#a8b8cb' : '#3d5166',
      colorTextTertiary:   isDark ? '#8a9db4' : '#526678',
      colorTextQuaternary: isDark ? '#6a7e94' : '#7a9ab4',
      colorFill:           isDark ? '#111c28' : '#f2f6fa',
      colorFillSecondary:  isDark ? '#0f1a24' : '#f7f9fc',
      borderRadius:        8,
      borderRadiusLG:      10,
      borderRadiusSM:      6,
      fontSize:            14,
      fontFamily:          "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', sans-serif",
      fontFamilyCode:      "'JetBrains Mono', 'SFMono-Regular', Consolas, 'Liberation Mono', monospace",
      boxShadow:           isDark
        ? '0 20px 48px rgba(0,0,0,.32)'
        : '0 2px 8px rgba(13,27,42,.06), 0 12px 32px rgba(13,27,42,.08)',
    },
    components: {
      Card: {
        headerBg:        isDark ? '#111c28' : '#f2f6fa',
        headerFontSize:  13,
        headerHeight:    42,
        paddingLG:       14,
      },
      Table: {
        headerBg:        isDark ? '#111c28' : '#f2f6fa',
        headerColor:     isDark ? '#a8b8cb' : '#3d5166',
        headerSplitColor:'transparent',
        rowHoverBg:      isDark ? 'rgba(61,128,168,.1)' : 'rgba(26,92,138,.06)',
        fontSize:        13,
      },
      Tabs: {
        itemColor:       isDark ? '#a8b8cb' : '#3d5166',
        itemActiveColor: isDark ? '#edf2f8' : '#0d1b2a',
        itemHoverColor:  isDark ? '#edf2f8' : '#0d1b2a',
        inkBarColor:     isDark ? '#e2b660' : '#a0722a',
        cardBg:          isDark ? '#111c28' : '#f2f6fa',
      },
      Segmented: {
        trackBg:         isDark ? '#0a111a' : '#edf2f8',
        itemSelectedBg:  isDark ? '#111c28' : '#ffffff',
        itemColor:       isDark ? '#a8b8cb' : '#3d5166',
        itemSelectedColor:isDark ? '#edf2f8' : '#0d1b2a',
      },
      Badge: {
        fontSize: 13,
      },
      Alert: {
        fontSize: 13,
      },
      Button: {
        fontSize: 14,
        fontWeight: 600,
      },
      Input: {
        fontSize: 13,
      },
      Select: {
        fontSize: 13,
      },
      Tag: {
        fontSize: 12,
      },
    },
  }

  return (
    <ConfigProvider theme={antdConfig}>
      <AntApp>
        <div className={`app${isDark ? ' theme-dark' : ''}`}>

          {/* ── 顶部导航栏 ── */}
          <header className="terminal-bar">
            <div className="terminal-brand">
              <div className="logo-lockup">
                <span className="logo-mark">Q</span>
                <div>
                  <strong>IBKR Bot Research</strong>
                  <span>美股周线组合策略</span>
                </div>
              </div>
            </div>
            <div className="terminal-actions">
              <StatusBadge
                label={activeModule === 'live' ? (liveLoading ? '同步中' : liveError ? '异常' : '就绪') : (loading ? '运行中' : error ? '异常' : '就绪')}
                tone={activeModule === 'live' ? (liveError ? 'danger' : liveLoading ? 'warn' : 'ok') : (error ? 'danger' : loading ? 'warn' : 'ok')}
              />
              <Segmented
                value={isDark ? 'dark' : 'light'}
                options={[{ label: '浅色', value: 'light' }, { label: '深色', value: 'dark' }]}
                onChange={(v) => setIsDark(v === 'dark')}
              />
              <Segmented
                value={density}
                options={[{ label: '紧凑', value: 'tight' }, { label: '舒适', value: 'comfortable' }]}
                onChange={setDensity}
              />
            </div>
          </header>

          {/* ── 主布局 ── */}
          <div className="platform-shell">

            {/* ── 左侧参数面板 ── */}
            <aside className="strategy-rail">
              <Card size="small" className="side-menu-card" title="模块">
                <div className="side-menu">
                  {MODULES.map((item) => (
                    <button
                      key={item.key}
                      className={activeModule === item.key ? 'active' : ''}
                      onClick={() => navigateModule(item.key)}
                    >
                      <strong>{item.label}</strong>
                      <span>{item.description}</span>
                    </button>
                  ))}
                </div>
              </Card>

              {activeModule === 'research' ? (
                <>
              <div className="rail-heading">
                <span className="eyebrow">Universe</span>
                <Title level={4} className="rail-title">股票池与参数</Title>
                <Text type="secondary" className="rail-desc">
                  {parsedSymbols.length} 个输入标的，最多扫描 {maxSymbols} 只
                </Text>
              </div>

              <Card size="small" title="股票池" extra={<Text type="secondary">逗号或换行</Text>}>
                <Input.TextArea
                  value={symbolsText}
                  onChange={(e) => setSymbolsText(e.target.value.toUpperCase())}
                  spellCheck={false}
                  autoSize={{ minRows: 6, maxRows: 11 }}
                  aria-label="股票池"
                />
                <div className="preset-grid">
                  {PRESETS.map(([label, symbols]) => (
                    <Button key={label} size="small" onClick={() => setSymbolsText(symbols.join(', '))}>
                      {label}
                    </Button>
                  ))}
                </div>
              </Card>

              <Card size="small" title="回测参数" extra={<Text type="secondary">周线级别</Text>}>
                <div className="params-grid">
                  <Field label="初始资金">
                    <Input prefix="$" value={equity} onChange={(e) => setEquity(e.target.value)} />
                  </Field>
                  <Field label="行情区间">
                    <Select value={range} onChange={setRange} options={RANGE_OPTIONS} style={{ width: '100%' }} />
                  </Field>
                  <Field label="最多扫描">
                    <Input value={maxSymbols} onChange={(e) => setMaxSymbols(e.target.value)} />
                  </Field>
                  <Field label="最大持仓">
                    <Input value={maxPositions} onChange={(e) => setMaxPositions(e.target.value)} />
                  </Field>
                </div>
              </Card>

              <div className="action-stack">
                <Button type="primary" block loading={loading} onClick={() => loadPortfolio({ refresh: false })}>
                  使用缓存回测
                </Button>
                <Button block loading={loading} onClick={() => loadPortfolio({ refresh: true })}>
                  更新行情并回测
                </Button>
              </div>

              <Alert
                type="info"
                showIcon
                message="数据提示"
                description="完整标普 500 建议先分批更新行情，缓存后再整体回测，避免免费接口限流。"
              />
                </>
              ) : (
                <>
                  <div className="rail-heading">
                    <span className="eyebrow">Live</span>
                    <Title level={4} className="rail-title">实时持仓</Title>
                    <Text type="secondary" className="rail-desc">
                      只读连接 IB Gateway paper 账户
                    </Text>
                  </div>

                  <Card size="small" title="连接设置" extra={<Text type="secondary">只读</Text>}>
                    <div className="live-side-stack">
                      <SideInfo label="模式" value="paper" />
                      <SideInfo label="端口" value={liveSnapshot ? `${liveSnapshot.host}:${liveSnapshot.port}` : '127.0.0.1:4002'} />
                      <SideInfo label="账户" value={liveSnapshot?.account || '未同步'} />
                    </div>
                  </Card>

                  <Card size="small" title="刷新控制">
                    <div className="live-control-row">
                      <Text type="secondary">15 秒自动刷新</Text>
                      <Switch checked={autoRefresh} onChange={setAutoRefresh} />
                    </div>
                    <Button type="primary" block loading={liveLoading} onClick={loadLivePositions}>
                      刷新持仓
                    </Button>
                  </Card>

                  <Alert
                    type={liveError ? 'error' : 'info'}
                    showIcon
                    message={liveError ? 'IBKR 连接异常' : '持仓提示'}
                    description={liveError || '需要 IB Gateway 已启动，并启用 API Socket。此模块不会下单。'}
                  />
                </>
              )}
            </aside>

            {/* ── 右侧工作区 ── */}
            <main className="workspace">
              {activeModule === 'research' ? (
                <>

              {/* Hero 横幅 */}
              <section className="hero-strip">
                <div>
                  <span className="eyebrow">Portfolio Strategy Lab</span>
                  <Title level={3} className="hero-title">标普成分股信号筛选与组合回测</Title>
                  <Text className={`state-text${error ? ' error' : loading ? ' loading' : ''}`}>
                    {error || status || '等待回测'}
                  </Text>
                </div>
                <div className="hero-stats">
                  <MetricMini label="组合收益" value={formatPercent(metrics.net_return_percent)} tone={returnState} />
                  <MetricMini label="最大回撤" value={formatMoney(metrics.max_drawdown)} tone="negative" />
                  <MetricMini label="胜率" value={formatPercent(metrics.win_rate)} />
                </div>
              </section>

              {/* 指标看板 */}
              <section className="metric-board">
                <MetricCard label="期末权益"    value={formatMoney(metrics.ending_equity)}    tone={returnState} meta={`初始 ${formatMoney(metrics.starting_equity)}`} />
                <MetricCard label="净盈亏"      value={formatMoney(metrics.net_pnl)}          tone={returnState} meta="已实现 + 浮动" />
                <MetricCard label="交易笔数"    value={formatNumber(metrics.trades)}          meta={`${formatNumber(metrics.traded_symbols)} 只发生交易`} />
                <MetricCard label="当前持仓"    value={formatNumber(metrics.open_positions)}  meta={`上限 ${maxPositions} 只`} />
                <MetricCard label="扫描股票"    value={formatNumber(metrics.scanned_symbols)} meta={`${skippedSymbols.length} 只缺失`} />
                <MetricCard label="Profit Factor" value={Number(metrics.profit_factor || 0).toFixed(2)} meta="盈利因子" />
              </section>

              {/* 图表区 */}
              <section className="analysis-grid">
                <ChartPanel title="组合资金曲线" hint={chartRange(report?.equity_curve)} tone="positive" legendLabel="Equity">
                  <InteractiveChart rows={report?.equity_curve || []} valueKey="equity" color="var(--chart-equity)" formatter={formatMoney} />
                </ChartPanel>
                <ChartPanel title="回撤与风险" hint="Drawdown" tone="negative" legendLabel="Risk">
                  <InteractiveChart rows={report?.drawdown_curve || []} valueKey="drawdown" color="var(--chart-drawdown)" formatter={formatMoney} />
                </ChartPanel>
              </section>

              {/* 行情 tape */}
              <section className="market-tape">
                <TapeItem label="最新信号" value={latestSignal ? `${latestSignal.symbol} ${latestSignal.side === 'buy' ? '买入' : '卖出'}` : '暂无'} />
                <TapeItem label="信号原因" value={latestSignal?.reason || '暂无'} />
                <TapeItem label="行情错误" value={`${Object.keys(providerErrors).length} 只`} tone={Object.keys(providerErrors).length ? 'negative' : 'positive'} />
                <TapeItem label="缓存缺失" value={`${skippedSymbols.length} 只`} tone={skippedSymbols.length ? 'negative' : 'positive'} />
              </section>

              {/* 结果标签页 */}
              <Card className="result-panel" styles={{ body: { padding: 0 } }}>
                <Tabs
                  activeKey={activeTab}
                  onChange={setActiveTab}
                  className="result-tabs"
                  items={[
                    { key: 'trades',    label: tabLabel('交易明细',   report?.trades?.length || 0),             children: <TradeTable    trades={report?.trades || []}         size={tableSize} /> },
                    { key: 'positions', label: tabLabel('当前持仓',   report?.open_positions?.length || 0),     children: <PositionTable rows={report?.open_positions || []}   size={tableSize} /> },
                    { key: 'symbols',   label: tabLabel('股票池状态', (report?.symbols?.length || 0) + skippedSymbols.length), children: <SymbolStatus symbols={report?.symbols || []} skipped={skippedSymbols} errors={providerErrors} /> },
                    { key: 'signals',   label: tabLabel('信号流水',   report?.signals?.length || 0),            children: <SignalTable   rows={report?.signals || []}          size={tableSize} /> },
                  ]}
                />
              </Card>
                </>
              ) : (
                <LivePositionsWorkspace
                  snapshot={liveSnapshot}
                  loading={liveLoading}
                  error={liveError}
                  autoRefresh={autoRefresh}
                  onAutoRefreshChange={setAutoRefresh}
                  onRefresh={loadLivePositions}
                  tableSize={tableSize}
                />
              )}

            </main>
          </div>
        </div>
      </AntApp>
    </ConfigProvider>
  )
}

function LivePositionsWorkspace({
  snapshot,
  loading,
  error,
  autoRefresh,
  onAutoRefreshChange,
  onRefresh,
  tableSize,
}) {
  const metrics = snapshot?.metrics || {}
  const summary = snapshot?.account_summary || {}
  const positions = snapshot?.positions || []
  const timestamp = snapshot?.timestamp ? new Date(snapshot.timestamp).toLocaleString() : '尚未同步'

  return (
    <>
      <section className="hero-strip live-hero">
        <div>
          <span className="eyebrow">IBKR Live Portfolio</span>
          <Title level={3} className="hero-title">实时持仓与账户快照</Title>
          <Text className={`state-text${error ? ' error' : loading ? ' loading' : ''}`}>
            {error || (loading ? '正在从 IB Gateway 读取账户与持仓...' : `最近同步：${timestamp}`)}
          </Text>
        </div>
        <div className="live-actions">
          <Space>
            <Text type="secondary">15 秒自动刷新</Text>
            <Switch checked={autoRefresh} onChange={onAutoRefreshChange} />
          </Space>
          <Button type="primary" loading={loading} onClick={onRefresh}>刷新持仓</Button>
        </div>
      </section>

      {error && (
        <Alert
          type="error"
          showIcon
          message="无法读取 IBKR 实时持仓"
          description="确认 IB Gateway 已启动，API Socket 已启用，并且当前使用 paper 默认端口 4002。这个模块只读连接，不会下单。"
        />
      )}

      <section className="metric-board">
        <MetricCard label="Net Liquidation" value={formatMoney(summary.net_liquidation)} meta={snapshot?.account || '账户未连接'} />
        <MetricCard label="Buying Power" value={formatMoney(summary.buying_power)} meta="账户购买力" />
        <MetricCard label="持仓市值" value={formatMoney(metrics.market_value)} meta={`${formatNumber(metrics.positions)} 个持仓`} />
        <MetricCard label="浮动盈亏" value={formatMoney(metrics.unrealized_pnl)} tone={Number(metrics.unrealized_pnl || 0) >= 0 ? 'positive' : 'negative'} meta="IBKR portfolio()" />
        <MetricCard label="Open Orders" value={formatNumber(metrics.open_orders)} meta="当前未成交订单" />
        <MetricCard label="连接端口" value={snapshot ? `${snapshot.host}:${snapshot.port}` : 'paper'} meta={`clientId ${snapshot?.client_id || '-'}`} />
      </section>

      <section className="market-tape">
        <TapeItem label="连接状态" value={snapshot?.connected ? '已连接' : '未连接'} tone={snapshot?.connected ? 'positive' : 'negative'} />
        <TapeItem label="只读模式" value={snapshot?.readonly ? '开启' : '未知'} tone="positive" />
        <TapeItem label="账户币种" value={summary.currency || 'USD'} />
        <TapeItem label="同步时间" value={timestamp} />
      </section>

      <Card
        className="result-panel live-result"
        title="IBKR 实时持仓明细"
        extra={<Text type="secondary">数据来自 IB Gateway positions() + portfolio()</Text>}
        styles={{ body: { padding: 0 } }}
      >
        <LivePositionTable rows={positions} size={tableSize} />
      </Card>
    </>
  )
}

function LivePositionTable({ rows, size }) {
  const columns = [
    { title: '股票', dataIndex: 'symbol', fixed: 'left', render: symbolCell },
    { title: '类型', dataIndex: 'sec_type' },
    { title: '账户', dataIndex: 'account' },
    { title: '数量', dataIndex: 'quantity', align: 'right', render: numberCell },
    { title: '平均成本', dataIndex: 'avg_cost', align: 'right', render: moneyOrDash },
    { title: '市场价', dataIndex: 'market_price', align: 'right', render: moneyOrDash },
    { title: '市值', dataIndex: 'market_value', align: 'right', render: moneyOrDash },
    { title: '浮动盈亏', dataIndex: 'unrealized_pnl', align: 'right', render: pnlOrDash },
    { title: '收益率', dataIndex: 'pnl_percent', align: 'right', render: percentOrDash },
    { title: '币种', dataIndex: 'currency' },
  ]
  return (
    <Table
      rowKey={(row, index) => `${row.con_id || row.symbol}-${index}`}
      size={size}
      columns={columns}
      dataSource={rows}
      pagination={false}
      scroll={{ x: 'max-content', y: 520 }}
      locale={{ emptyText: <AntEmpty description="IBKR 当前没有返回持仓。" /> }}
    />
  )
}

// ── 工具函数 ──────────────────────────────────────────
function parseSymbols(text) {
  return text.replace(/\n|;/g, ',').split(',').map((s) => s.trim()).filter(Boolean)
}

function semanticColor(tone) {
  if (tone === 'positive') return 'var(--positive)'
  if (tone === 'negative') return 'var(--negative)'
  return undefined
}

function tabLabel(label, count) {
  return <Space size={6}>{label}<Tag>{count}</Tag></Space>
}

function chartRange(rows = []) {
  if (!rows.length) return '无数据'
  return `${formatBacktestTime(rows[0].timestamp)} – ${formatBacktestTime(rows[rows.length - 1].timestamp)}`
}

// ── 小组件 ──────────────────────────────────────────
function Field({ label, children }) {
  return (
    <div className="field">
      <Text type="secondary" className="field-label">{label}</Text>
      {children}
    </div>
  )
}

function StatusBadge({ label, tone }) {
  const status = tone === 'danger' ? 'error' : tone === 'warn' ? 'warning' : 'success'
  return <Badge status={status} text={label} className="status-badge" />
}

function SideInfo({ label, value }) {
  return (
    <div className="side-info">
      <Text type="secondary">{label}</Text>
      <Text strong>{value}</Text>
    </div>
  )
}

function MetricMini({ label, value, tone = '' }) {
  return (
    <div className="metric-mini">
      <span className="metric-mini-label">{label}</span>
      <strong className="metric-mini-value" style={{ color: semanticColor(tone) }}>{value}</strong>
    </div>
  )
}

function MetricCard({ label, value, meta, tone = '' }) {
  return (
    <Card size="small" className="metric-card">
      <Statistic
        title={label}
        value={value}
        valueStyle={{ color: semanticColor(tone), fontSize: 20, fontFamily: 'var(--font-mono)', fontWeight: 600 }}
      />
      {meta && <Text type="secondary" className="metric-meta">{meta}</Text>}
    </Card>
  )
}

function ChartPanel({ title, hint, tone, legendLabel, children }) {
  return (
    <Card
      className="chart-panel"
      title={
        <div className="chart-panel-title">
          <span>{title}</span>
          <Text type="secondary" className="chart-hint">{hint}</Text>
        </div>
      }
      extra={<span className={`chart-legend ${tone}`}>{legendLabel}</span>}
      styles={{ body: { padding: 0 } }}
    >
      {children}
    </Card>
  )
}

function InteractiveChart({ rows, valueKey, color, formatter }) {
  const [hoverIndex, setHoverIndex] = useState(null)
  const chart = useMemo(() => buildChart(rows, valueKey), [rows, valueKey])
  const hover = hoverIndex == null ? null : rows[hoverIndex]
  return (
    <div className="chart-wrap">
      <svg
        className="chart"
        viewBox={`0 0 ${chart.width} ${chart.height}`}
        onMouseLeave={() => setHoverIndex(null)}
        onMouseMove={(e) => {
          if (!rows.length) return
          const rect = e.currentTarget.getBoundingClientRect()
          const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left - chart.pad.l) / (rect.width - chart.pad.l - chart.pad.r)))
          setHoverIndex(Math.round(ratio * (rows.length - 1)))
        }}
      >
        {chart.grid.map((y) => (
          <line key={y} x1={chart.pad.l} y1={y} x2={chart.width - chart.pad.r} y2={y} stroke="var(--chart-grid)" />
        ))}
        <line x1={chart.pad.l} y1={chart.pad.t} x2={chart.pad.l} y2={chart.height - chart.pad.b} stroke="var(--chart-axis)" />
        <line x1={chart.pad.l} y1={chart.height - chart.pad.b} x2={chart.width - chart.pad.r} y2={chart.height - chart.pad.b} stroke="var(--chart-axis)" />
        <text x="10" y={chart.pad.t + 4} fill="var(--muted-hex)" fontSize="11">{formatter(chart.max)}</text>
        <text x="10" y={chart.height - chart.pad.b} fill="var(--muted-hex)" fontSize="11">{formatter(chart.min)}</text>
        <polyline points={chart.points} fill="none" stroke={color} strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" />
        {hover && (
          <>
            <line x1={chart.x(hoverIndex)} y1={chart.pad.t} x2={chart.x(hoverIndex)} y2={chart.height - chart.pad.b} stroke="var(--chart-crosshair)" strokeDasharray="4 4" />
            <circle cx={chart.x(hoverIndex)} cy={chart.y(Number(hover[valueKey]))} r="4" fill={color} stroke="var(--panel-hex)" strokeWidth="2" />
          </>
        )}
      </svg>
      {hover && (
        <div className="chart-tooltip" style={{ left: `${(chart.x(hoverIndex) / chart.width) * 100}%`, top: chart.y(Number(hover[valueKey])) }}>
          <strong>{formatBacktestTime(hover.timestamp)}</strong>
          <span>{formatter(hover[valueKey])}</span>
        </div>
      )}
    </div>
  )
}

function buildChart(rows, valueKey) {
  const width = 760, height = 300
  const pad = { l: 68, r: 18, t: 22, b: 30 }
  const values = rows.map((r) => Number(r[valueKey]))
  const min = values.length ? Math.min(...values) : 0
  const max = values.length ? Math.max(...values) : 1
  const span = max - min || 1
  const x = (i) => pad.l + (i / Math.max(rows.length - 1, 1)) * (width - pad.l - pad.r)
  const y = (v) => pad.t + (1 - (v - min) / span) * (height - pad.t - pad.b)
  const points = values.map((v, i) => `${x(i)},${y(v)}`).join(' ')
  const grid = [0, 1, 2, 3].map((s) => pad.t + (s / 3) * (height - pad.t - pad.b))
  return { width, height, pad, min, max, x, y, points, grid }
}

function TapeItem({ label, value, tone = '' }) {
  return (
    <Card size="small" className="tape-card">
      <div className="tape-inner">
        <Text type="secondary" className="tape-label">{label}</Text>
        <Text strong className="tape-value" style={{ color: semanticColor(tone) }}>{value}</Text>
      </div>
    </Card>
  )
}

function TradeTable({ trades, size }) {
  const columns = [
    { title: '股票',   dataIndex: 'symbol',         fixed: 'left', render: symbolCell },
    { title: '入场时间', dataIndex: 'entry_time', render: formatBacktestTime },
    { title: '出场时间', dataIndex: 'exit_time', render: formatBacktestTime },
    { title: '股数',   dataIndex: 'shares',          align: 'right' },
    { title: '入场价', dataIndex: 'entry_price',     align: 'right', render: formatMoney },
    { title: '出场价', dataIndex: 'exit_price',      align: 'right', render: formatMoney },
    { title: '盈亏',   dataIndex: 'pnl',             align: 'right', render: pnlCell },
    { title: '收益',   dataIndex: 'return_percent',  align: 'right', render: percentCell },
    { title: '原因',   dataIndex: 'exit_reason' },
  ]
  return (
    <Table
      rowKey={(t, i) => `${t.symbol}-${t.entry_time}-${i}`}
      size={size}
      columns={columns}
      dataSource={trades}
      pagination={false}
      scroll={{ x: 'max-content', y: 480 }}
      locale={{ emptyText: <AntEmpty description="暂无已平仓交易。先更新更多股票行情，或放宽策略参数后再回测。" /> }}
    />
  )
}

function PositionTable({ rows, size }) {
  const columns = [
    { title: '股票',     dataIndex: 'symbol',         fixed: 'left', render: symbolCell },
    { title: '入场时间', dataIndex: 'entry_time',      render: formatBacktestTime },
    { title: '股数',     dataIndex: 'shares',          align: 'right' },
    { title: '入场价',   dataIndex: 'entry_price',     align: 'right', render: formatMoney },
    { title: '最新价',   dataIndex: 'last_price',      align: 'right', render: formatMoney },
    { title: '止损价',   dataIndex: 'current_stop',    align: 'right', render: formatMoney },
    { title: '浮动盈亏', dataIndex: 'unrealized_pnl',  align: 'right', render: pnlCell },
    { title: '收益',     dataIndex: 'return_percent',  align: 'right', render: percentCell },
  ]
  return (
    <Table
      rowKey="symbol"
      size={size}
      columns={columns}
      dataSource={rows}
      pagination={false}
      scroll={{ x: 'max-content', y: 480 }}
      locale={{ emptyText: <AntEmpty description="当前没有持仓。" /> }}
    />
  )
}

function SignalTable({ rows, size }) {
  const columns = [
    { title: '时间', dataIndex: 'timestamp', render: formatBacktestTime },
    { title: '股票', dataIndex: 'symbol', render: symbolCell },
    { title: '方向', dataIndex: 'side',   render: sideCell },
    { title: '原因', dataIndex: 'reason' },
  ]
  return (
    <Table
      rowKey={(r, i) => `${r.timestamp}-${r.symbol}-${i}`}
      size={size}
      columns={columns}
      dataSource={rows.slice().reverse()}
      pagination={false}
      scroll={{ x: 'max-content', y: 480 }}
      locale={{ emptyText: <AntEmpty description="暂无买入/卖出信号。" /> }}
    />
  )
}

function SymbolStatus({ symbols, skipped, errors }) {
  const errorRows = Object.entries(errors)
  return (
    <div className="status-grid">
      <StatusList title="已参与回测" rows={symbols} color="success" />
      <StatusList title="本地缺失/数据不足" rows={skipped} color="warning" />
      <Card size="small" title="行情更新失败" className="status-list-card">
        {errorRows.length
          ? <div className="error-list">{errorRows.map(([sym, msg]) => (
              <Alert key={sym} type="error" message={sym} description={msg} style={{ marginBottom: 8 }} />
            ))}</div>
          : <AntEmpty description="没有失败记录。" />
        }
      </Card>
    </div>
  )
}

function StatusList({ title, rows, color }) {
  return (
    <Card size="small" title={title} className="status-list-card">
      {rows.length
        ? <Space wrap size={[6, 6]}>{rows.map((s) => <Tag color={color} key={s}>{s}</Tag>)}</Space>
        : <AntEmpty description="暂无记录。" />
      }
    </Card>
  )
}

function symbolCell(value) {
  return <Text strong className="symbol-cell">{value}</Text>
}

function pnlCell(value) {
  return <Text className={Number(value || 0) >= 0 ? 'positive' : 'negative'}>{formatMoney(value)}</Text>
}

function numberCell(value) {
  return value === null || value === undefined ? '-' : formatNumber(value)
}

function moneyOrDash(value) {
  if (value === null || value === undefined) return <Text type="secondary">-</Text>
  return formatMoney(value)
}

function pnlOrDash(value) {
  if (value === null || value === undefined) return <Text type="secondary">-</Text>
  return pnlCell(value)
}

function percentCell(value) {
  return <Text className={Number(value || 0) >= 0 ? 'positive' : 'negative'}>{formatPercent(value)}</Text>
}

function percentOrDash(value) {
  if (value === null || value === undefined) return <Text type="secondary">-</Text>
  return percentCell(value)
}

function sideCell(side) {
  return <Tag color={side === 'buy' ? 'success' : 'error'}>{side === 'buy' ? '买入' : '卖出'}</Tag>
}

createRoot(document.getElementById('root')).render(<App />)
