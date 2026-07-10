const { useEffect, useMemo, useState } = React;

function formatMoney(value) {
  return new Intl.NumberFormat('en-US', { style: 'currency', currency: '美元', maximumFractionDigits: 0 }).format(value || 0);
}

function formatPercent(value) {
  return `${Number(value || 0).toFixed(2)}%`;
}

function App() {
  const [symbol, set股票] = useState('AAPL');
  const [range, set区间] = useState('10y');
  const [equity, set资金] = useState('100000');
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState('');
  const [error, setError] = useState('');

  async function loadReport({ refresh = false } = {}) {
    setLoading(true);
    setError('');
    setStatus(refresh ? '正在更新行情并重新回测...' : '正在加载回测报告...');
    const params = new URLSearchParams({
      symbol: symbol.trim().toUpperCase(),
      range,
      equity,
      dailyEma: '1',
      refresh: refresh ? '1' : '0',
      timeout: '25'
    });
    try {
      const response = await fetch(`/api/report?${params.toString()}`);
      const data = await response.json();
      if (!response.ok || data.error) throw new Error(data.error || `HTTP ${response.status}`);
      setReport(data);
      setStatus(`${data.symbol} 已就绪：${data.equity_curve.length} 个周线点，${data.trades.length} 笔已平仓交易。`);
    } catch (err) {
      setError(err.message);
      setStatus('');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let ignore = false;
    async function initialLoad() {
      if (!ignore) await loadReport({ refresh: false });
    }
    initialLoad();
    return () => { ignore = true; };
  }, []);

  const metrics = report?.metrics || {};
  const metricDefs = [
    ['期末权益', formatMoney(metrics.ending_equity), metrics.net_pnl >= 0 ? 'positive' : 'negative'],
    ['净盈亏', formatMoney(metrics.net_pnl), metrics.net_pnl >= 0 ? 'positive' : 'negative'],
    ['收益率', formatPercent(metrics.net_return_percent), metrics.net_return_percent >= 0 ? 'positive' : 'negative'],
    ['最大回撤', formatMoney(metrics.max_drawdown), 'negative'],
    ['交易笔数', metrics.trades ?? 0, ''],
    ['胜率', formatPercent(metrics.win_rate), ''],
  ];

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <h1>交互式回测看板</h1>
          <p>React 前端 + 本地 Python API</p>
        </div>
        <div className="controls">
          <div className="field">
            <label>股票</label>
            <input value={symbol} onChange={event => set股票(event.target.value.toUpperCase())} />
          </div>
          <div className="field">
            <label>区间</label>
            <select value={range} onChange={event => set区间(event.target.value)}>
              <option value="1y">1y</option>
              <option value="5y">5y</option>
              <option value="10y">10y</option>
              <option value="max">max</option>
            </select>
          </div>
          <div className="field">
            <label>资金</label>
            <input value={equity} onChange={event => set资金(event.target.value)} />
          </div>
          <button className="ghost" disabled={loading} onClick={() => loadReport({ refresh: false })}>使用缓存回测</button>
          <button className="primary" disabled={loading} onClick={() => loadReport({ refresh: true })}>更新行情并回测</button>
        </div>
      </header>
      <main className="shell">
        <div className={`status ${error ? 'error' : ''}`}>{error || status}</div>
        <section className="metrics">
          {metricDefs.map(([label, value, cls]) => (
            <div className="metric" key={label}>
              <span>{label}</span>
              <strong className={cls}>{value}</strong>
            </div>
          ))}
        </section>
        <section className="grid">
          <div className="panel">
            <div className="panel-head">
              <h2>资金 Curve</h2>
              <span className="hint">鼠标悬停查看数值</span>
            </div>
            <InteractiveChart rows={report?.equity_curve || []} valueKey="equity" color="#2563eb" formatter={formatMoney} />
          </div>
          <div className="panel">
            <div className="panel-head">
              <h2>回撤曲线</h2>
              <span className="hint">美元</span>
            </div>
            <InteractiveChart rows={report?.drawdown_curve || []} valueKey="drawdown" color="#c2413a" formatter={formatMoney} />
          </div>
        </section>
        <section className="panel" style={{ marginTop: 14 }}>
          <div className="panel-head">
            <h2>交易笔数</h2>
            <span className="hint">{report?.trades?.length || 0} 笔已平仓交易</span>
          </div>
          <TradeTable trades={report?.trades || []} />
        </section>
      </main>
    </div>
  );
}

function InteractiveChart({ rows, valueKey, color, formatter }) {
  const [hoverIndex, setHoverIndex] = useState(null);
  const chart = useMemo(() => buildChart(rows, valueKey), [rows, valueKey]);
  const hover = hoverIndex == null ? null : rows[hoverIndex];
  return (
    <div className="chart-wrap">
      <svg className="chart" viewBox={`0 0 ${chart.width} ${chart.height}`} onMouseLeave={() => setHoverIndex(null)} onMouseMove={event => {
        if (!rows.length) return;
        const rect = event.currentTarget.getBoundingClientRect();
        const x = event.clientX - rect.left;
        const ratio = Math.max(0, Math.min(1, (x - chart.pad.l) / (rect.width - chart.pad.l - chart.pad.r)));
        setHoverIndex(Math.round(ratio * (rows.length - 1)));
      }}>
        <line x1={chart.pad.l} y1={chart.pad.t} x2={chart.pad.l} y2={chart.height - chart.pad.b} stroke="#d8dee8" />
        <line x1={chart.pad.l} y1={chart.height - chart.pad.b} x2={chart.width - chart.pad.r} y2={chart.height - chart.pad.b} stroke="#d8dee8" />
        <text x="10" y={chart.pad.t + 4} fill="#667085" fontSize="11">{formatter(chart.max)}</text>
        <text x="10" y={chart.height - chart.pad.b} fill="#667085" fontSize="11">{formatter(chart.min)}</text>
        <polyline points={chart.points} fill="none" stroke={color} strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" />
        {hover && (
          <>
            <line x1={chart.x(hoverIndex)} y1={chart.pad.t} x2={chart.x(hoverIndex)} y2={chart.height - chart.pad.b} stroke="#94a3b8" strokeDasharray="4 4" />
            <circle cx={chart.x(hoverIndex)} cy={chart.y(Number(hover[valueKey]))} r="4" fill={color} />
          </>
        )}
      </svg>
      {hover && (
        <div className="tooltip" style={{ left: `${(chart.x(hoverIndex) / chart.width) * 100}%`, top: chart.y(Number(hover[valueKey])) }}>
          <strong>{hover.timestamp}</strong>
          <span>{formatter(hover[valueKey])}</span>
        </div>
      )}
    </div>
  );
}

function buildChart(rows, valueKey) {
  const width = 760, height = 370;
  const pad = { l: 58, r: 18, t: 24, b: 34 };
  const values = rows.map(row => Number(row[valueKey]));
  const min = values.length ? Math.min(...values) : 0;
  const max = values.length ? Math.max(...values) : 1;
  const span = max - min || 1;
  const x = index => pad.l + (index / Math.max(rows.length - 1, 1)) * (width - pad.l - pad.r);
  const y = value => pad.t + (1 - (value - min) / span) * (height - pad.t - pad.b);
  const points = values.map((value, index) => `${x(index)},${y(value)}`).join(' ');
  return { width, height, pad, min, max, x, y, points };
}

function TradeTable({ trades }) {
  if (!trades.length) return <div className="empty">No 笔已平仓交易.</div>;
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr><th>入场周</th><th>出场周</th><th>股数</th><th>入场价</th><th>出场价</th><th>盈亏</th><th>收益</th><th>原因</th></tr>
        </thead>
        <tbody>
          {trades.map((trade, index) => (
            <tr key={`${trade.entry_time}-${index}`}>
              <td>{trade.entry_time}</td>
              <td>{trade.exit_time}</td>
              <td>{trade.shares}</td>
              <td>{formatMoney(trade.entry_price)}</td>
              <td>{formatMoney(trade.exit_price)}</td>
              <td className={trade.pnl >= 0 ? 'positive' : 'negative'}>{formatMoney(trade.pnl)}</td>
              <td className={trade.return_percent >= 0 ? 'positive' : 'negative'}>{formatPercent(trade.return_percent)}</td>
              <td>{trade.exit_reason}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

ReactDOM.createRoot(document.getElementById('root')).render(<App />);
