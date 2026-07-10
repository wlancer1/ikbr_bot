from __future__ import annotations

import json
from html import escape
from pathlib import Path
from typing import Any, Dict, List, Optional

from ibkr_bot.config import StrategyConfig
from ibkr_bot.indicators.atr import average_true_range
from ibkr_bot.models import Bar, PositionState
from ibkr_bot.risk.position_sizer import PositionSizer
from ibkr_bot.strategy.weekly_turtle_strategy import WeeklyTurtleStrategy


def build_report(
    *,
    symbol: str,
    weekly_bars: List[Bar],
    config: StrategyConfig,
    account_equity: float,
    daily_ema: float,
) -> Dict[str, Any]:
    strategy = WeeklyTurtleStrategy(config)
    equity = account_equity
    peak_equity = account_equity
    position: Optional[PositionState] = None
    trades: List[Dict[str, Any]] = []
    equity_curve: List[Dict[str, Any]] = []
    drawdown_curve: List[Dict[str, Any]] = []
    open_trade: Optional[Dict[str, Any]] = None

    for index in range(1, len(weekly_bars)):
        history = weekly_bars[: index + 1]
        latest = history[-1]

        if position is not None:
            exit_price = None
            exit_reason = None
            exit_decision = strategy.evaluate_exit(weekly_bars=history, has_position=True)
            if latest.low <= position.current_stop:
                exit_price = position.current_stop
                exit_reason = "stop"
            elif exit_decision.should_exit:
                exit_price = latest.close
                exit_reason = exit_decision.reason

            if exit_price is not None:
                pnl = (exit_price - position.entry_price) * position.position_size
                equity += pnl
                trade = dict(open_trade or {})
                trade.update(
                    {
                        "exit_time": latest.timestamp,
                        "exit_price": round(exit_price, 4),
                        "exit_reason": exit_reason,
                        "pnl": round(pnl, 2),
                        "return_percent": round((exit_price / position.entry_price - 1) * 100, 2),
                    }
                )
                trades.append(trade)
                position = None
                open_trade = None
            else:
                atr = average_true_range(history, min(config.atr_period_weeks, len(history)))
                position = strategy.update_trailing_stop(position, latest_weekly_close=latest.close, atr=atr)

        if position is None:
            entry_decision = strategy.evaluate_entry(
                weekly_bars=history,
                daily_close=latest.close,
                daily_ema=daily_ema,
            )
            if entry_decision.should_enter:
                atr = average_true_range(history, config.atr_period_weeks)
                sizer = PositionSizer(
                    account_equity=equity,
                    risk_percent=config.risk_percent,
                    max_shares=config.max_shares,
                    min_stop_points=config.min_stop_points,
                )
                stop = sizer.initial_stop(latest.close, atr, config.initial_stop_atr)
                shares = sizer.shares_for(latest.close, stop)
                if shares > 0:
                    position = PositionState(
                        active_contract=symbol,
                        position_side="long",
                        position_size=shares,
                        entry_price=latest.close,
                        current_stop=stop,
                        highest_weekly_close_since_entry=latest.close,
                        atr_at_entry=atr,
                    )
                    open_trade = {
                        "entry_time": latest.timestamp,
                        "entry_price": round(latest.close, 4),
                        "shares": shares,
                        "initial_stop": round(stop, 4),
                        "entry_reason": entry_decision.reason,
                    }

        mark_to_market_equity = equity
        if position is not None:
            mark_to_market_equity += (latest.close - position.entry_price) * position.position_size
        peak_equity = max(peak_equity, mark_to_market_equity)
        drawdown = mark_to_market_equity - peak_equity
        equity_curve.append({"timestamp": latest.timestamp, "equity": round(mark_to_market_equity, 2)})
        drawdown_curve.append({"timestamp": latest.timestamp, "drawdown": round(drawdown, 2)})

    max_drawdown = min((point["drawdown"] for point in drawdown_curve), default=0)
    wins = [trade for trade in trades if trade["pnl"] > 0]
    losses = [trade for trade in trades if trade["pnl"] <= 0]
    gross_win = sum(trade["pnl"] for trade in wins)
    gross_loss = abs(sum(trade["pnl"] for trade in losses))
    ending_equity = equity_curve[-1]["equity"] if equity_curve else account_equity

    return {
        "symbol": symbol.upper(),
        "metrics": {
            "starting_equity": round(account_equity, 2),
            "ending_equity": round(ending_equity, 2),
            "net_pnl": round(ending_equity - account_equity, 2),
            "net_return_percent": round((ending_equity / account_equity - 1) * 100, 2),
            "trades": len(trades),
            "win_rate": round((len(wins) / len(trades) * 100) if trades else 0, 2),
            "profit_factor": round((gross_win / gross_loss) if gross_loss else 0, 2),
            "max_drawdown": round(max_drawdown, 2),
        },
        "equity_curve": equity_curve,
        "drawdown_curve": drawdown_curve,
        "trades": trades,
    }


def save_report_files(report: Dict[str, Any], output_dir: Path) -> Dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    symbol = report["symbol"].upper()
    json_path = output_dir / ("%s_backtest_report.json" % symbol)
    html_path = output_dir / ("%s_backtest_report.html" % symbol)
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    html_path.write_text(render_report_html(report), encoding="utf-8")
    return {"json": json_path, "html": html_path}


def render_report_html(report: Dict[str, Any]) -> str:
    payload = json.dumps(report)
    title = "%s Backtest Dashboard" % escape(str(report.get("symbol", "Stock")))
    return """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
  <style>
    :root {{
      --bg: #f7f8fa;
      --panel: #ffffff;
      --panel-2: #f1f4f8;
      --text: #17202a;
      --muted: #667085;
      --line: #d8dee8;
      --blue: #2563eb;
      --green: #16803c;
      --red: #c2413a;
      --ink: #0f172a;
      --radius: 8px;
      --shadow: 0 12px 34px rgba(15, 23, 42, 0.08);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--text);
      font-family: ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      letter-spacing: 0;
    }}
    .shell {{ max-width: 1240px; margin: 0 auto; padding: 28px; }}
    header {{ display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; margin-bottom: 22px; }}
    h1 {{ margin: 0; font-size: 30px; line-height: 1.15; font-weight: 720; color: var(--ink); }}
    .sub {{ margin-top: 8px; color: var(--muted); font-size: 14px; }}
    .badge {{ border: 1px solid var(--line); background: var(--panel); border-radius: 999px; padding: 7px 12px; color: var(--muted); font-size: 13px; white-space: nowrap; }}
    .metrics {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-bottom: 16px; }}
    .metric {{ background: var(--panel); border: 1px solid var(--line); border-radius: var(--radius); padding: 16px; box-shadow: 0 1px 2px rgba(15,23,42,.04); }}
    .metric label {{ display: block; color: var(--muted); font-size: 12px; margin-bottom: 8px; }}
    .metric strong {{ font-size: 24px; color: var(--ink); }}
    .positive {{ color: var(--green) !important; }}
    .negative {{ color: var(--red) !important; }}
    .grid {{ display: grid; grid-template-columns: 1.6fr .9fr; gap: 16px; }}
    .panel {{ background: var(--panel); border: 1px solid var(--line); border-radius: var(--radius); box-shadow: var(--shadow); overflow: hidden; }}
    .panel-head {{ display: flex; justify-content: space-between; align-items: center; padding: 14px 16px; border-bottom: 1px solid var(--line); background: #fbfcfe; }}
    .panel-head h2 {{ margin: 0; font-size: 15px; color: var(--ink); }}
    .chart {{ width: 100%; height: 340px; display: block; }}
    .table-wrap {{ overflow: auto; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ padding: 11px 12px; border-bottom: 1px solid var(--line); text-align: right; white-space: nowrap; }}
    th:first-child, td:first-child {{ text-align: left; }}
    th {{ color: var(--muted); font-weight: 600; background: #fbfcfe; }}
    .empty {{ padding: 22px; color: var(--muted); font-size: 14px; }}
    .foot {{ margin-top: 16px; color: var(--muted); font-size: 12px; }}
    @media (max-width: 860px) {{
      .shell {{ padding: 18px; }}
      header {{ align-items: flex-start; flex-direction: column; }}
      .metrics {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      .grid {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <div class="shell">
    <header>
      <div>
        <h1>Backtest Dashboard</h1>
        <div class="sub">Weekly trend-following report for <strong id="symbol"></strong></div>
      </div>
      <div class="badge">Generated from local backtest report</div>
    </header>
    <section class="metrics" id="metrics"></section>
    <section class="grid">
      <div class="panel">
        <div class="panel-head"><h2>Equity Curve</h2><span class="sub" id="curve-range"></span></div>
        <svg id="equity-chart" class="chart" role="img" aria-label="Equity curve"></svg>
      </div>
      <div class="panel">
        <div class="panel-head"><h2>Drawdown</h2><span class="sub">USD</span></div>
        <svg id="drawdown-chart" class="chart" role="img" aria-label="Drawdown curve"></svg>
      </div>
    </section>
    <section class="panel" style="margin-top:16px">
      <div class="panel-head"><h2>Trades</h2><span class="sub" id="trade-count"></span></div>
      <div class="table-wrap" id="trades"></div>
    </section>
    <div class="foot">Signal data may come from a free market data provider. Execution prices must be reconciled with IBKR fills before live trading.</div>
  </div>
  <script>
    window.BACKTEST_REPORT = {payload};
    const report = window.BACKTEST_REPORT;
    const fmtMoney = value => new Intl.NumberFormat('en-US', {{ style: 'currency', currency: 'USD', maximumFractionDigits: 0 }}).format(value || 0);
    const fmtPct = value => `${{Number(value || 0).toFixed(2)}}%`;
    document.getElementById('symbol').textContent = report.symbol;
    const metricDefs = [
      ['Ending Equity', fmtMoney(report.metrics.ending_equity), report.metrics.net_pnl >= 0 ? 'positive' : 'negative'],
      ['Net PnL', fmtMoney(report.metrics.net_pnl), report.metrics.net_pnl >= 0 ? 'positive' : 'negative'],
      ['Return', fmtPct(report.metrics.net_return_percent), report.metrics.net_return_percent >= 0 ? 'positive' : 'negative'],
      ['Max Drawdown', fmtMoney(report.metrics.max_drawdown), 'negative'],
      ['Trades', report.metrics.trades, ''],
      ['Win Rate', fmtPct(report.metrics.win_rate), ''],
      ['Profit Factor', Number(report.metrics.profit_factor || 0).toFixed(2), ''],
      ['Starting Equity', fmtMoney(report.metrics.starting_equity), ''],
    ];
    document.getElementById('metrics').innerHTML = metricDefs.map(([label, value, cls]) => `<div class="metric"><label>${{label}}</label><strong class="${{cls}}">${{value}}</strong></div>`).join('');
    function drawLineChart(svgId, rows, key, color) {{
      const svg = document.getElementById(svgId);
      const w = svg.clientWidth || 700, h = svg.clientHeight || 340;
      svg.setAttribute('viewBox', `0 0 ${{w}} ${{h}}`);
      const pad = {{ l: 54, r: 18, t: 22, b: 34 }};
      const values = rows.map(r => Number(r[key]));
      const min = Math.min(...values), max = Math.max(...values);
      const span = max - min || 1;
      const x = i => pad.l + (i / Math.max(rows.length - 1, 1)) * (w - pad.l - pad.r);
      const y = v => pad.t + (1 - (v - min) / span) * (h - pad.t - pad.b);
      const points = values.map((v, i) => `${{x(i)}},${{y(v)}}`).join(' ');
      const zeroY = y(Math.min(Math.max(0, min), max));
      svg.innerHTML = `
        <line x1="${{pad.l}}" y1="${{pad.t}}" x2="${{pad.l}}" y2="${{h-pad.b}}" stroke="#d8dee8"/>
        <line x1="${{pad.l}}" y1="${{h-pad.b}}" x2="${{w-pad.r}}" y2="${{h-pad.b}}" stroke="#d8dee8"/>
        <line x1="${{pad.l}}" y1="${{zeroY}}" x2="${{w-pad.r}}" y2="${{zeroY}}" stroke="#eef1f5"/>
        <text x="10" y="${{pad.t+4}}" fill="#667085" font-size="11">${{fmtMoney(max)}}</text>
        <text x="10" y="${{h-pad.b}}" fill="#667085" font-size="11">${{fmtMoney(min)}}</text>
        <polyline points="${{points}}" fill="none" stroke="${{color}}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>
      `;
    }}
    drawLineChart('equity-chart', report.equity_curve, 'equity', '#2563eb');
    drawLineChart('drawdown-chart', report.drawdown_curve, 'drawdown', '#c2413a');
    if (report.equity_curve.length) {{
      document.getElementById('curve-range').textContent = `${{report.equity_curve[0].timestamp}} to ${{report.equity_curve[report.equity_curve.length - 1].timestamp}}`;
    }}
    document.getElementById('trade-count').textContent = `${{report.trades.length}} closed trades`;
    document.getElementById('trades').innerHTML = report.trades.length ? `
      <table>
        <thead><tr><th>Entry</th><th>Exit</th><th>Shares</th><th>Entry Px</th><th>Exit Px</th><th>PnL</th><th>Return</th><th>Reason</th></tr></thead>
        <tbody>${{report.trades.map(t => `<tr>
          <td>${{t.entry_time}}</td><td>${{t.exit_time}}</td><td>${{t.shares}}</td>
          <td>${{fmtMoney(t.entry_price)}}</td><td>${{fmtMoney(t.exit_price)}}</td>
          <td class="${{t.pnl >= 0 ? 'positive' : 'negative'}}">${{fmtMoney(t.pnl)}}</td>
          <td class="${{t.return_percent >= 0 ? 'positive' : 'negative'}}">${{fmtPct(t.return_percent)}}</td>
          <td>${{t.exit_reason}}</td>
        </tr>`).join('')}}</tbody>
      </table>` : '<div class="empty">No closed trades in this report.</div>';
  </script>
</body>
</html>""".format(title=title, payload=payload)
