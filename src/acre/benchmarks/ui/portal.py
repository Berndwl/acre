"""
ACRE Benchmark Lab: Browser Portal UI.
Light-theme research laboratory interface for cross-domain evaluation of ACRE across 11 environments.
Provides interactive step controls, epistemic inspector, timeline, agent comparison with decision divergence,
batch evaluation (1, 10, 100 seeds with 95% CI), failure explorer, and quarantined ground truth reveal.
"""

ACRE_BENCHMARK_LAB_HTML_UI = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>ACRE Benchmark Lab | Cross-Domain Evaluation Portal</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600;700&family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
  <style>
    :root {
      --bg: #f8fafc;
      --card-bg: #ffffff;
      --border: #e2e8f0;
      --border-focus: #94a3b8;
      --text: #0f172a;
      --text-muted: #64748b;
      --primary: #2563eb;
      --primary-light: #eff6ff;
      --primary-border: #bfdbfe;
      --success: #16a34a;
      --success-bg: #f0fdf4;
      --warning: #d97706;
      --warning-bg: #fffbeb;
      --danger: #dc2626;
      --danger-bg: #fef2f2;
      --purple: #7c3aed;
      --purple-bg: #f5f3ff;
      --mono: 'JetBrains Mono', monospace;
      --sans: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    }

    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      background-color: var(--bg);
      color: var(--text);
      font-family: var(--sans);
      font-size: 14px;
      line-height: 1.5;
    }

    /* Top Navigation */
    header {
      background: var(--card-bg);
      border-bottom: 1px solid var(--border);
      padding: 12px 28px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      position: sticky;
      top: 0;
      z-index: 100;
    }
    .header-left {
      display: flex;
      align-items: center;
      gap: 16px;
    }
    .logo-badge {
      background: var(--primary);
      color: white;
      font-family: var(--mono);
      font-weight: 700;
      font-size: 13px;
      padding: 4px 8px;
      border-radius: 4px;
      letter-spacing: 0.5px;
    }
    .title-group h1 {
      font-size: 16px;
      font-weight: 600;
      color: var(--text);
    }
    .title-group p {
      font-size: 12px;
      color: var(--text-muted);
    }
    nav {
      display: flex;
      gap: 8px;
    }
    nav a {
      text-decoration: none;
      font-size: 12px;
      font-weight: 500;
      color: var(--text-muted);
      padding: 6px 12px;
      border-radius: 6px;
      border: 1px solid transparent;
      transition: all 0.15s ease;
    }
    nav a:hover {
      background: #f1f5f9;
      color: var(--text);
    }
    nav a.active {
      background: var(--primary-light);
      color: var(--primary);
      border-color: var(--primary-border);
      font-weight: 600;
    }

    /* Main Container */
    main {
      max-width: 1440px;
      margin: 0 auto;
      padding: 24px;
      display: flex;
      flex-direction: column;
      gap: 24px;
    }

    /* Top Section Tabs & Filter */
    .filter-bar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      background: var(--card-bg);
      padding: 12px 16px;
      border-radius: 8px;
      border: 1px solid var(--border);
    }
    .category-chips {
      display: flex;
      gap: 6px;
      flex-wrap: wrap;
    }
    .chip {
      background: #f1f5f9;
      color: var(--text-muted);
      font-size: 12px;
      font-weight: 500;
      padding: 4px 10px;
      border-radius: 14px;
      cursor: pointer;
      border: 1px solid transparent;
      transition: all 0.15s;
    }
    .chip:hover {
      background: #e2e8f0;
      color: var(--text);
    }
    .chip.active {
      background: var(--text);
      color: white;
    }
    .view-mode-toggle {
      display: flex;
      gap: 4px;
      background: #f1f5f9;
      padding: 2px;
      border-radius: 6px;
    }
    .toggle-btn {
      font-size: 12px;
      padding: 4px 10px;
      border-radius: 4px;
      border: none;
      background: transparent;
      cursor: pointer;
      color: var(--text-muted);
      font-weight: 500;
    }
    .toggle-btn.active {
      background: white;
      color: var(--text);
      box-shadow: 0 1px 2px rgba(0,0,0,0.05);
      font-weight: 600;
    }

    /* Grid Layouts */
    .benchmarks-grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(330px, 1fr));
      gap: 16px;
    }
    .benchmark-card {
      background: var(--card-bg);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 16px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      transition: all 0.2s ease;
      cursor: pointer;
    }
    .benchmark-card:hover {
      border-color: var(--border-focus);
      box-shadow: 0 4px 12px rgba(0,0,0,0.04);
      transform: translateY(-1px);
    }
    .benchmark-card.selected {
      border-color: var(--primary);
      box-shadow: 0 0 0 2px var(--primary-border);
    }
    .card-header {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      margin-bottom: 8px;
    }
    .card-title {
      font-size: 15px;
      font-weight: 600;
      color: var(--text);
    }
    .card-id {
      font-family: var(--mono);
      font-size: 11px;
      color: var(--text-muted);
      background: #f1f5f9;
      padding: 2px 6px;
      border-radius: 4px;
    }
    .card-desc {
      font-size: 13px;
      color: var(--text-muted);
      margin-bottom: 12px;
      min-height: 40px;
    }
    .caps-badges {
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
      margin-bottom: 14px;
    }
    .cap-badge {
      font-family: var(--mono);
      font-size: 10px;
      font-weight: 600;
      padding: 2px 6px;
      border-radius: 4px;
      background: #f1f5f9;
      color: #475569;
    }
    .cap-badge.active {
      background: var(--primary-light);
      color: var(--primary);
      border: 1px solid var(--primary-border);
    }
    .card-footer {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding-top: 10px;
      border-top: 1px solid #f1f5f9;
    }
    .category-tag {
      font-size: 11px;
      font-weight: 500;
      color: var(--text-muted);
    }
    .btn-select {
      font-size: 12px;
      font-weight: 600;
      color: var(--primary);
      background: transparent;
      border: 1px solid var(--primary-border);
      padding: 4px 10px;
      border-radius: 4px;
      cursor: pointer;
    }
    .btn-select:hover {
      background: var(--primary-light);
    }

    /* Capability Matrix Table */
    .matrix-container {
      background: var(--card-bg);
      border: 1px solid var(--border);
      border-radius: 8px;
      overflow-x: auto;
      padding: 16px;
    }
    .matrix-table {
      width: 100%;
      border-collapse: collapse;
      font-size: 13px;
    }
    .matrix-table th, .matrix-table td {
      padding: 8px 12px;
      text-align: left;
      border-bottom: 1px solid var(--border);
    }
    .matrix-table th {
      font-weight: 600;
      color: var(--text-muted);
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      background: #f8fafc;
    }
    .check-yes {
      color: var(--success);
      font-weight: bold;
      font-family: var(--mono);
    }
    .check-no {
      color: #cbd5e1;
      font-family: var(--mono);
    }

    /* Live Workbench Layout */
    .workbench-section {
      background: var(--card-bg);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 20px;
      display: flex;
      flex-direction: column;
      gap: 16px;
    }
    .workbench-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 1px solid var(--border);
      padding-bottom: 12px;
    }
    .controls-bar {
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      align-items: center;
      background: #f8fafc;
      padding: 10px 14px;
      border-radius: 6px;
      border: 1px solid var(--border);
    }
    .control-group {
      display: flex;
      align-items: center;
      gap: 6px;
    }
    .control-label {
      font-size: 12px;
      font-weight: 500;
      color: var(--text-muted);
    }
    select, input[type="number"], input[type="text"] {
      font-family: var(--sans);
      font-size: 13px;
      padding: 5px 8px;
      border-radius: 4px;
      border: 1px solid var(--border);
      background: white;
      color: var(--text);
      outline: none;
    }
    select:focus, input:focus {
      border-color: var(--primary);
    }
    .btn {
      font-family: var(--sans);
      font-size: 13px;
      font-weight: 600;
      padding: 6px 14px;
      border-radius: 5px;
      border: 1px solid transparent;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      transition: all 0.15s ease;
    }
    .btn-primary {
      background: var(--primary);
      color: white;
    }
    .btn-primary:hover {
      background: #1d4ed8;
    }
    .btn-secondary {
      background: white;
      border-color: var(--border);
      color: var(--text);
    }
    .btn-secondary:hover {
      background: #f1f5f9;
    }
    .btn-danger {
      background: var(--danger-bg);
      border-color: #fecaca;
      color: var(--danger);
    }
    .btn-danger:hover {
      background: #fee2e2;
    }

    /* Workbench Main Split */
    .workbench-split {
      display: grid;
      grid-template-columns: 1fr 1.2fr;
      gap: 16px;
    }
    @media (max-width: 1080px) {
      .workbench-split {
        grid-template-columns: 1fr;
      }
    }

    /* Epistemic Inspector */
    .inspector-panel {
      background: #fafafa;
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 16px;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .inspector-title {
      font-size: 13px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      color: #334155;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    .route-badge {
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 700;
      padding: 2px 6px;
      border-radius: 4px;
    }
    .route-FAST { background: #dcfce7; color: #15803d; border: 1px solid #bbf7d0; }
    .route-MEDIUM { background: #dbeafe; color: #1d4ed8; border: 1px solid #bfdbfe; }
    .route-SLOW { background: #f3e8ff; color: #7e22ce; border: 1px solid #e9d5ff; }

    .epistemic-row {
      display: flex;
      flex-direction: column;
      gap: 4px;
      background: white;
      border: 1px solid var(--border);
      border-radius: 4px;
      padding: 8px 10px;
    }
    .epistemic-label {
      font-family: var(--mono);
      font-size: 10px;
      font-weight: 700;
      color: var(--text-muted);
      text-transform: uppercase;
    }
    .epistemic-content {
      font-size: 13px;
      color: var(--text);
    }
    .epistemic-pill-list {
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
      margin-top: 2px;
    }
    .epistemic-pill {
      font-family: var(--mono);
      font-size: 11px;
      padding: 2px 6px;
      background: #f1f5f9;
      border-radius: 3px;
      color: #334155;
    }

    /* Timeline & Trace Panel */
    .timeline-panel {
      background: white;
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 16px;
      display: flex;
      flex-direction: column;
      gap: 10px;
      max-height: 580px;
      overflow-y: auto;
    }
    .timeline-item {
      display: flex;
      gap: 10px;
      font-size: 12px;
      border-left: 2px solid var(--border);
      padding-left: 10px;
      position: relative;
    }
    .timeline-item::before {
      content: '';
      position: absolute;
      left: -5px;
      top: 4px;
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: #94a3b8;
    }
    .event-badge {
      font-family: var(--mono);
      font-size: 10px;
      font-weight: 700;
      padding: 2px 5px;
      border-radius: 3px;
      text-transform: uppercase;
    }
    .ev-OBSERVATION { background: #e0f2fe; color: #0369a1; }
    .ev-HYPOTHESIS { background: #fef3c7; color: #92400e; }
    .ev-PREDICTION { background: #e0e7ff; color: #4338ca; }
    .ev-ACTION { background: #f1f5f9; color: #334155; }
    .ev-RESULT { background: #dcfce7; color: #166534; }
    .ev-MODEL_MISMATCH { background: #fee2e2; color: #b91c1c; }
    .ev-UNKNOWN_UNKNOWN { background: #fae8ff; color: #86198f; font-weight: 800; }
    .ev-SKILL { background: #ccfbf1; color: #0f766e; }
    .ev-ROUTING { background: #ede9fe; color: #6d28d9; }

    /* Scientific Metrics Bar */
    .metrics-summary-bar {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
      gap: 12px;
      background: white;
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 12px;
    }
    .metric-box {
      display: flex;
      flex-direction: column;
    }
    .metric-title {
      font-size: 11px;
      font-weight: 600;
      color: var(--text-muted);
      text-transform: uppercase;
      letter-spacing: 0.5px;
    }
    .metric-value {
      font-family: var(--mono);
      font-size: 18px;
      font-weight: 700;
      color: var(--text);
    }

    /* Batch & Comparison Panels */
    .sub-tabs {
      display: flex;
      gap: 8px;
      border-bottom: 1px solid var(--border);
      padding-bottom: 8px;
    }
    .sub-tab-btn {
      font-size: 13px;
      font-weight: 600;
      color: var(--text-muted);
      background: transparent;
      border: none;
      cursor: pointer;
      padding: 4px 8px;
      border-radius: 4px;
    }
    .sub-tab-btn.active {
      color: var(--primary);
      background: var(--primary-light);
    }
    .tab-content {
      display: none;
      flex-direction: column;
      gap: 12px;
    }
    .tab-content.active {
      display: flex;
    }

    /* Quarantined Ground Truth Box */
    .quarantined-box {
      border: 1px dashed var(--danger);
      background: var(--danger-bg);
      border-radius: 6px;
      padding: 12px;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .quarantine-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      color: var(--danger);
      font-weight: 700;
      font-size: 12px;
    }
    .ground-truth-content {
      font-family: var(--mono);
      font-size: 12px;
      background: white;
      padding: 10px;
      border-radius: 4px;
      border: 1px solid #fecaca;
      white-space: pre-wrap;
    }
  </style>
</head>
<body>

  <!-- Top Header Navigation -->
  <header>
    <div class="header-left">
      <span class="logo-badge">ACRE LAB</span>
      <div class="title-group">
        <h1>Benchmark Lab</h1>
        <p>Cross-Domain Generic Evaluation & Epistemic Falsification Portal</p>
      </div>
    </div>
    <nav>
      <a href="/acre">Epistemic Core</a>
      <a href="/acre/arena">Benchmark Arena</a>
      <a href="/acre/validation">External Validation</a>
      <a href="/acre/investigator">Software Investigator</a>
      <a href="/acre/benchmarks" class="active">Benchmark Lab</a>
      <a href="/acre/benchmarks/parity">Parity Inspector</a>
      <a href="/acre/benchmarks/mineflayer">Mineflayer Benchmark</a>
    </nav>
  </header>

  <main>

    <!-- Filter & View Controls -->
    <div class="filter-bar">
      <div class="category-chips" id="categoryChips">
        <span class="chip active" onclick="filterCategory('ALL')">All (11)</span>
        <span class="chip" onclick="filterCategory('DISCOVERY')">Discovery</span>
        <span class="chip" onclick="filterCategory('DIAGNOSIS')">Diagnosis</span>
        <span class="chip" onclick="filterCategory('MEMORY')">Memory</span>
        <span class="chip" onclick="filterCategory('SKILLS')">Skills</span>
        <span class="chip" onclick="filterCategory('GENERALIZATION')">Generalization</span>
        <span class="chip" onclick="filterCategory('ROBUSTNESS')">Robustness</span>
        <span class="chip" onclick="filterCategory('ROUTING')">Routing</span>
      </div>
      <div class="view-mode-toggle">
        <button class="toggle-btn active" id="btnViewCards" onclick="setViewMode('cards')">Cards</button>
        <button class="toggle-btn" id="btnViewMatrix" onclick="setViewMode('matrix')">Capability Matrix</button>
      </div>
    </div>

    <!-- 11 Benchmarks Cards Grid -->
    <section class="benchmarks-grid" id="benchmarksGrid"></section>

    <!-- Dynamic Capability Matrix View (Initially Hidden) -->
    <section class="matrix-container" id="matrixView" style="display: none;">
      <h2 style="font-size: 15px; margin-bottom: 12px; font-weight: 600;">Cross-Domain Capability Matrix</h2>
      <table class="matrix-table" id="capabilityMatrixTable">
        <thead>
          <tr>
            <th>Environment</th>
            <th>Category</th>
            <th>VOI</th>
            <th>Memory</th>
            <th>Skills</th>
            <th>Mismatch</th>
            <th>Unknown-Unknown</th>
            <th>Routing</th>
            <th>Modes</th>
          </tr>
        </thead>
        <tbody id="matrixTableBody"></tbody>
      </table>
    </section>

    <!-- Interactive Benchmark Workbench -->
    <section class="workbench-section" id="workbenchSection">
      <div class="workbench-header">
        <div>
          <h2 style="font-size: 16px; font-weight: 700;" id="activeBenchmarkName">Unknown Machine</h2>
          <p style="font-size: 12px; color: var(--text-muted);" id="activeBenchmarkDesc">Discovery of hidden functional mechanics, stateful toggles, and causal sequences.</p>
        </div>
        <div>
          <span class="cap-badge active" id="activeBenchmarkId">unknown_machine</span>
        </div>
      </div>

      <!-- Execution Controls Bar -->
      <div class="controls-bar">
        <div class="control-group">
          <span class="control-label">Agent:</span>
          <select id="agentSelect">
            <option value="Adaptive ACRE">Adaptive ACRE</option>
            <option value="ACRE + Skills">ACRE + Skills</option>
            <option value="ACRE Persistent">ACRE Persistent</option>
            <option value="ACRE Fresh">ACRE Fresh</option>
            <option value="Qwen Only">Qwen Only</option>
            <option value="Qwen + Raw Memory">Qwen + Raw Memory</option>
            <option value="Random">Random</option>
            <option value="Oracle">Oracle (Upper Bound)</option>
          </select>
        </div>

        <div class="control-group">
          <span class="control-label">Mode:</span>
          <select id="modeSelect">
            <option value="SEMANTIC">SEMANTIC (Domain Names)</option>
            <option value="ANONYMOUS">ANONYMOUS (entity_17 / op_04)</option>
            <option value="REMAPPED">REMAPPED (Isomorphic Shift)</option>
          </select>
        </div>

        <div class="control-group">
          <span class="control-label">Seed:</span>
          <input type="number" id="seedInput" value="42" style="width: 70px;">
        </div>

        <div class="control-group" style="margin-left: auto; gap: 8px;">
          <button class="btn btn-primary" id="btnStep" onclick="stepSession()">Step</button>
          <button class="btn btn-secondary" id="btnRun" onclick="runSession()">Run to End</button>
          <button class="btn btn-secondary" id="btnReset" onclick="resetSession()">Reset</button>
        </div>
      </div>

      <!-- Metrics Bar -->
      <div class="metrics-summary-bar">
        <div class="metric-box">
          <span class="metric-title">Score</span>
          <span class="metric-value" id="valScore">0.00</span>
        </div>
        <div class="metric-box">
          <span class="metric-title">Steps</span>
          <span class="metric-value" id="valSteps">0 / 25</span>
        </div>
        <div class="metric-box">
          <span class="metric-title">Success</span>
          <span class="metric-value" id="valSuccess">-</span>
        </div>
        <div class="metric-box">
          <span class="metric-title">Route</span>
          <span class="metric-value" id="valRoute">-</span>
        </div>
        <div class="metric-box">
          <span class="metric-title">Total Tokens</span>
          <span class="metric-value" id="valTokens">0</span>
        </div>
        <div class="metric-box">
          <span class="metric-title">Mismatches</span>
          <span class="metric-value" id="valMismatches">0</span>
        </div>
      </div>

      <!-- Split View: Epistemic Inspector vs Timeline -->
      <div class="workbench-split">

        <!-- Epistemic Inspector -->
        <div class="inspector-panel">
          <div class="inspector-title">
            <span>Epistemic State Inspector</span>
            <span class="route-badge route-MEDIUM" id="badgeRoute">MEDIUM PATH</span>
          </div>

          <div class="epistemic-row">
            <span class="epistemic-label">Goal</span>
            <div class="epistemic-content" id="inspGoal">Discover hidden causal DAG and target energy state</div>
          </div>

          <div class="epistemic-row">
            <span class="epistemic-label">What I Know (Confirmed Evidence)</span>
            <div class="epistemic-content epistemic-pill-list" id="inspKnow">
              <span class="epistemic-pill">None yet</span>
            </div>
          </div>

          <div class="epistemic-row">
            <span class="epistemic-label">What I Suspect (Hypotheses)</span>
            <div class="epistemic-content epistemic-pill-list" id="inspSuspect">
              <span class="epistemic-pill">h_sequence_activation [p=0.45]</span>
            </div>
          </div>

          <div class="epistemic-row">
            <span class="epistemic-label">What I Do Not Know (Uncertain Variables)</span>
            <div class="epistemic-content epistemic-pill-list" id="inspUnknown">
              <span class="epistemic-pill">all transition weights</span>
            </div>
          </div>

          <div class="epistemic-row">
            <span class="epistemic-label">Conflicts / Mismatches</span>
            <div class="epistemic-content" id="inspConflicts">None detected</div>
          </div>

          <div class="epistemic-row">
            <span class="epistemic-label">Next Action & Justification</span>
            <div class="epistemic-content" id="inspNextAction">
              <strong>None selected</strong> <br>
              <small style="color: var(--text-muted);" id="inspWhy">Awaiting step command</small>
            </div>
          </div>

          <div class="epistemic-row">
            <span class="epistemic-label">Skills & Contracts Reused</span>
            <div class="epistemic-content epistemic-pill-list" id="inspSkills">
              <span class="epistemic-pill">None</span>
            </div>
          </div>
        </div>

        <!-- Timeline Log -->
        <div class="timeline-panel" id="timelineLog">
          <div style="font-size: 11px; font-weight: 700; color: var(--text-muted); text-transform: uppercase; margin-bottom: 8px;">
            Execution Timeline (11 Event Types)
          </div>
          <div class="timeline-item">
            <span class="event-badge ev-GOAL">GOAL</span>
            <div><strong>Episode Initialized:</strong> Awaiting first exploratory action.</div>
          </div>
        </div>

      </div>

      <!-- Advanced Sub-Tabs: Batch Evaluation & Developer Quarantine -->
      <div style="margin-top: 16px;">
        <div class="sub-tabs">
          <button class="sub-tab-btn active" onclick="switchSubTab('batchTab')">Batch Evaluation (95% CI)</button>
          <button class="sub-tab-btn" onclick="switchSubTab('compareTab')">Agent Comparison & Divergence</button>
          <button class="sub-tab-btn" onclick="switchSubTab('quarantineTab')">Quarantined Ground Truth</button>
        </div>

        <!-- Batch Evaluation Panel -->
        <div class="tab-content active" id="batchTab" style="padding-top: 12px;">
          <div style="display: flex; gap: 12px; align-items: center;">
            <span class="control-label">Seeds Count:</span>
            <select id="batchSeedsCount">
              <option value="1">1 Seed (Quick Sanity)</option>
              <option value="10" selected>10 Seeds (Statistical Mean)</option>
              <option value="100">100 Seeds (Full Benchmark Gate)</option>
            </select>
            <button class="btn btn-primary" onclick="runBatchEval()">Run Batch Evaluation</button>
          </div>
          <div id="batchResultsContainer" style="margin-top: 8px; font-family: var(--mono); font-size: 12px;"></div>
        </div>

        <!-- Compare Panel -->
        <div class="tab-content" id="compareTab" style="padding-top: 12px;">
          <div style="display: flex; gap: 12px; align-items: center;">
            <span class="control-label">Agent A:</span>
            <select id="compareAgentA">
              <option value="Adaptive ACRE">Adaptive ACRE</option>
              <option value="ACRE Fresh">ACRE Fresh</option>
            </select>
            <span class="control-label">Agent B:</span>
            <select id="compareAgentB">
              <option value="Qwen Only">Qwen Only</option>
              <option value="Random">Random</option>
            </select>
            <button class="btn btn-primary" onclick="runComparison()">Run Comparison</button>
          </div>
          <div id="comparisonResultsContainer" style="margin-top: 8px; font-family: var(--mono); font-size: 12px;"></div>
        </div>

        <!-- Quarantined Ground Truth Panel -->
        <div class="tab-content" id="quarantineTab" style="padding-top: 12px;">
          <div class="quarantined-box">
            <div class="quarantine-header">
              <span>DEVELOPER-ONLY QUARANTINED STATE</span>
              <button class="btn btn-danger" style="font-size: 11px; padding: 3px 8px;" onclick="revealGroundTruth()">
                Reveal Hidden Ground Truth
              </button>
            </div>
            <p style="font-size: 12px; color: #7f1d1d;">
              Warning: Ground truth inspection is strictly isolated for scientific audit.
              This state is never visible to or ingested by any evaluating agent.
            </p>
            <div class="ground-truth-content" id="groundTruthDisplay">
              Ground truth hidden behind confirmation quarantine.
            </div>
          </div>
        </div>

      </div>

    </section>

  </main>

  <script>
    let activeBenchmarkId = "unknown_machine";
    let activeSessionId = null;
    let allBenchmarks = [];

    async function init() {
      await loadBenchmarks();
      await loadCapabilityMatrix();
      await createNewSession();
    }

    async function loadBenchmarks() {
      try {
        const res = await fetch("/api/benchmarks");
        const data = await res.json();
        allBenchmarks = data.benchmarks || [];
        renderCards(allBenchmarks);
      } catch (e) {
        console.error("Error loading benchmarks", e);
      }
    }

    function renderCards(benchmarks) {
      const container = document.getElementById("benchmarksGrid");
      container.innerHTML = "";

      benchmarks.forEach(b => {
        const card = document.createElement("div");
        card.className = `benchmark-card ${b.id === activeBenchmarkId ? 'selected' : ''}`;
        card.onclick = () => selectBenchmark(b.id);

        const caps = b.capabilities_tested || {};
        let capBadges = "";
        if (caps.voi) capBadges += `<span class="cap-badge active">VOI</span>`;
        if (caps.memory) capBadges += `<span class="cap-badge active">MEMORY</span>`;
        if (caps.skills) capBadges += `<span class="cap-badge active">SKILLS</span>`;
        if (caps.mismatch) capBadges += `<span class="cap-badge active">MISMATCH</span>`;
        if (caps.unknown_unknown) capBadges += `<span class="cap-badge active">UNKNOWN-UNKNOWN</span>`;
        if (caps.routing) capBadges += `<span class="cap-badge active">ROUTING</span>`;

        card.innerHTML = `
          <div>
            <div class="card-header">
              <span class="card-title">${b.name}</span>
              <span class="card-id">${b.id}</span>
            </div>
            <p class="card-desc">${b.description}</p>
            <div class="caps-badges">${capBadges}</div>
          </div>
          <div class="card-footer">
            <span class="category-tag">${(b.categories || []).join(", ")}</span>
            <button class="btn-select">Launch Lab</button>
          </div>
        `;
        container.appendChild(card);
      });
    }

    async function loadCapabilityMatrix() {
      try {
        const res = await fetch("/api/benchmarks/matrix");
        const data = await res.json();
        const tbody = document.getElementById("matrixTableBody");
        tbody.innerHTML = "";

        (data.matrix || []).forEach(row => {
          const tr = document.createElement("tr");
          tr.innerHTML = `
            <td><strong>${row.name}</strong> <small style="color:var(--text-muted)">(${row.id})</small></td>
            <td><span class="category-tag">${(row.categories || []).join(", ")}</span></td>
            <td><span class="${row.voi ? 'check-yes' : 'check-no'}">${row.voi ? 'YES' : '-'}</span></td>
            <td><span class="${row.memory ? 'check-yes' : 'check-no'}">${row.memory ? 'YES' : '-'}</span></td>
            <td><span class="${row.skills ? 'check-yes' : 'check-no'}">${row.skills ? 'YES' : '-'}</span></td>
            <td><span class="${row.mismatch ? 'check-yes' : 'check-no'}">${row.mismatch ? 'YES' : '-'}</span></td>
            <td><span class="${row.unknown_unknown ? 'check-yes' : 'check-no'}">${row.unknown_unknown ? 'YES' : '-'}</span></td>
            <td><span class="${row.routing ? 'check-yes' : 'check-no'}">${row.routing ? 'YES' : '-'}</span></td>
            <td><small>${row.supports_semantic ? 'Sem' : ''} ${row.supports_anonymous ? 'Anon' : ''} ${row.supports_remapped ? 'Remap' : ''}</small></td>
          `;
          tbody.appendChild(tr);
        });
      } catch (e) {
        console.error("Error loading capability matrix", e);
      }
    }

    function filterCategory(cat) {
      document.querySelectorAll(".chip").forEach(c => c.classList.remove("active"));
      event.target.classList.add("active");

      if (cat === "ALL") {
        renderCards(allBenchmarks);
      } else {
        const filtered = allBenchmarks.filter(b => (b.categories || []).includes(cat));
        renderCards(filtered);
      }
    }

    function setViewMode(mode) {
      document.getElementById("btnViewCards").classList.toggle("active", mode === "cards");
      document.getElementById("btnViewMatrix").classList.toggle("active", mode === "matrix");
      document.getElementById("benchmarksGrid").style.display = mode === "cards" ? "grid" : "none";
      document.getElementById("matrixView").style.display = mode === "matrix" ? "block" : "none";
    }

    async function selectBenchmark(id) {
      activeBenchmarkId = id;
      const b = allBenchmarks.find(x => x.id === id);
      if (b) {
        document.getElementById("activeBenchmarkName").innerText = b.name;
        document.getElementById("activeBenchmarkDesc").innerText = b.description;
        document.getElementById("activeBenchmarkId").innerText = b.id;
      }
      renderCards(allBenchmarks);
      await createNewSession();
    }

    async function createNewSession() {
      const agent = document.getElementById("agentSelect").value;
      const mode = document.getElementById("modeSelect").value;
      const seed = parseInt(document.getElementById("seedInput").value || 42);

      try {
        const res = await fetch(`/api/benchmarks/${activeBenchmarkId}/sessions`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            agent_name: agent,
            mode: mode,
            seed: seed
          })
        });
        const data = await res.json();
        activeSessionId = data.session_id;

        // Reset UI indicators
        document.getElementById("valScore").innerText = "0.00";
        document.getElementById("valSteps").innerText = "0 / 25";
        document.getElementById("valSuccess").innerText = "-";
        document.getElementById("valRoute").innerText = "-";
        document.getElementById("valTokens").innerText = "0";
        document.getElementById("valMismatches").innerText = "0";

        const log = document.getElementById("timelineLog");
        log.innerHTML = `
          <div style="font-size: 11px; font-weight: 700; color: var(--text-muted); text-transform: uppercase; margin-bottom: 8px;">
            Execution Timeline (11 Event Types)
          </div>
          <div class="timeline-item">
            <span class="event-badge ev-GOAL">GOAL</span>
            <div><strong>Session Started:</strong> [${agent}] initialized on seed ${seed}.</div>
          </div>
        `;

        document.getElementById("groundTruthDisplay").innerText = "Ground truth hidden behind confirmation quarantine.";
      } catch (e) {
        console.error("Error creating session", e);
      }
    }

    async function stepSession() {
      if (!activeSessionId) return;
      try {
        const res = await fetch(`/api/benchmarks/sessions/${activeSessionId}/step`, {
          method: "POST"
        });
        const data = await res.json();
        updateUIWithStep(data);
      } catch (e) {
        console.error("Error stepping session", e);
      }
    }

    async function runSession() {
      if (!activeSessionId) return;
      try {
        const res = await fetch(`/api/benchmarks/sessions/${activeSessionId}/run?max_steps=25`, {
          method: "POST"
        });
        const data = await res.json();
        // Refresh metrics and inspector
        const metricsRes = await fetch(`/api/benchmarks/sessions/${activeSessionId}/metrics`);
        const metricsData = await metricsRes.json();
        const eventsRes = await fetch(`/api/benchmarks/sessions/${activeSessionId}/events`);
        const eventsData = await eventsRes.json();

        document.getElementById("valScore").innerText = Number(metricsData.score).toFixed(2);
        document.getElementById("valSteps").innerText = `${metricsData.step_count} / 25`;
        document.getElementById("valSuccess").innerText = metricsData.success ? "YES (Pass)" : "NO";
        document.getElementById("valTokens").innerText = (metricsData.metrics?.total_tokens || 0).toLocaleString();
        document.getElementById("valMismatches").innerText = metricsData.metrics?.model_mismatches ?? 0;

        if (eventsData.latest_snapshot) {
          updateInspector(eventsData.latest_snapshot);
        }
        if (eventsData.events) {
          eventsData.events.forEach(ev => appendTimelineEvent(ev));
        }
      } catch (e) {
        console.error("Error running session", e);
      }
    }

    async function resetSession() {
      await createNewSession();
    }

    function updateUIWithStep(stepData) {
      document.getElementById("valScore").innerText = Number(stepData.score).toFixed(2);
      document.getElementById("valSteps").innerText = `${stepData.step} / 25`;
      document.getElementById("valSuccess").innerText = stepData.is_terminal ? (stepData.score >= 0.8 ? "YES" : "NO") : "IN_PROGRESS";

      if (stepData.epistemic_snapshot) {
        updateInspector(stepData.epistemic_snapshot);
      }

      // Append action & result to timeline
      appendTimelineEvent({
        event_type: "ACTION",
        title: `Action: ${stepData.action_taken}`,
        description: `Params: ${JSON.stringify(stepData.action_params || {})}`
      });

      appendTimelineEvent({
        event_type: "RESULT",
        title: `Reward: ${stepData.reward}`,
        description: `Terminal: ${stepData.is_terminal}, Score: ${Number(stepData.score).toFixed(2)}`
      });
    }

    function updateInspector(s) {
      document.getElementById("inspGoal").innerText = s.goal || "Optimize discovery score";
      document.getElementById("badgeRoute").innerText = `${s.route || 'BALANCED'} PATH`;
      document.getElementById("badgeRoute").className = `route-badge route-${s.route || 'MEDIUM'}`;
      document.getElementById("valRoute").innerText = s.route || 'BALANCED';

      renderPills("inspKnow", s.what_i_know);
      renderPills("inspSuspect", s.what_i_suspect);
      renderPills("inspUnknown", s.what_i_do_not_know);
      renderPills("inspSkills", s.skills_used);

      document.getElementById("inspConflicts").innerText = (s.conflicts && s.conflicts.length > 0) ? s.conflicts.join("; ") : "None detected";
      document.getElementById("inspNextAction").innerHTML = `
        <strong>${s.next_action || 'Completed'}</strong><br>
        <small style="color:var(--text-muted);">${s.why_this_action || 'Optimal epistemic policy selected'}</small>
      `;
    }

    function renderPills(containerId, list) {
      const c = document.getElementById(containerId);
      c.innerHTML = "";
      if (!list || list.length === 0) {
        c.innerHTML = `<span class="epistemic-pill">None</span>`;
        return;
      }
      list.forEach(item => {
        const span = document.createElement("span");
        span.className = "epistemic-pill";
        span.innerText = typeof item === 'string' ? item : JSON.stringify(item);
        c.appendChild(span);
      });
    }

    function appendTimelineEvent(ev) {
      const log = document.getElementById("timelineLog");
      const item = document.createElement("div");
      item.className = "timeline-item";
      item.innerHTML = `
        <span class="event-badge ev-${ev.event_type}">${ev.event_type}</span>
        <div><strong>${ev.title || ''}:</strong> ${ev.description || ''}</div>
      `;
      log.appendChild(item);
      log.scrollTop = log.scrollHeight;
    }

    function switchSubTab(tabId) {
      document.querySelectorAll(".sub-tab-btn").forEach(b => b.classList.remove("active"));
      event.target.classList.add("active");
      document.querySelectorAll(".tab-content").forEach(c => c.classList.remove("active"));
      document.getElementById(tabId).classList.add("active");
    }

    async function runBatchEval() {
      const agent = document.getElementById("agentSelect").value;
      const mode = document.getElementById("modeSelect").value;
      const count = parseInt(document.getElementById("batchSeedsCount").value);
      const container = document.getElementById("batchResultsContainer");
      container.innerHTML = "<em>Executing batch evaluation across " + count + " seeds with server-side statistics...</em>";

      try {
        const res = await fetch(`/api/benchmarks/${activeBenchmarkId}/batch`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            agent_name: agent,
            mode: mode,
            seeds_count: count
          })
        });
        const d = await res.json();
        container.innerHTML = `
          <div style="background:#f8fafc; border:1px solid var(--border); border-radius:4px; padding:12px;">
            <strong>Batch Result Summary (N = ${d.seeds_evaluated}):</strong><br>
            • Success Rate: ${(d.success_rate * 100).toFixed(1)}%<br>
            • Mean Score: ${d.statistics?.score?.mean} ± ${d.statistics?.score?.std} (95% CI: [${d.statistics?.score?.ci_low}, ${d.statistics?.score?.ci_high}])<br>
            • Median Score: ${d.statistics?.score?.median}<br>
            • Mean Steps: ${d.statistics?.steps?.mean} (95% CI: [${d.statistics?.steps?.ci_low}, ${d.statistics?.steps?.ci_high}])<br>
            • Mean Cost: ${d.statistics?.cost?.mean}<br>
            • Mean Total Tokens: ${Math.round(d.statistics?.tokens?.mean || 0).toLocaleString()}
          </div>
        `;
      } catch (e) {
        container.innerHTML = `<span style="color:var(--danger)">Error running batch: ${e}</span>`;
      }
    }

    async function runComparison() {
      const agentA = document.getElementById("compareAgentA").value;
      const agentB = document.getElementById("compareAgentB").value;
      const container = document.getElementById("comparisonResultsContainer");
      container.innerHTML = "<em>Running comparison and detecting decision divergence points...</em>";

      try {
        const res = await fetch(`/api/benchmarks/${activeBenchmarkId}/compare`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            agent_a: agentA,
            agent_b: agentB,
            mode: "SEMANTIC",
            seeds_count: 5
          })
        });
        const d = await res.json();
        let divergencesHtml = (d.decision_divergence_points || []).map(p => `
          <div>• Seed ${p.seed}, Step ${p.step}: ${agentA} chose <code>${p.agent_a_action}</code> vs ${agentB} chose <code>${p.agent_b_action}</code></div>
        `).join("");

        container.innerHTML = `
          <div style="background:#f8fafc; border:1px solid var(--border); border-radius:4px; padding:12px;">
            <strong>Comparison Summary:</strong><br>
            • ${agentA}: Score ${d.agent_a_summary?.score_mean}, Success ${(d.agent_a_summary?.success_rate * 100).toFixed(0)}%<br>
            • ${agentB}: Score ${d.agent_b_summary?.score_mean}, Success ${(d.agent_b_summary?.success_rate * 100).toFixed(0)}%<br>
            <strong>Decision Divergence Points:</strong><br>
            ${divergencesHtml || 'None detected across evaluated seeds'}
          </div>
        `;
      } catch (e) {
        container.innerHTML = `<span style="color:var(--danger)">Error running comparison: ${e}</span>`;
      }
    }

    async function revealGroundTruth() {
      if (!activeSessionId) return;
      const display = document.getElementById("groundTruthDisplay");
      try {
        const res = await fetch(`/api/benchmarks/sessions/${activeSessionId}/reveal_ground_truth`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ confirm_reveal: true })
        });
        const data = await res.json();
        display.innerText = JSON.stringify(data.ground_truth, null, 2);
      } catch (e) {
        display.innerText = "Error revealing ground truth: " + e;
      }
    }

    window.addEventListener("DOMContentLoaded", init);
  </script>
</body>
</html>
"""
