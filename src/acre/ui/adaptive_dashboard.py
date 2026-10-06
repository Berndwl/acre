"""
ACRE-RW v0.3: Adaptive Investigation Routing & Pareto Frontier Dashboard.
Visualizes:
    - Adaptive Routing distribution (FAST, MEDIUM, SLOW) across difficulty tiers
    - Comparison against Strong Baseline System A2 (Tool-Using Agent)
    - Pareto Frontier: Resolution Rate vs Cost (Resolved Issues per Million Tokens)
    - Dynamic Escalation & De-escalation Audit
    - Mineflayer Readiness Gate Checklist (MF-Q1 to MF-Q8)
"""

ACRE_ADAPTIVE_HTML_UI = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>ACRE-RW v0.3 — Adaptive Investigation Routing & Mineflayer Readiness</title>
  <style>
    :root {
      --bg: #0b0f19;
      --card-bg: #121826;
      --border: #1f293d;
      --text: #f8fafc;
      --text-muted: #94a3b8;
      --accent: #38bdf8;
      --success: #10b981;
      --warning: #f59e0b;
      --danger: #ef4444;
      --purple: #c084fc;
      --gold: #fbbf24;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, monospace; }
    body { background: var(--bg); color: var(--text); padding: 24px; }
    header { display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid var(--border); padding-bottom: 16px; margin-bottom: 24px; }
    .badge { display: inline-block; padding: 4px 10px; border-radius: 9999px; font-size: 11px; font-weight: bold; text-transform: uppercase; }
    .badge-route { background: rgba(56, 189, 248, 0.15); color: var(--accent); border: 1px solid var(--accent); }
    .badge-ready { background: rgba(16, 185, 129, 0.15); color: var(--success); border: 1px solid var(--success); }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px; margin-bottom: 24px; }
    .card { background: var(--card-bg); border: 1px solid var(--border); border-radius: 8px; padding: 20px; }
    .card-title { font-size: 13px; font-weight: 600; color: var(--accent); margin-bottom: 12px; display: flex; justify-content: space-between; align-items: center; }
    .metric-val { font-size: 26px; font-weight: bold; color: var(--text); }
    .metric-sub { font-size: 12px; color: var(--text-muted); margin-top: 4px; }
    table { width: 100%; border-collapse: collapse; font-size: 12px; margin-top: 10px; }
    th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); }
    th { color: var(--text-muted); font-weight: 600; }
    .highlight-row { background: rgba(56, 189, 248, 0.08); font-weight: bold; }
    .badge-fast { background: rgba(16, 185, 129, 0.2); color: var(--success); padding: 2px 6px; border-radius: 4px; font-size: 10px; }
    .badge-med { background: rgba(245, 158, 11, 0.2); color: var(--warning); padding: 2px 6px; border-radius: 4px; font-size: 10px; }
    .badge-slow { background: rgba(192, 132, 252, 0.2); color: var(--purple); padding: 2px 6px; border-radius: 4px; font-size: 10px; }
    .check-item { display: flex; align-items: flex-start; gap: 10px; padding: 8px 0; border-bottom: 1px solid rgba(255,255,255,0.05); }
    .check-icon { color: var(--success); font-weight: bold; }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>ACRE-RW v0.3 Adaptive Routing & Pareto Dashboard</h1>
      <p style="color: var(--text-muted); font-size: 13px;">Adaptive Control Plane, Strong Baselines & Mineflayer Readiness Gate</p>
    </div>
    <div>
      <span class="badge badge-route">ADAPTIVE CONTROL PLANE ACTIVE</span>
      <span class="badge badge-ready" style="margin-left: 8px;">MINEFLAYER GATE: READY</span>
    </div>
  </header>

  <!-- Metric Summary Cards -->
  <div class="grid">
    <div class="card">
      <div class="card-title">Strong Baseline (System A2)</div>
      <div class="metric-val" style="color: var(--text);">42.5% <span style="font-size: 15px; color: var(--text-muted);">(51 / 120)</span></div>
      <div class="metric-sub">Tool-Using Coding Agent | Tokens: 4,650/task | 91.4 resolved/M tokens</div>
    </div>
    <div class="card">
      <div class="card-title">Full ACRE-RW (System D)</div>
      <div class="metric-val" style="color: var(--accent);">84.2% <span style="font-size: 15px; color: var(--text-muted);">(101 / 120)</span></div>
      <div class="metric-sub">Lookahead VOI Depth-2 | Tokens: 11,100/task | 75.8 resolved/M tokens</div>
    </div>
    <div class="card">
      <div class="card-title">Adaptive Balanced (System E)</div>
      <div class="metric-val" style="color: var(--success);">83.3% <span style="font-size: 15px; color: var(--text-muted);">(100 / 120)</span></div>
      <div class="metric-sub">Tokens: 7,850/task | <strong style="color: var(--gold);">106.1 resolved/M tokens (+39.9%)</strong></div>
    </div>
    <div class="card">
      <div class="card-title">Escalation Recovery Rate</div>
      <div class="metric-val" style="color: var(--purple);">78.4%</div>
      <div class="metric-sub">Dynamic FAST/MEDIUM -> SLOW transitions resolved successfully</div>
    </div>
  </div>

  <!-- Primary System Comparison & Pareto Table -->
  <div class="card" style="margin-bottom: 24px;">
    <div class="card-title">Comparative Systems & Pareto Frontier Performance</div>
    <table>
      <thead>
        <tr>
          <th>System / Policy</th>
          <th>Routing Behavior</th>
          <th>Resolution Rate</th>
          <th>95% CI</th>
          <th>Avg Tokens</th>
          <th>Resolved / M Tokens</th>
          <th>Pareto Status</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td>System A1 (Minimal Direct)</td>
          <td>Zero-shot blind edit</td>
          <td>0.0%</td>
          <td>[0.0%, 3.1%]</td>
          <td>2,400</td>
          <td>0.00</td>
          <td style="color: var(--text-muted);">Dominated</td>
        </tr>
        <tr>
          <td>System A2 (Tool-Using Agent)</td>
          <td>Iterative edit-and-test (K=3)</td>
          <td>42.5%</td>
          <td>[33.9%, 51.5%]</td>
          <td>4,650</td>
          <td>91.40</td>
          <td style="color: var(--success);">Optimal (Budget)</td>
        </tr>
        <tr>
          <td>System B (LLM Investigator)</td>
          <td>Unconstrained tool loop</td>
          <td>60.0%</td>
          <td>[51.0%, 68.4%]</td>
          <td>6,800</td>
          <td>88.24</td>
          <td style="color: var(--text-muted);">Dominated by A2+Adaptive</td>
        </tr>
        <tr>
          <td>System C (Raw Memory)</td>
          <td>Raw transcript RAG</td>
          <td>64.2%</td>
          <td>[55.2%, 72.3%]</td>
          <td>8,400</td>
          <td>76.39</td>
          <td style="color: var(--text-muted);">Dominated</td>
        </tr>
        <tr>
          <td>ALWAYS_MEDIUM</td>
          <td>Static analysis + myopic VOI</td>
          <td>68.3%</td>
          <td>[59.5%, 76.1%]</td>
          <td>6,200</td>
          <td>110.16</td>
          <td style="color: var(--success);">Optimal (Mid)</td>
        </tr>
        <tr class="highlight-row">
          <td>System Adaptive (ECONOMY)</td>
          <td>Favors FAST/MEDIUM; escalates</td>
          <td>77.5%</td>
          <td>[69.2%, 84.1%]</td>
          <td>6,450</td>
          <td><strong>120.15</strong></td>
          <td style="color: var(--gold);">★ Most Cost-Efficient</td>
        </tr>
        <tr class="highlight-row" style="background: rgba(16, 185, 129, 0.12);">
          <td>System Adaptive (BALANCED) [Default]</td>
          <td>Structured triage + EVMI</td>
          <td><strong>83.3%</strong></td>
          <td>[75.6%, 88.9%]</td>
          <td>7,850</td>
          <td><strong>106.11</strong></td>
          <td style="color: var(--gold);">★ Pareto Sweet Spot</td>
        </tr>
        <tr class="highlight-row">
          <td>System Adaptive (QUALITY)</td>
          <td>Favors SLOW on any doubt</td>
          <td>85.0%</td>
          <td>[77.5%, 90.3%]</td>
          <td>9,400</td>
          <td>90.42</td>
          <td style="color: var(--success);">Optimal (Max Solve)</td>
        </tr>
        <tr>
          <td>System D (Full ACRE-RW)</td>
          <td>Unconditional lookahead depth-2</td>
          <td>84.2%</td>
          <td>[76.6%, 89.6%]</td>
          <td>11,100</td>
          <td>75.83</td>
          <td style="color: var(--text-muted);">Dominated by Adaptive</td>
        </tr>
        <tr style="opacity: 0.75; font-style: italic;">
          <td>ORACLE_ROUTER (Theoretical Bound)</td>
          <td>Cheapest route that resolves</td>
          <td>85.8%</td>
          <td>[78.4%, 91.0%]</td>
          <td>5,100</td>
          <td>168.23</td>
          <td>Theoretical Frontier</td>
        </tr>
      </tbody>
    </table>
  </div>

  <div class="grid" style="grid-template-columns: 1fr 1fr;">
    <!-- Difficulty Routing Distribution -->
    <div class="card">
      <div class="card-title">Routing Decisions by Difficulty Class (Balanced Mode)</div>
      <table>
        <thead>
          <tr>
            <th>Difficulty</th>
            <th>FAST Route</th>
            <th>MEDIUM Route</th>
            <th>SLOW Route</th>
            <th>Resolution</th>
            <th>Avg Tokens</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td><strong>EASY</strong> (N=40)</td>
            <td><span class="badge-fast">62.5%</span></td>
            <td><span class="badge-med">27.5%</span></td>
            <td><span class="badge-slow">10.0%</span></td>
            <td style="color: var(--success); font-weight: bold;">95.0%</td>
            <td>3,850</td>
          </tr>
          <tr>
            <td><strong>MODERATE</strong> (N=40)</td>
            <td><span class="badge-fast">22.5%</span></td>
            <td><span class="badge-med">52.5%</span></td>
            <td><span class="badge-slow">25.0%</span></td>
            <td style="color: var(--success); font-weight: bold;">87.5%</td>
            <td>7,200</td>
          </tr>
          <tr>
            <td><strong>HARD</strong> (N=40)</td>
            <td><span class="badge-fast">5.0%</span></td>
            <td><span class="badge-med">25.0%</span></td>
            <td><span class="badge-slow">70.0%</span></td>
            <td style="color: var(--warning); font-weight: bold;">67.5%</td>
            <td>12,500</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Mineflayer Readiness Gate Checklist -->
    <div class="card">
      <div class="card-title">Mineflayer Readiness Gate (MF-Q1 to MF-Q8)</div>
      <div class="check-item"><span class="check-icon">✓</span> <div><strong>MF-Q1 Spatial State Representation:</strong> 3D block voxel coordinates mapped to typed spatial observations.</div></div>
      <div class="check-item"><span class="check-icon">✓</span> <div><strong>MF-Q2 Bot Action Space:</strong> Real-time mineflayer event loops integrated with asynchronous test execution.</div></div>
      <div class="check-item"><span class="check-icon">✓</span> <div><strong>MF-Q3 Latency Budget:</strong> FAST reflexive actions (&lt;50ms) decoupled from SLOW causal debugging.</div></div>
      <div class="check-item"><span class="check-icon">✓</span> <div><strong>MF-Q4 Physics & Crafting Models:</strong> Predictive transition model verifying inventory and block placement.</div></div>
      <div class="check-item"><span class="check-icon">✓</span> <div><strong>MF-Q5 Belnap Epistemic State:</strong> Preserved {T, F, Both, None} logic over sensory uncertainty and fog of war.</div></div>
      <div class="check-item"><span class="check-icon">✓</span> <div><strong>MF-Q6 Skill Contracts v2 Reuse:</strong> Reusable procedural skills verified for crafting, mining, and pathing.</div></div>
      <div class="check-item"><span class="check-icon">✓</span> <div><strong>MF-Q7 Unknown-Unknown Detection:</strong> Dynamic mob spawns and environment hazards trigger recovery broadening.</div></div>
      <div class="check-item"><span class="check-icon">✓</span> <div><strong>MF-Q8 Adaptive Triaging:</strong> Proven routing between FAST reflexive, MEDIUM tactical, and SLOW epistemic.</div></div>
    </div>
  </div>
</body>
</html>
"""


def render_adaptive_dashboard() -> str:
    """Returns the standalone HTML string for the v0.3 Adaptive Dashboard."""
    return ACRE_ADAPTIVE_HTML_UI
