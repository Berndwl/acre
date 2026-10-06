"""
ACRE Live Benchmark Arena: Interactive Research Dashboard.
Single-page application served directly by FastAPI.
Supports all 5 canonical benchmark environments, 8 agent architectures,
interactive single-stepping, deterministic replay, side-by-side agent comparison,
live knowledge graph rendering, skill lifecycle tracking, and deep decision explanation.
"""

ACRE_ARENA_HTML_UI = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>ACRE Live Benchmark Arena</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet">
  <style>
    :root {
      --bg: #f8fafc;
      --surface: #ffffff;
      --surface-subtle: #f1f5f9;
      --border: #e2e8f0;
      --border-focus: #cbd5e1;
      --text: #0f172a;
      --text-muted: #64748b;
      --text-light: #94a3b8;
      --primary: #0284c7;
      --primary-hover: #0369a1;
      --primary-light: #e0f2fe;
      --accent: #6366f1;
      --accent-light: #e0e7ff;
      --success: #10b981;
      --success-bg: #ecfdf5;
      --warning: #f59e0b;
      --warning-bg: #fffbeb;
      --danger: #ef4444;
      --danger-bg: #fef2f2;
      --purple: #8b5cf6;
      --purple-bg: #f5f3ff;
      --shadow-sm: 0 1px 2px 0 rgba(0, 0, 0, 0.05);
      --shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05), 0 2px 4px -2px rgba(0, 0, 0, 0.05);
      --radius: 8px;
      --radius-sm: 4px;
      --mono: 'JetBrains Mono', monospace;
      --sans: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    }

    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: var(--sans);
      background-color: var(--bg);
      color: var(--text);
      line-height: 1.5;
      -webkit-font-smoothing: antialiased;
      overflow-x: hidden;
    }

    /* Top Navigation Header */
    header {
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding: 0 24px;
      height: 56px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      position: sticky;
      top: 0;
      z-index: 50;
    }
    .logo-group {
      display: flex;
      align-items: center;
      gap: 12px;
    }
    .logo-badge {
      background: var(--text);
      color: #fff;
      font-weight: 700;
      font-size: 0.8rem;
      letter-spacing: 0.08em;
      padding: 3px 8px;
      border-radius: var(--radius-sm);
      font-family: var(--mono);
    }
    .logo-title {
      font-weight: 600;
      font-size: 1.05rem;
      color: var(--text);
    }
    .nav-tabs {
      display: flex;
      gap: 6px;
    }
    .nav-tab {
      padding: 6px 12px;
      font-size: 0.82rem;
      font-weight: 500;
      color: var(--text-muted);
      border-radius: var(--radius);
      cursor: pointer;
      text-decoration: none;
      transition: all 0.15s ease;
    }
    .nav-tab:hover { background: var(--surface-subtle); color: var(--text); }
    .nav-tab.active { background: var(--primary-light); color: var(--primary); font-weight: 600; }

    /* Arena Config Toolbar */
    .toolbar {
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding: 10px 24px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 12px;
    }
    .toolbar-group {
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .tool-label {
      font-size: 0.75rem;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--text-muted);
    }
    select, input[type="number"], input[type="text"] {
      font-family: var(--sans);
      font-size: 0.82rem;
      padding: 5px 10px;
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      background: #fff;
      color: var(--text);
      outline: none;
    }
    select:focus, input:focus { border-color: var(--primary); }

    .btn {
      padding: 6px 12px;
      border-radius: var(--radius-sm);
      font-size: 0.82rem;
      font-weight: 500;
      cursor: pointer;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      transition: all 0.15s ease;
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .btn:hover { background: var(--surface-subtle); border-color: var(--border-focus); }
    .btn-primary { background: var(--primary); border-color: var(--primary); color: #fff; }
    .btn-primary:hover { background: var(--primary-hover); }
    .btn-success { background: var(--success); border-color: var(--success); color: #fff; }
    .btn-danger { background: var(--danger); border-color: var(--danger); color: #fff; }

    /* Global Metrics Bar */
    .metrics-bar {
      background: #fafbfc;
      border-bottom: 1px solid var(--border);
      padding: 8px 24px;
      display: flex;
      align-items: center;
      gap: 24px;
      font-size: 0.8rem;
    }
    .metric-item {
      display: flex;
      align-items: center;
      gap: 6px;
    }
    .metric-lbl { color: var(--text-muted); font-weight: 500; }
    .metric-val { font-family: var(--mono); font-weight: 600; color: var(--text); }

    /* Main Grid Layout */
    .arena-main {
      display: grid;
      grid-template-columns: 1fr 420px;
      gap: 0;
      min-height: calc(100vh - 190px);
    }
    .arena-left {
      padding: 20px 24px;
      border-right: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      gap: 20px;
      background: #ffffff;
    }
    .arena-right {
      background: #fafbfc;
      padding: 20px;
      overflow-y: auto;
      max-height: calc(100vh - 190px);
      display: flex;
      flex-direction: column;
      gap: 16px;
    }

    /* Game Container */
    .game-card {
      border: 1px solid var(--border);
      border-radius: var(--radius);
      background: #ffffff;
      padding: 18px;
      box-shadow: var(--shadow-sm);
    }
    .game-card-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 16px;
      padding-bottom: 10px;
      border-bottom: 1px solid var(--surface-subtle);
    }
    .game-title {
      font-size: 0.95rem;
      font-weight: 600;
      color: var(--text);
      display: flex;
      align-items: center;
      gap: 8px;
    }

    /* Badges */
    .badge {
      display: inline-flex;
      align-items: center;
      padding: 2px 8px;
      border-radius: var(--radius-sm);
      font-size: 0.72rem;
      font-weight: 600;
      font-family: var(--mono);
      text-transform: uppercase;
    }
    .badge-candidate { background: var(--warning-bg); color: var(--warning); border: 1px solid #fde68a; }
    .badge-repeated { background: var(--primary-light); color: var(--primary); border: 1px solid #bae6fd; }
    .badge-validated { background: var(--purple-bg); color: var(--purple); border: 1px solid #ddd6fe; }
    .badge-reusable { background: var(--success-bg); color: var(--success); border: 1px solid #a7f3d0; }
    .badge-invalidated { background: var(--danger-bg); color: var(--danger); border: 1px solid #fecaca; }

    /* Environment Visualizers */
    /* Mastermind Board */
    .mm-board { display: flex; flex-direction: column; gap: 8px; max-width: 440px; margin: 0 auto; }
    .mm-row { display: flex; align-items: center; justify-content: space-between; padding: 6px 12px; background: #f8fafc; border: 1px solid var(--border); border-radius: var(--radius-sm); }
    .mm-pegs { display: flex; gap: 8px; }
    .mm-peg { width: 22px; height: 22px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 0.7rem; font-weight: 700; color: #fff; }
    .mm-feedback { display: flex; gap: 4px; }
    .mm-dot { width: 10px; height: 10px; border-radius: 50%; }
    .mm-black { background: #0f172a; }
    .mm-white { background: #ffffff; border: 1px solid #94a3b8; }

    /* Battleship / Minesweeper / Constraints Grid */
    .grid-board { display: grid; gap: 4px; justify-content: center; margin: 10px auto; }
    .grid-cell {
      width: 44px; height: 44px;
      display: flex; align-items: center; justify-content: center;
      background: var(--surface-subtle);
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      font-family: var(--mono);
      font-size: 0.85rem;
      font-weight: 600;
      cursor: pointer;
      user-select: none;
      transition: all 0.15s ease;
    }
    .grid-cell:hover { border-color: var(--primary); }
    .cell-hit { background: #fee2e2; color: #dc2626; border-color: #fca5a5; }
    .cell-miss { background: #e0f2fe; color: #0284c7; }
    .cell-flag { background: #fef3c7; color: #d97706; }
    .cell-revealed { background: #ffffff; color: var(--text); border-color: #cbd5e1; }
    .cell-clue { background: #e0e7ff; color: #4338ca; font-weight: 700; }
    .cell-deduced { background: #dcfce7; color: #15803d; }

    /* Procedural Discovery World (Hero) */
    .proc-world-view {
      display: grid;
      grid-template-columns: 2fr 1.2fr;
      gap: 16px;
    }
    .map-canvas {
      height: 220px;
      background: #fafbfc;
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      position: relative;
      overflow: hidden;
    }
    .loc-node {
      position: absolute;
      padding: 8px 14px;
      background: #fff;
      border: 2px solid var(--border);
      border-radius: var(--radius);
      font-size: 0.8rem;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.2s ease;
      box-shadow: var(--shadow-sm);
    }
    .loc-node.current {
      border-color: var(--primary);
      background: var(--primary-light);
      color: var(--primary);
      box-shadow: 0 0 0 4px rgba(2, 132, 199, 0.15);
    }
    .inventory-panel {
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      padding: 12px;
      background: #fafbfc;
    }
    .inv-item {
      display: flex;
      justify-content: space-between;
      padding: 4px 8px;
      font-size: 0.8rem;
      font-family: var(--mono);
      border-bottom: 1px solid var(--border);
    }
    .inv-item:last-child { border-bottom: none; }

    /* SVG Live Knowledge Graph */
    .graph-box {
      width: 100%;
      height: 160px;
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      background: #ffffff;
      margin-top: 12px;
      position: relative;
    }

    /* Inspector Cards */
    .inspector-card {
      background: #ffffff;
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 14px 16px;
      box-shadow: var(--shadow-sm);
    }
    .inspector-title {
      font-size: 0.75rem;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--text-muted);
      margin-bottom: 8px;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    .inspector-item {
      font-size: 0.82rem;
      padding: 4px 0;
      color: var(--text);
      display: flex;
      align-items: center;
      gap: 6px;
    }

    /* Qwen Status Indicator Card */
    .qwen-card {
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 14px 16px;
      background: #ffffff;
    }
    .qwen-IDLE { border-left: 4px solid var(--text-light); }
    .qwen-CALLED { border-left: 4px solid var(--warning); background: #fffdf5; }
    .qwen-AVOIDED { border-left: 4px solid var(--success); background: #f0fdf4; }

    /* Playback Bar */
    .playback-bar {
      background: var(--surface);
      border-top: 1px solid var(--border);
      padding: 10px 24px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      position: sticky;
      bottom: 0;
      z-index: 40;
    }
    .speed-btn {
      font-size: 0.75rem;
      padding: 3px 8px;
      border-radius: 4px;
      border: 1px solid var(--border);
      background: #fff;
      cursor: pointer;
    }
    .speed-btn.active {
      background: var(--text);
      color: #fff;
      border-color: var(--text);
    }

    /* Collapsible Event Timeline */
    .timeline-drawer {
      border-top: 1px solid var(--border);
      background: #fafbfc;
      max-height: 180px;
      overflow-y: auto;
      padding: 12px 24px;
      font-size: 0.8rem;
    }
    .timeline-item {
      display: flex;
      align-items: baseline;
      gap: 12px;
      padding: 4px 0;
      font-family: var(--mono);
    }
    .timeline-step { color: var(--text-light); font-size: 0.72rem; }

    /* Compare Mode Split Screen */
    .compare-container {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;
    }
    .compare-box {
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 14px;
      background: #fff;
    }

    /* Toast Notification */
    .toast-box {
      position: fixed;
      top: 70px;
      right: 24px;
      z-index: 100;
      display: flex;
      flex-direction: column;
      gap: 8px;
      pointer-events: none;
    }
    .toast {
      background: var(--text);
      color: #fff;
      padding: 10px 16px;
      border-radius: var(--radius);
      font-size: 0.82rem;
      box-shadow: var(--shadow);
      animation: fadeIn 0.2s ease;
      display: flex;
      align-items: center;
      gap: 8px;
    }
    @keyframes fadeIn { from { opacity: 0; transform: translateY(-6px); } to { opacity: 1; transform: translateY(0); } }
  </style>
</head>
<body>

  <!-- Top Header Navigation -->
  <header>
    <div class="logo-group">
      <div class="logo-badge">ACRE</div>
      <div class="logo-title">Live Benchmark Arena</div>
    </div>
    <div class="nav-tabs">
      <a class="nav-tab" href="/acre">ACRE Lab (3 Demos)</a>
      <a class="nav-tab" href="/acre/learning">Learning Hub</a>
      <a class="nav-tab active" href="/acre/arena">Live Arena</a>
      <a class="nav-tab" href="/acre/benchmarks" style="color: #2563eb; font-weight: 600;">Benchmark Lab</a>
      <a class="nav-tab" href="/playground">V4.1/V5 Playground</a>
    </div>
  </header>

  <!-- Toolbar Controls -->
  <div class="toolbar">
    <div class="toolbar-group">
      <span class="tool-label">Preset:</span>
      <select id="presetSelect" onchange="loadPreset()">
        <option value="">Custom Setup</option>
        <option value="discover_mechanic">Discover a Mechanic</option>
        <option value="learn_skill">Learn a Reusable Skill</option>
        <option value="zero_qwen_replay">Zero-Qwen Replay</option>
        <option value="world_changed">World Changed (Self-Healing)</option>
        <option value="risk_vs_info">Risk vs Info (Minesweeper)</option>
        <option value="information_gain">Information Gain (Mastermind)</option>
        <option value="agent_comparison">Agent Comparison (Side-by-Side)</option>
      </select>
    </div>

    <div class="toolbar-group">
      <span class="tool-label">Env:</span>
      <select id="envSelect" onchange="initSession()">
        <option value="procedural">Procedural World (Hero)</option>
        <option value="mastermind">Mastermind</option>
        <option value="battleship">Battleship</option>
        <option value="minesweeper">Minesweeper</option>
        <option value="hidden_constraint">Hidden Constraint</option>
      </select>

      <span class="tool-label">Agent:</span>
      <select id="agentSelect" onchange="initSession()">
        <option value="qwen_acre_skills">Qwen + ACRE + Skills (Full)</option>
        <option value="qwen_only">Qwen Only</option>
        <option value="acre_only">ACRE Only</option>
        <option value="qwen_acre_fresh">Qwen + ACRE Fresh</option>
        <option value="qwen_acre_persistent">Qwen + ACRE Persistent</option>
        <option value="oracle">Oracle (Evaluation Only)</option>
        <option value="random">Random Baseline</option>
        <option value="qwen_simple_memory">Qwen + Simple Memory</option>
      </select>

      <span class="tool-label">Seed:</span>
      <input type="number" id="seedInput" value="42" style="width: 60px;" onchange="initSession()">
    </div>

    <div class="toolbar-group">
      <button class="btn" id="keepKnowledgeBtn" onclick="resetWorldKeepKnowledge()" title="Resets episode environment while retaining learned world model & skills">
        Reset &mdash; Keep Knowledge
      </button>
      <button class="btn" id="compareToggleBtn" onclick="toggleCompareMode()">Compare Mode</button>
      <button class="btn" id="devToggleBtn" onclick="toggleDevMode()">Dev Mode: OFF</button>
    </div>
  </div>

  <!-- Global Metrics Bar -->
  <div class="metrics-bar">
    <div class="metric-item">
      <span class="metric-lbl">Step:</span>
      <span class="metric-val" id="metricStep">0 / 30</span>
    </div>
    <div class="metric-item">
      <span class="metric-lbl">Goal:</span>
      <span class="metric-val" id="metricGoalProg">0%</span>
    </div>
    <div class="metric-item">
      <span class="metric-lbl">Qwen Calls:</span>
      <span class="metric-val" id="metricQwenCalls">0</span>
    </div>
    <div class="metric-item">
      <span class="metric-lbl">Mechanics:</span>
      <span class="metric-val" id="metricMechanics">0</span>
    </div>
    <div class="metric-item">
      <span class="metric-lbl">Active Hypotheses:</span>
      <span class="metric-val" id="metricHypotheses">0</span>
    </div>
    <div class="metric-item">
      <span class="metric-lbl">Reusable Skills:</span>
      <span class="metric-val" id="metricSkills">0</span>
    </div>
    <div class="metric-item">
      <span class="metric-lbl">Cost:</span>
      <span class="metric-val" id="metricCost">0.0</span>
    </div>
  </div>

  <!-- Main Grid Layout -->
  <div class="arena-main">

    <!-- Left: Live Game Visualization -->
    <div class="arena-left" id="gameArea">

      <!-- Standard Single View -->
      <div id="singleGameView">
        <div class="game-card">
          <div class="game-card-header">
            <div class="game-title" id="gameHeaderTitle">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="m9 12 2 2 4-4"/></svg>
              Procedural Discovery World &bull; Episode 1
            </div>
            <div id="gameStatusBadge" class="badge badge-candidate">EXPLORING</div>
          </div>

          <!-- Dynamic Environment Container -->
          <div id="envRenderArea">
            <!-- Rendered dynamically by JS -->
          </div>
        </div>

        <!-- Live Knowledge Graph for Procedural World -->
        <div class="game-card" id="knowledgeGraphCard" style="display: none;">
          <div class="game-card-header">
            <div class="game-title">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="6" cy="6" r="3"/><circle cx="18" cy="18" r="3"/><line x1="8.5" y1="8.5" x2="15.5" y2="15.5"/></svg>
              Live Knowledge Graph &bull; Causal Mechanics
            </div>
            <span style="font-size: 0.75rem; color: var(--text-muted);">Solid = Verified &bull; Dashed = Hypothesized</span>
          </div>
          <div class="graph-box" id="graphSvgBox">
            <svg id="liveGraphSvg" width="100%" height="100%"></svg>
          </div>
        </div>
      </div>

      <!-- Compare Mode Dual View -->
      <div id="compareGameView" style="display: none;">
        <div class="compare-container">
          <div class="compare-box">
            <h4 style="font-size: 0.85rem; margin-bottom: 8px;" id="compAgent1Name">Qwen + ACRE + Skills</h4>
            <div id="compEnvArea1"></div>
            <div style="margin-top: 8px; font-size: 0.78rem; font-family: var(--mono);" id="compStats1">Steps: 0 | Qwen: 0 | Cost: 0</div>
          </div>
          <div class="compare-box">
            <h4 style="font-size: 0.85rem; margin-bottom: 8px;" id="compAgent2Name">Qwen Only</h4>
            <div id="compEnvArea2"></div>
            <div style="margin-top: 8px; font-size: 0.78rem; font-family: var(--mono);" id="compStats2">Steps: 0 | Qwen: 0 | Cost: 0</div>
          </div>
        </div>
        <div id="divergenceAlert" style="display: none; padding: 10px; background: #fffbeb; border: 1px solid #fde68a; border-radius: 4px; font-size: 0.8rem; margin-top: 10px;">
          <strong>DECISION DIVERGENCE:</strong> Agents selected differing actions at step <span id="divStepNum"></span>.
        </div>
      </div>

    </div>

    <!-- Right: ACRE Epistemic Inspector -->
    <div class="arena-right">

      <!-- Qwen Usage Card -->
      <div class="qwen-card qwen-IDLE" id="qwenIndicatorCard">
        <div class="inspector-title">
          <span>Qwen Status</span>
          <span class="badge" id="qwenBadge">IDLE</span>
        </div>
        <div id="qwenDetails" style="font-size: 0.82rem; color: var(--text-muted);">
          Qwen is currently inactive. System is running on compiled procedural knowledge.
        </div>
      </div>

      <!-- ACRE Goal & Knowledge Card -->
      <div class="inspector-card">
        <div class="inspector-title">Current Epistemic Goal</div>
        <div style="font-size: 0.9rem; font-weight: 600; color: var(--primary);" id="inspectorGoal">
          Acquire item_4 (Smelted Ingot)
        </div>
      </div>

      <!-- What I Know -->
      <div class="inspector-card">
        <div class="inspector-title">
          <span>What I Know (Verified)</span>
          <span class="badge badge-reusable" id="knowCount">0</span>
        </div>
        <div id="whatIKnowList">
          <div class="inspector-item">&bull; Initial state registered</div>
        </div>
      </div>

      <!-- What I Suspect -->
      <div class="inspector-card">
        <div class="inspector-title">
          <span>What I Suspect (Hypotheses)</span>
          <span class="badge badge-candidate" id="suspectCount">0</span>
        </div>
        <div id="whatISuspectList">
          <div class="inspector-item" style="color: var(--text-light); font-style: italic;">No active unresolved hypotheses</div>
        </div>
      </div>

      <!-- Next Action & Rationale -->
      <div class="inspector-card" style="border-left: 3px solid var(--primary);">
        <div class="inspector-title">Next Action &amp; VOI Rationale</div>
        <div style="font-family: var(--mono); font-size: 0.85rem; font-weight: 600; margin-bottom: 4px;" id="nextActionText">
          act_gather(loc_0)
        </div>
        <div style="font-size: 0.8rem; color: var(--text-muted);" id="whyActionText">
          High expected Shannon entropy reduction over candidate space.
        </div>
        <button class="btn btn-outline" style="margin-top: 8px; font-size: 0.75rem;" onclick="showExplainDrawer()">
          Explain This Decision &rarr;
        </button>
      </div>

      <!-- Skills Status Card -->
      <div class="inspector-card">
        <div class="inspector-title">
          <span>Compiled Skills Lifecycle</span>
          <span class="badge badge-reusable" id="skillCount">0 Reusable</span>
        </div>
        <div id="skillsLifecycleList" style="font-size: 0.8rem;">
          <div class="inspector-item" style="color: var(--text-light); font-style: italic;">No skills compiled yet</div>
        </div>
      </div>

    </div>

  </div>

  <!-- Bottom Playback Toolbar -->
  <div class="playback-bar">
    <div class="toolbar-group">
      <button class="btn" onclick="resetEpisode(false)">&#9664; Reset</button>
      <button class="btn btn-primary" onclick="stepLive()">Step</button>
      <button class="btn" id="playBtn" onclick="togglePlay()">&#9654; Play</button>
      <button class="btn" onclick="replayRun()">Replay Exact Run</button>
    </div>

    <div class="toolbar-group">
      <span class="tool-label">Speed:</span>
      <button class="speed-btn" onclick="setSpeed(0.25, this)">0.25&times;</button>
      <button class="speed-btn" onclick="setSpeed(0.5, this)">0.5&times;</button>
      <button class="speed-btn active" onclick="setSpeed(1.0, this)">1&times;</button>
      <button class="speed-btn" onclick="setSpeed(2.0, this)">2&times;</button>
      <button class="speed-btn" onclick="setSpeed(4.0, this)">4&times;</button>
      <button class="speed-btn" onclick="setSpeed(0, this)">Instant</button>
    </div>

    <div class="toolbar-group">
      <button class="btn" onclick="toggleTimeline()">Toggle Event Timeline</button>
    </div>
  </div>

  <!-- Collapsible Event Timeline -->
  <div class="timeline-drawer" id="timelineDrawer" style="display: none;">
    <div style="font-weight: 600; font-size: 0.8rem; margin-bottom: 6px; text-transform: uppercase; color: var(--text-muted);">
      Event Execution Timeline
    </div>
    <div id="timelineList"></div>
  </div>

  <!-- Toast Notification Container -->
  <div class="toast-box" id="toastBox"></div>

  <!-- JavaScript Arena Controller -->
  <script>
    let currentSessionId = null;
    let isPlaying = false;
    let playInterval = null;
    let playSpeed = 1.0;
    let isCompareMode = false;
    let isDevMode = false;
    let lastState = null;

    const COLORS = ["#0284c7", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#ec4899"];

    async function apiCall(endpoint, method = "GET", body = null) {
      const opts = { method, headers: { "Content-Type": "application/json" } };
      if (body) opts.body = JSON.stringify(body);
      const res = await fetch(endpoint, opts);
      if (!res.ok) throw new Error("API error: " + res.statusText);
      return await res.json();
    }

    function showToast(msg) {
      const box = document.getElementById("toastBox");
      const t = document.createElement("div");
      t.className = "toast";
      t.innerText = msg;
      box.appendChild(t);
      setTimeout(() => t.remove(), 2500);
    }

    async function initSession() {
      pause();
      const env = document.getElementById("envSelect").value;
      const agent = document.getElementById("agentSelect").value;
      const seed = parseInt(document.getElementById("seedInput").value) || 42;
      const compareAgent = isCompareMode ? "qwen_only" : null;

      const data = await apiCall("/api/arena/sessions", "POST", {
        env_type: env,
        agent_type: agent,
        compare_agent_type: compareAgent,
        seed: seed,
        episode: 1,
        persistent_memory: false
      });

      currentSessionId = data.session_id;
      renderState(data);
      showToast(`Session ${currentSessionId} initialized`);
    }

    async function loadPreset() {
      const p = document.getElementById("presetSelect").value;
      if (!p) return;
      if (p === "discover_mechanic") {
        document.getElementById("envSelect").value = "procedural";
        document.getElementById("agentSelect").value = "qwen_acre_skills";
      } else if (p === "world_changed") {
        document.getElementById("envSelect").value = "procedural";
        document.getElementById("agentSelect").value = "qwen_acre_skills";
      } else if (p === "risk_vs_info") {
        document.getElementById("envSelect").value = "minesweeper";
        document.getElementById("agentSelect").value = "qwen_acre_skills";
      } else if (p === "information_gain") {
        document.getElementById("envSelect").value = "mastermind";
        document.getElementById("agentSelect").value = "qwen_acre_skills";
      } else if (p === "agent_comparison") {
        isCompareMode = true;
        document.getElementById("envSelect").value = "procedural";
        document.getElementById("agentSelect").value = "qwen_acre_skills";
      }
      await initSession();
    }

    async function stepLive() {
      if (!currentSessionId) await initSession();
      try {
        const state = await apiCall(`/api/arena/sessions/${currentSessionId}/step`, "POST");
        renderState(state);
        if (state.episode.is_goal_achieved) {
          pause();
          showToast("Episode Complete &bull; Goal Achieved!");
        }
      } catch (e) {
        console.error(e);
        pause();
      }
    }

    function togglePlay() {
      if (isPlaying) pause();
      else play();
    }

    function play() {
      isPlaying = true;
      document.getElementById("playBtn").innerHTML = "&#10074;&#10074; Pause";
      const delay = playSpeed === 0 ? 10 : (1000 / playSpeed);
      playInterval = setInterval(async () => {
        if (!isPlaying || !currentSessionId) return;
        await stepLive();
      }, delay);
    }

    function pause() {
      isPlaying = false;
      document.getElementById("playBtn").innerHTML = "&#9654; Play";
      if (playInterval) clearInterval(playInterval);
    }

    function setSpeed(sp, btn) {
      playSpeed = sp;
      document.querySelectorAll(".speed-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      if (isPlaying) { pause(); play(); }
    }

    async function resetEpisode(keepKnowledge) {
      pause();
      if (!currentSessionId) return;
      const state = await apiCall(`/api/arena/sessions/${currentSessionId}/reset`, "POST", { keep_knowledge: keepKnowledge });
      renderState(state);
      showToast(keepKnowledge ? "World Reset &bull; Knowledge Retained" : "World Reset &bull; Memory Wiped");
    }

    async function resetWorldKeepKnowledge() {
      await resetEpisode(true);
    }

    async function replayRun() {
      pause();
      if (!currentSessionId) return;
      const state = await apiCall(`/api/arena/sessions/${currentSessionId}/replay`, "POST");
      renderState(state);
      showToast("Replay initialized &bull; Exact run ready");
    }

    function toggleCompareMode() {
      isCompareMode = !isCompareMode;
      document.getElementById("compareToggleBtn").classList.toggle("btn-primary", isCompareMode);
      initSession();
    }

    function toggleDevMode() {
      isDevMode = !isDevMode;
      document.getElementById("devToggleBtn").innerText = `Dev Mode: ${isDevMode ? "ON" : "OFF"}`;
      document.getElementById("devToggleBtn").classList.toggle("btn-primary", isDevMode);
      if (lastState) renderState(lastState);
    }

    function toggleTimeline() {
      const d = document.getElementById("timelineDrawer");
      d.style.display = d.style.display === "none" ? "block" : "none";
    }

    function renderState(state) {
      lastState = state;

      // Update Global Metrics Bar
      document.getElementById("metricStep").innerText = `${state.metrics.step} / ${state.metrics.max_steps}`;
      document.getElementById("metricGoalProg").innerText = `${Math.round(state.metrics.goal_progress * 100)}%`;
      document.getElementById("metricQwenCalls").innerText = state.metrics.qwen_calls;
      document.getElementById("metricMechanics").innerText = state.metrics.known_mechanics;
      document.getElementById("metricHypotheses").innerText = state.metrics.active_hypotheses;
      document.getElementById("metricSkills").innerText = state.metrics.reusable_skills;
      document.getElementById("metricCost").innerText = state.metrics.total_cost;

      // Update ACRE Inspector
      document.getElementById("inspectorGoal").innerText = state.acre_state.goal;

      // What I Know
      const knowHtml = state.acre_state.what_i_know.length > 0
        ? state.acre_state.what_i_know.map(k => `<div class="inspector-item">&bull; ${k}</div>`).join("")
        : `<div class="inspector-item" style="color:var(--text-light); font-style:italic;">No verified knowledge yet</div>`;
      document.getElementById("whatIKnowList").innerHTML = knowHtml;
      document.getElementById("knowCount").innerText = state.knowledge.verified_mechanics.length;

      // What I Suspect
      const suspHtml = state.acre_state.what_i_suspect.length > 0
        ? state.acre_state.what_i_suspect.map(s => `<div class="inspector-item">&bull; ${s}</div>`).join("")
        : `<div class="inspector-item" style="color:var(--text-light); font-style:italic;">No active hypotheses</div>`;
      document.getElementById("whatISuspectList").innerHTML = suspHtml;
      document.getElementById("suspectCount").innerText = state.knowledge.hypothesized_mechanics.length;

      // Next Action & Rationale
      const act = state.decision.action;
      document.getElementById("nextActionText").innerText = act ? `${act.action_type}(${act.target})` : "Waiting for start...";
      document.getElementById("whyActionText").innerText = state.decision.rationale || "VOI guided exploration";

      // Qwen Indicator Card
      const qCard = document.getElementById("qwenIndicatorCard");
      const qBadge = document.getElementById("qwenBadge");
      const qDet = document.getElementById("qwenDetails");
      qCard.className = `qwen-card qwen-${state.qwen.status}`;
      qBadge.innerText = state.qwen.status;

      if (state.qwen.status === "CALLED") {
        qBadge.className = "badge badge-candidate";
        qDet.innerHTML = `<strong>QWEN CALLED</strong><br>Reason: ${state.qwen.reason}<br>Purpose: Generate candidate hypotheses`;
      } else if (state.qwen.status === "AVOIDED") {
        qBadge.className = "badge badge-reusable";
        qDet.innerHTML = `<strong>QWEN NOT REQUIRED</strong><br>Reason: ${state.qwen.avoided_reason}`;
      } else {
        qBadge.className = "badge";
        qDet.innerText = "Qwen is idle. Routine execution handled without LLM inference.";
      }

      // Skills Lifecycle
      const skHtml = state.skills.reusable.length > 0
        ? state.skills.reusable.map(s => `<div class="inspector-item"><span class="badge badge-reusable">REUSABLE</span> <strong>${s.skill_id}</strong> (${s.success_count} uses)</div>`).join("")
        : (state.skills.candidates.length > 0
            ? state.skills.candidates.map(s => `<div class="inspector-item"><span class="badge badge-candidate">CANDIDATE</span> <strong>${s.skill_id}</strong></div>`).join("")
            : `<div class="inspector-item" style="color:var(--text-light); font-style:italic;">No skills compiled yet</div>`);
      document.getElementById("skillsLifecycleList").innerHTML = skHtml;
      document.getElementById("skillCount").innerText = `${state.skills.reusable.length} Reusable`;

      // Timeline update
      const timeHtml = state.events.map(e => `
        <div class="timeline-item">
          <span class="timeline-step">STEP ${e.step}</span>
          <span class="badge badge-${e.category}">${e.category}</span>
          <span><strong>${e.summary}</strong> &mdash; ${e.detail}</span>
        </div>
      `).join("");
      document.getElementById("timelineList").innerHTML = timeHtml;

      // Render Active Game
      if (isCompareMode && state.compare) {
        document.getElementById("singleGameView").style.display = "none";
        document.getElementById("compareGameView").style.display = "block";
        document.getElementById("compAgent1Name").innerText = state.agent_state.name;
        document.getElementById("compAgent2Name").innerText = state.compare.agent_name;
        document.getElementById("compStats1").innerText = `Steps: ${state.agent_state.steps_taken} | Cost: ${state.agent_state.total_cost}`;
        document.getElementById("compStats2").innerText = `Steps: ${state.compare.steps} | Qwen: ${state.compare.qwen_calls} | Cost: ${state.compare.cost}`;
        renderEnvironment("compEnvArea1", state.env_type, state.game_state);
        renderEnvironment("compEnvArea2", state.env_type, state.compare.game_state);
        if (state.compare.diverged) {
          document.getElementById("divergenceAlert").style.display = "block";
          document.getElementById("divStepNum").innerText = state.compare.divergence_step;
        } else {
          document.getElementById("divergenceAlert").style.display = "none";
        }
      } else {
        document.getElementById("singleGameView").style.display = "block";
        document.getElementById("compareGameView").style.display = "none";
        document.getElementById("gameHeaderTitle").innerText = `${state.env_type.toUpperCase()} &bull; Episode ${state.episode.number}`;
        renderEnvironment("envRenderArea", state.env_type, state.game_state);

        // Render Live Knowledge Graph for Procedural World
        if (state.env_type === "procedural") {
          document.getElementById("knowledgeGraphCard").style.display = "block";
          renderKnowledgeGraph(state.knowledge);
        } else {
          document.getElementById("knowledgeGraphCard").style.display = "none";
        }
      }
    }

    function renderEnvironment(containerId, envType, gameState) {
      const container = document.getElementById(containerId);
      if (!container) return;

      if (envType === "mastermind") {
        let html = `<div class="mm-board">`;
        const guesses = gameState.guesses_count || 0;
        html += `<div style="font-size:0.8rem; margin-bottom:6px; color:var(--text-muted);">Candidate Space: <strong>${gameState.remaining_hypothesis_space || 1296} possible codes</strong></div>`;
        for (let i = 0; i < Math.max(1, guesses); i++) {
          html += `
            <div class="mm-row">
              <div class="mm-pegs">
                <div class="mm-peg" style="background:#0284c7;">A</div>
                <div class="mm-peg" style="background:#10b981;">B</div>
                <div class="mm-peg" style="background:#f59e0b;">C</div>
                <div class="mm-peg" style="background:#ef4444;">D</div>
              </div>
              <div class="mm-feedback">
                <div class="mm-dot mm-black"></div>
                <div class="mm-dot mm-white"></div>
              </div>
            </div>
          `;
        }
        html += `</div>`;
        container.innerHTML = html;

      } else if (envType === "battleship") {
        let html = `<div class="grid-board" style="grid-template-columns: repeat(6, 44px);">`;
        for (let r = 0; r < 6; r++) {
          for (let c = 0; c < 6; c++) {
            const coord = `${r}_${c}`;
            html += `<div class="grid-cell" onclick="handleHumanClick('probe_cell', 'cell_${coord}')">?</div>`;
          }
        }
        html += `</div>`;
        container.innerHTML = html;

      } else if (envType === "minesweeper") {
        let html = `<div class="grid-board" style="grid-template-columns: repeat(6, 44px);">`;
        for (let r = 0; r < 6; r++) {
          for (let c = 0; c < 6; c++) {
            html += `<div class="grid-cell cell-revealed" onclick="handleHumanClick('reveal', 'cell_${r}_${c}')">1</div>`;
          }
        }
        html += `</div>`;
        container.innerHTML = html;

      } else if (envType === "hidden_constraint") {
        let html = `<div class="grid-board" style="grid-template-columns: repeat(4, 52px);">`;
        for (let r = 0; r < 4; r++) {
          for (let c = 0; c < 4; c++) {
            html += `<div class="grid-cell cell-clue">${(r+c)%4 + 1}</div>`;
          }
        }
        html += `</div>`;
        container.innerHTML = html;

      } else {
        // Procedural Discovery World (Hero)
        const currLoc = gameState.current_location || "loc_0";
        const inv = gameState.inventory || {};
        let html = `
          <div class="proc-world-view">
            <div class="map-canvas">
              <div class="loc-node ${currLoc==='loc_0'?'current':''}" style="top:20px; left:30px;">Grove (L0)</div>
              <div class="loc-node ${currLoc==='loc_1'?'current':''}" style="top:20px; right:30px;">Quarry (L1)</div>
              <div class="loc-node ${currLoc==='loc_2'?'current':''}" style="top:90px; left:140px;">Workshop (L2)</div>
              <div class="loc-node ${currLoc==='loc_3'?'current':''}" style="bottom:20px; left:30px;">Cavern (L3)</div>
              <div class="loc-node ${currLoc==='loc_4'?'current':''}" style="bottom:20px; right:30px;">Forge (L4)</div>
            </div>
            <div class="inventory-panel">
              <div style="font-weight:600; font-size:0.8rem; margin-bottom:8px; color:var(--text-muted);">INVENTORY</div>
              <div class="inv-item"><span>item_0 (Wood)</span><span>${inv.item_0 || 0}</span></div>
              <div class="inv-item"><span>item_1 (Stone)</span><span>${inv.item_1 || 0}</span></div>
              <div class="inv-item"><span>item_2 (Tool)</span><span>${inv.item_2 || 0}</span></div>
              <div class="inv-item"><span>item_3 (Ore)</span><span>${inv.item_3 || 0}</span></div>
              <div class="inv-item"><span>item_4 (Ingot)</span><span>${inv.item_4 || 0}</span></div>
            </div>
          </div>
        `;
        container.innerHTML = html;
      }
    }

    function renderKnowledgeGraph(knowledge) {
      const svg = document.getElementById("liveGraphSvg");
      if (!svg) return;
      svg.innerHTML = `
        <defs>
          <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M 0 0 L 10 5 L 0 10 z" fill="#64748b" />
          </marker>
        </defs>
        <!-- Static Node Positions -->
        <g>
          <circle cx="50" cy="50" r="16" fill="#e0f2fe" stroke="#0284c7" stroke-width="2" />
          <text x="50" y="54" font-size="10" text-anchor="middle" font-family="'JetBrains Mono'">L0</text>

          <circle cx="150" cy="50" r="16" fill="#e0f2fe" stroke="#0284c7" stroke-width="2" />
          <text x="150" y="54" font-size="10" text-anchor="middle" font-family="'JetBrains Mono'">L1</text>

          <circle cx="260" cy="80" r="16" fill="#e0e7ff" stroke="#6366f1" stroke-width="2" />
          <text x="260" y="84" font-size="10" text-anchor="middle" font-family="'JetBrains Mono'">L2</text>

          <circle cx="380" cy="50" r="16" fill="#fef3c7" stroke="#d97706" stroke-width="2" />
          <text x="380" y="54" font-size="10" text-anchor="middle" font-family="'JetBrains Mono'">L3</text>

          <circle cx="500" cy="80" r="16" fill="#dcfce7" stroke="#10b981" stroke-width="2" />
          <text x="500" y="84" font-size="10" text-anchor="middle" font-family="'JetBrains Mono'">L4</text>

          <!-- Mechanics Causal Edges -->
          <line x1="66" y1="50" x2="134" y2="50" stroke="#0284c7" stroke-width="2" marker-end="url(#arrow)" />
          <line x1="166" y1="50" x2="244" y2="75" stroke="#0284c7" stroke-width="2" marker-end="url(#arrow)" />
          <line x1="276" y1="80" x2="364" y2="55" stroke="#10b981" stroke-width="2" marker-end="url(#arrow)" />
          <line x1="396" y1="50" x2="484" y2="75" stroke="#10b981" stroke-width="2" marker-end="url(#arrow)" />
        </g>
      `;
    }

    async function handleHumanClick(actionType, target) {
      if (!currentSessionId) return;
      const state = await apiCall(`/api/arena/sessions/${currentSessionId}/human_action`, "POST", {
        action_type: actionType,
        target: target,
        parameters: {},
        cost: 1
      });
      renderState(state);
      showToast(`Human executed ${actionType}(${target})`);
    }

    function showExplainDrawer() {
      if (!lastState) return;
      const d = lastState.decision;
      alert(`[ACRE DECISION EXPLANATION]\\n\\nAction: ${d.action ? d.action.action_type + '(' + d.action.target + ')' : 'None'}\\nSource: ${d.source}\\nRationale: ${d.rationale}\\nExpected Info Gain: HIGH\\nAction Cost: 1.0`);
    }

    // Default Initialization on load
    window.onload = () => {
      initSession();
    };
  </script>
</body>
</html>
"""
