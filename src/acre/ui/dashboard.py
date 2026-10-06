"""
ACRE Lab UI: Premium Interactive Research Playground Dashboard.
Single-page application served directly by FastAPI.
Provides light-themed, calm, inspectable scientific visualization across all 3 environments:
1. Unknown Machine (Hero Demo)
2. Software Explorer (State Machine & Regression Hunt)
3. Epistemic NPC World (Private Beliefs, Rumour Diffusion, and Curiosity)
"""

ACRE_HTML_UI = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>ACRE LAB — Active Epistemic Discovery</title>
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
      --success: #10b981;
      --success-bg: #ecfdf5;
      --warning: #f59e0b;
      --warning-bg: #fffbeb;
      --danger: #ef4444;
      --danger-bg: #fef2f2;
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
    }

    /* Top Navigation Bar */
    header {
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding: 0 24px;
      height: 60px;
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
      gap: 4px;
    }
    .nav-tab {
      padding: 8px 14px;
      font-size: 0.85rem;
      font-weight: 500;
      color: var(--text-muted);
      border-radius: var(--radius);
      cursor: pointer;
      text-decoration: none;
      transition: all 0.15s ease;
    }
    .nav-tab:hover { background: var(--surface-subtle); color: var(--text); }
    .nav-tab.active { background: var(--primary-light); color: var(--primary); font-weight: 600; }

    .header-actions {
      display: flex;
      align-items: center;
      gap: 12px;
    }
    .dev-toggle {
      font-size: 0.75rem;
      font-family: var(--mono);
      display: flex;
      align-items: center;
      gap: 6px;
      color: var(--text-muted);
      background: var(--surface-subtle);
      padding: 4px 10px;
      border-radius: var(--radius-sm);
      border: 1px solid var(--border);
      cursor: pointer;
    }
    .dev-toggle.on { background: #e0e7ff; color: var(--accent); border-color: #c7d2fe; }

    /* Main Container */
    main {
      max-width: 1400px;
      margin: 0 auto;
      padding: 24px;
    }

    /* Views */
    .view-container { display: none; }
    .view-container.active { display: block; }

    /* Landing View */
    .hero-section {
      text-align: center;
      padding: 50px 20px 40px;
      max-width: 800px;
      margin: 0 auto;
    }
    .hero-tag {
      font-family: var(--mono);
      font-size: 0.75rem;
      color: var(--primary);
      background: var(--primary-light);
      display: inline-block;
      padding: 4px 12px;
      border-radius: 9999px;
      font-weight: 600;
      margin-bottom: 16px;
    }
    .hero-heading {
      font-size: 2.25rem;
      font-weight: 700;
      color: var(--text);
      letter-spacing: -0.02em;
      margin-bottom: 12px;
    }
    .hero-sub {
      font-size: 1.05rem;
      color: var(--text-muted);
      line-height: 1.6;
      margin-bottom: 36px;
    }
    .experiment-cards {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 20px;
      margin-top: 20px;
    }
    .exp-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 24px;
      text-align: left;
      cursor: pointer;
      transition: all 0.2s ease;
      box-shadow: var(--shadow-sm);
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }
    .exp-card:hover {
      border-color: var(--primary);
      transform: translateY(-2px);
      box-shadow: var(--shadow);
    }
    .exp-card-badge {
      font-family: var(--mono);
      font-size: 0.7rem;
      font-weight: 600;
      padding: 2px 8px;
      border-radius: 4px;
      display: inline-block;
      margin-bottom: 12px;
    }
    .badge-um { background: #fef3c7; color: #b45309; }
    .badge-sw { background: #e0e7ff; color: #4338ca; }
    .badge-npc { background: #ecfdf5; color: #047857; }
    .exp-title { font-size: 1.15rem; font-weight: 600; margin-bottom: 8px; }
    .exp-desc { font-size: 0.85rem; color: var(--text-muted); line-height: 1.5; margin-bottom: 20px; }
    .exp-btn {
      font-size: 0.85rem;
      font-weight: 600;
      color: var(--primary);
      display: flex;
      align-items: center;
      gap: 4px;
    }

    /* Dashboard Layout */
    .dashboard-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 20px;
      margin-bottom: 20px;
    }
    .panel {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 20px;
      box-shadow: var(--shadow-sm);
    }
    .panel-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 16px;
      padding-bottom: 10px;
      border-bottom: 1px solid var(--surface-subtle);
    }
    .panel-title {
      font-size: 0.95rem;
      font-weight: 600;
      color: var(--text);
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .budget-indicator {
      font-family: var(--mono);
      font-size: 0.8rem;
      background: var(--surface-subtle);
      padding: 4px 10px;
      border-radius: var(--radius-sm);
      font-weight: 500;
    }

    /* Controls Bar */
    .controls-bar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 12px 20px;
      margin-bottom: 20px;
    }
    .btn-group { display: flex; gap: 8px; align-items: center; }
    .btn {
      padding: 8px 14px;
      border-radius: var(--radius-sm);
      font-size: 0.85rem;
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
    .btn-primary { background: var(--primary); color: #fff; border-color: var(--primary); }
    .btn-primary:hover { background: var(--primary-hover); border-color: var(--primary-hover); }
    .btn-sm { padding: 4px 8px; font-size: 0.75rem; }

    /* Black Box / Machine Visualizer */
    .circuit-box {
      border: 2px dashed #cbd5e1;
      border-radius: var(--radius);
      padding: 24px;
      background: #fafaf9;
      position: relative;
      min-height: 280px;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }
    .pins-column {
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .pin-row {
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .pin-btn {
      font-family: var(--mono);
      font-size: 0.85rem;
      font-weight: 600;
      width: 70px;
      padding: 6px 10px;
      border-radius: var(--radius-sm);
      border: 1px solid var(--border);
      background: var(--surface);
      cursor: pointer;
      display: flex;
      justify-content: space-between;
    }
    .pin-btn.pin-high { background: #dcfce7; border-color: #86efac; color: #166534; }
    .pin-out {
      font-family: var(--mono);
      font-size: 0.85rem;
      font-weight: 600;
      padding: 6px 12px;
      border-radius: var(--radius-sm);
      border: 1px solid var(--border);
      background: #f1f5f9;
      color: #64748b;
    }
    .pin-out.active { background: #fef08a; border-color: #facc15; color: #854d0e; }
    .mystery-core {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 20px 30px;
      text-align: center;
      box-shadow: var(--shadow-sm);
    }

    /* Beliefs & Hypotheses Cards */
    .card-list { display: flex; flex-direction: column; gap: 8px; max-height: 320px; overflow-y: auto; }
    .belief-item {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 8px 12px;
      background: var(--surface-subtle);
      border-radius: var(--radius-sm);
      font-size: 0.85rem;
    }
    .badge {
      font-family: var(--mono);
      font-size: 0.7rem;
      font-weight: 600;
      padding: 2px 6px;
      border-radius: 4px;
    }
    .badge-TRUE { background: var(--success-bg); color: var(--success); }
    .badge-FALSE { background: var(--surface-subtle); color: var(--text-muted); }
    .badge-UNKNOWN { background: #f3f4f6; color: #9ca3af; }
    .badge-CONFLICT { background: var(--danger-bg); color: var(--danger); animation: pulse 1.5s infinite; }
    @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.6; } }

    .hyp-item {
      padding: 10px;
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      background: var(--surface);
      font-size: 0.82rem;
    }
    .hyp-header { display: flex; justify-content: space-between; margin-bottom: 4px; font-weight: 600; }
    .priority-HIGH { color: #dc2626; }
    .priority-MEDIUM { color: #d97706; }
    .priority-LOW { color: #2563eb; }

    /* Next Best Experiment Card */
    .voi-card {
      background: linear-gradient(to right, #f0f9ff, #e0f2fe);
      border: 1px solid #bae6fd;
      border-radius: var(--radius);
      padding: 16px;
      margin-bottom: 16px;
    }
    .voi-title { font-weight: 600; font-size: 1rem; color: #0369a1; margin-bottom: 6px; }
    .voi-meta { font-size: 0.8rem; color: #0c4a6e; display: flex; gap: 16px; margin-bottom: 8px; font-family: var(--mono); }
    .voi-rationale { font-size: 0.82rem; color: #334155; }

    /* Section 49 Narrative Expose */
    .explain-panel {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 20px;
      margin-top: 20px;
    }
    .explain-grid {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 16px;
      margin-top: 12px;
    }
    .explain-block {
      background: var(--surface-subtle);
      border-radius: var(--radius-sm);
      padding: 12px;
      font-size: 0.82rem;
    }
    .explain-label {
      font-family: var(--mono);
      font-size: 0.72rem;
      font-weight: 600;
      color: var(--primary);
      text-transform: uppercase;
      margin-bottom: 4px;
    }

    /* Modal / Reveal Mode */
    .modal-overlay {
      display: none;
      position: fixed;
      inset: 0;
      background: rgba(15, 23, 42, 0.4);
      z-index: 100;
      align-items: center;
      justify-content: center;
    }
    .modal-overlay.active { display: flex; }
    .modal-card {
      background: var(--surface);
      border-radius: var(--radius);
      padding: 24px;
      max-width: 700px;
      width: 90%;
      max-height: 85vh;
      overflow-y: auto;
      box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.1);
    }
  </style>
</head>
<body>

  <header>
    <div class="logo-group">
      <span class="logo-badge">ACRE</span>
      <span class="logo-title">ACRE LAB</span>
    </div>
    <div class="nav-tabs">
      <a class="nav-tab active" onclick="switchView('landing')">Home</a>
      <a class="nav-tab" onclick="switchView('unknown_machine')">1. Unknown Machine</a>
      <a class="nav-tab" onclick="switchView('software')">2. Software Explorer</a>
      <a class="nav-tab" onclick="switchView('npc_world')">3. Epistemic NPC World</a>
      <a class="nav-tab" onclick="switchView('dashboard')">Cross-Demo Dashboard</a>
      <a class="nav-tab" href="/acre/learning" style="color: #0284c7; font-weight: 600;">Pre-Minecraft Learning</a>
      <a class="nav-tab" href="/acre/arena" style="color: #6366f1; font-weight: 600;">Live Arena &rarr;</a>
      <a class="nav-tab" href="/acre/benchmarks" style="color: #2563eb; font-weight: 600;">Benchmark Lab &rarr;</a>
    </div>
    <div class="header-actions">
      <div id="devModeBtn" class="dev-toggle" onclick="toggleDevMode()">
        <span>DEV MODE</span>
      </div>
    </div>
  </header>

  <main>

    <!-- LANDING VIEW -->
    <div id="view-landing" class="view-container active">
      <div class="hero-section">
        <span class="hero-tag">AUTONOMOUS EPISTEMIC DISCOVERY</span>
        <h1 class="hero-heading">Active discovery in worlds you do not fully know.</h1>
        <p class="hero-sub">
          <strong>Know what you know. Represent what you don't. Test what matters most.</strong><br>
          A single epistemic core powering autonomous mechanics discovery, state exploration, and multi-agent perspectives.
        </p>

        <div class="experiment-cards">
          <div class="exp-card" onclick="startDemo('unknown_machine')">
            <div>
              <span class="exp-card-badge badge-um">HERO EXPERIMENT</span>
              <h2 class="exp-title">Unknown Machine</h2>
              <p class="exp-desc">
                Discover completely unknown non-linear mechanics with zero semantic shortcuts. Pure active experimentation using VOI.
              </p>
            </div>
            <div class="exp-btn">Launch Machine →</div>
          </div>

          <div class="exp-card" onclick="startDemo('software')">
            <div>
              <span class="exp-card-badge badge-sw">SYSTEM EXPLORATION</span>
              <h2 class="exp-title">Software Explorer</h2>
              <p class="exp-desc">
                Explore unknown application state machines, uncover hidden business rules, and hunt regressions between versions.
              </p>
            </div>
            <div class="exp-btn">Explore Software →</div>
          </div>

          <div class="exp-card" onclick="startDemo('npc_world')">
            <div>
              <span class="exp-card-badge badge-npc">MULTI-AGENT EPISTEMICS</span>
              <h2 class="exp-title">Epistemic NPC World</h2>
              <p class="exp-desc">
                Agents with private beliefs, rumours, trust metadata, and curiosity. Contradictions resolved without omniscient shortcuts.
              </p>
            </div>
            <div class="exp-btn">Enter World →</div>
          </div>
        </div>
      </div>
    </div>

    <!-- 1. UNKNOWN MACHINE VIEW -->
    <div id="view-unknown_machine" class="view-container">
      <div class="controls-bar">
        <div class="btn-group">
          <span style="font-weight: 600; font-size: 0.9rem;">Preset:</span>
          <select id="umPresetSelect" class="btn" onchange="initUnknownMachine()">
            <option value="Hidden Inhibitor">Hidden Inhibitor</option>
            <option value="Simple Logic">Simple Logic</option>
            <option value="Multi-Hop Machine">Multi-Hop Machine</option>
            <option value="Stateful Toggle">Stateful Toggle</option>
            <option value="Conditional Trap">Conditional Trap</option>
            <option value="Adversarial Mystery">Adversarial Mystery</option>
          </select>
          <span style="font-size: 0.8rem; color: var(--text-muted); font-family: var(--mono); margin-left: 8px;">Seed: <span id="umSeedText">42</span></span>
        </div>
        <div class="btn-group">
          <button class="btn btn-primary" onclick="stepSession()"><span id="stepIcon">▶</span> Auto Step</button>
          <button class="btn" onclick="runUntilBudget()">Run to Budget</button>
          <button class="btn" onclick="openHumanChallenge()">Human Challenge</button>
          <button class="btn" onclick="revealMachine()">Reveal Machine</button>
          <button class="btn" onclick="resetCurrentSession()">Reset</button>
        </div>
      </div>

      <div class="dashboard-grid">
        <!-- Machine Visualizer -->
        <div class="panel">
          <div class="panel-header">
            <span class="panel-title">Physical Circuit Visualizer</span>
            <span id="umBudgetBadge" class="budget-indicator">Budget: 0 / 20</span>
          </div>

          <div class="circuit-box">
            <div class="pins-column" id="umInputPins">
              <!-- Inputs X1..X5 rendered via JS -->
            </div>

            <div class="mystery-core">
              <div style="font-size: 1.5rem; margin-bottom: 4px;">⚙️</div>
              <strong style="font-size: 0.9rem;">BLACK BOX CORE</strong>
              <div style="font-size: 0.75rem; color: var(--text-muted); font-family: var(--mono); margin-top: 4px;">
                T=4 Recurrent GNN + Belnap Lattice
              </div>
            </div>

            <div class="pins-column" id="umOutputPins">
              <!-- Outputs Y1..Y3 rendered via JS -->
            </div>
          </div>

          <div style="margin-top: 14px; font-size: 0.8rem; color: var(--text-muted);">
            Tip: Click any input pin (X1–X5) to execute a manual intervention and observe output changes.
          </div>
        </div>

        <!-- Beliefs & VOI Recommendation -->
        <div class="panel">
          <div class="panel-header">
            <span class="panel-title">Active Epistemic State</span>
            <span id="umRulesBadge" class="budget-indicator">0 Verified Rules</span>
          </div>

          <!-- Top VOI Action -->
          <div class="voi-card" id="umVoiBox">
            <div class="voi-title">Next Best Experiment: <span id="umRecAction">Evaluating...</span></div>
            <div class="voi-meta">
              <span>Expected VOI: <strong id="umRecVoi">-</strong></span>
              <span>Cost: <strong id="umRecCost">1</strong></span>
              <span>Distinguishes: <strong id="umRecDist">-</strong></span>
            </div>
            <div class="voi-rationale" id="umRecRationale">-</div>
            <div style="margin-top: 10px;">
              <button class="btn btn-primary btn-sm" onclick="executeRecommendedAction()">Execute Recommended Test</button>
            </div>
          </div>

          <!-- Current Hypotheses -->
          <div style="font-weight: 600; font-size: 0.85rem; margin-bottom: 8px;">Hypothesis Ledger (Ranked)</div>
          <div class="card-list" id="umHypothesesList">
            <div style="color: var(--text-muted); font-size: 0.8rem;">No hypotheses generated yet.</div>
          </div>
        </div>
      </div>

      <!-- Section 49 Narrative Expose -->
      <div class="explain-panel">
        <div style="font-weight: 600; font-size: 0.9rem; margin-bottom: 4px;">Structured Epistemic Narrative (Section 49 Expose)</div>
        <div style="font-size: 0.8rem; color: var(--text-muted);">Authoritative provenance generated directly from machine-readable state:</div>
        <div class="explain-grid" id="umExplainGrid">
          <!-- 8 Blocks rendered via JS -->
        </div>
      </div>
    </div>

    <!-- 2. SOFTWARE EXPLORER VIEW -->
    <div id="view-software" class="view-container">
      <div class="controls-bar">
        <div class="btn-group">
          <span style="font-weight: 600; font-size: 0.9rem;">App Target:</span>
          <select id="swPresetSelect" class="btn" onchange="initSoftwareExplorer()">
            <option value="Authentication">Authentication System</option>
            <option value="Shopping Cart">Shopping Cart Engine</option>
            <option value="Feature Flags">Feature Flags & Bug Hunt</option>
            <option value="Regression Hunt">Regression Hunt (Version A vs B)</option>
          </select>
        </div>
        <div class="btn-group">
          <button class="btn btn-primary" onclick="stepSession()">Auto Step</button>
          <button class="btn" onclick="runUntilBudget()">Explore to Budget</button>
          <button class="btn" onclick="resetCurrentSession()">Reset</button>
        </div>
      </div>

      <div class="dashboard-grid">
        <div class="panel">
          <div class="panel-header">
            <span class="panel-title">Application State Machine</span>
            <span id="swStateBadge" class="budget-indicator">State: INITIAL</span>
          </div>
          <div style="padding: 16px; background: var(--surface-subtle); border-radius: var(--radius-sm); margin-bottom: 16px;">
            <div style="font-size: 0.85rem; font-weight: 600;">Discovered States (<span id="swDiscoveredCount">0</span>):</div>
            <div id="swDiscoveredTags" style="display: flex; gap: 8px; flex-wrap: wrap; margin-top: 8px;"></div>
          </div>
          <div style="font-size: 0.85rem; font-weight: 600; margin-bottom: 8px;">Permissible Application Actions:</div>
          <div id="swActionsGrid" style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px;"></div>
        </div>

        <div class="panel">
          <div class="panel-header">
            <span class="panel-title">Transition & Regression Tracker</span>
            <span id="swRegBadge" class="budget-indicator">0 Regressions</span>
          </div>
          <div class="card-list" id="swTransitionList">
            <div style="color: var(--text-muted); font-size: 0.8rem;">No transitions observed yet.</div>
          </div>
        </div>
      </div>

      <div class="explain-panel">
        <div style="font-weight: 600; font-size: 0.9rem; margin-bottom: 4px;">Section 49 Exploration Narrative</div>
        <div class="explain-grid" id="swExplainGrid"></div>
      </div>
    </div>

    <!-- 3. EPISTEMIC NPC WORLD VIEW -->
    <div id="view-npc_world" class="view-container">
      <div class="controls-bar">
        <div class="btn-group">
          <span style="font-weight: 600; font-size: 0.9rem;">Scenario:</span>
          <select id="npcPresetSelect" class="btn" onchange="initNPCWorld()">
            <option value="Missing Package">Missing Package</option>
            <option value="Conflicting Witnesses">Conflicting Witnesses</option>
            <option value="Rumour Chain">Rumour Chain</option>
            <option value="False Accusation">False Accusation</option>
            <option value="Hidden Witness">Hidden Witness</option>
          </select>
          <span style="font-weight: 600; font-size: 0.9rem; margin-left: 12px;">Active NPC:</span>
          <select id="npcCharSelect" class="btn" onchange="switchNPCCharacter()">
            <option value="Alice">Alice (Security)</option>
            <option value="Bob">Bob (Logistics)</option>
            <option value="Charlie">Charlie (Clerk)</option>
            <option value="Diana">Diana (Sysadmin)</option>
          </select>
        </div>
        <div class="btn-group">
          <button class="btn btn-primary" onclick="stepSession()">Curiosity Step</button>
          <button class="btn" onclick="toggleOmniscientView()">Show True World</button>
          <button class="btn" onclick="resetCurrentSession()">Reset</button>
        </div>
      </div>

      <div class="dashboard-grid">
        <!-- Private Perspective -->
        <div class="panel">
          <div class="panel-header">
            <span class="panel-title">Private Epistemic Model: <span id="npcActiveName">Alice</span></span>
            <span id="npcConflictBadge" class="budget-indicator">0 Conflicts</span>
          </div>

          <div style="margin-bottom: 14px;">
            <div style="font-size: 0.8rem; font-weight: 600; color: #166534; margin-bottom: 4px;">KNOWS (Confirmed Belnap Truth):</div>
            <div id="npcKnowsList" style="font-size: 0.8rem; color: #334155;">-</div>
          </div>

          <div style="margin-bottom: 14px;">
            <div style="font-size: 0.8rem; font-weight: 600; color: #b45309; margin-bottom: 4px;">SUSPECTS (Active Hypotheses):</div>
            <div id="npcSuspectsList" style="font-size: 0.8rem; color: #334155;">-</div>
          </div>

          <div style="margin-bottom: 14px;">
            <div style="font-size: 0.8rem; font-weight: 600; color: #dc2626; margin-bottom: 4px;">CONFLICTS (Contradictory Sensors/Witnesses):</div>
            <div id="npcConflictsList" style="font-size: 0.8rem; color: #334155;">None</div>
          </div>

          <div style="font-size: 0.85rem; font-weight: 600; margin-bottom: 8px;">Available Curiosity Actions:</div>
          <div id="npcActionsList" class="card-list"></div>
        </div>

        <!-- Rumour Diffusion & Multi-Agent Network -->
        <div class="panel">
          <div class="panel-header">
            <span class="panel-title">Social Information Diffusion & Rumours</span>
            <span class="budget-indicator">Trust Network</span>
          </div>
          <div class="card-list" id="npcDiffusionList">
            <div style="color: var(--text-muted); font-size: 0.8rem;">No statements shared yet.</div>
          </div>
          <div id="npcTrueWorldBox" style="display: none; margin-top: 16px; padding: 12px; background: #fef2f2; border: 1px solid #fecaca; border-radius: 4px;">
            <strong style="color: #991b1b; font-size: 0.8rem;">DEVELOPER DEBUG: TRUE WORLD STATE</strong>
            <pre id="npcTrueWorldContent" style="font-size: 0.75rem; margin-top: 6px;"></pre>
          </div>
        </div>
      </div>

      <div class="explain-panel">
        <div style="font-weight: 600; font-size: 0.9rem; margin-bottom: 4px;">Section 49 Curiosity Narrative</div>
        <div class="explain-grid" id="npcExplainGrid"></div>
      </div>
    </div>

    <!-- 4. CROSS-DEMO DASHBOARD VIEW -->
    <div id="view-dashboard" class="view-container">
      <div class="panel">
        <div class="panel-header">
          <span class="panel-title">Cross-Demo Discovery Comparison</span>
          <button class="btn btn-sm" onclick="loadCrossDemoMetrics()">Refresh</button>
        </div>
        <div id="crossDemoContent" style="padding: 10px;">Loading metrics...</div>
      </div>
    </div>

  </main>

  <!-- REVEAL MODAL -->
  <div id="revealModal" class="modal-overlay">
    <div class="modal-card">
      <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px;">
        <h3 style="font-size: 1.1rem; font-weight: 700;">Reveal True Machine Mechanics</h3>
        <button class="btn btn-sm" onclick="closeModal('revealModal')">✕ Close</button>
      </div>
      <div id="revealModalBody">Loading reveal data...</div>
    </div>
  </div>

  <script>
    let currentSessionId = null;
    let currentEnvironment = "unknown_machine";
    let devMode = false;

    // View Switching
    function switchView(viewName) {
      document.querySelectorAll(".view-container").forEach(el => el.classList.remove("active"));
      document.querySelectorAll(".nav-tab").forEach(el => el.classList.remove("active"));

      const target = document.getElementById("view-" + viewName);
      if (target) target.classList.add("active");

      // Highlight tab
      const tabs = document.querySelectorAll(".nav-tab");
      tabs.forEach(t => {
        if (t.innerText.toLowerCase().includes(viewName.replace("_", " "))) t.classList.add("active");
      });

      if (viewName === "unknown_machine" && !currentSessionId) initUnknownMachine();
      else if (viewName === "software" && (!currentSessionId || currentEnvironment !== "software")) initSoftwareExplorer();
      else if (viewName === "npc_world" && (!currentSessionId || currentEnvironment !== "npc_world")) initNPCWorld();
      else if (viewName === "dashboard") loadCrossDemoMetrics();
    }

    function startDemo(envName) {
      switchView(envName);
    }

    function toggleDevMode() {
      devMode = !devMode;
      document.getElementById("devModeBtn").classList.toggle("on", devMode);
      if (currentSessionId) refreshCurrentSession();
    }

    // --- API Calls ---
    async function apiCall(endpoint, method = "GET", body = null) {
      const opts = { method, headers: { "Content-Type": "application/json" } };
      if (body) opts.body = JSON.stringify(body);
      const res = await fetch("/api" + endpoint, opts);
      if (!res.ok) throw new Error("API error: " + res.statusText);
      return await res.json();
    }

    // --- Initialize Unknown Machine ---
    async function initUnknownMachine() {
      currentEnvironment = "unknown_machine";
      const preset = document.getElementById("umPresetSelect").value;
      const res = await apiCall(`/environments/unknown-machine?preset=${encodeURIComponent(preset)}&seed=42&budget=20`, "POST");
      currentSessionId = res.session_id;
      document.getElementById("umSeedText").innerText = res.seed;
      renderUnknownMachineState(res.initial_state);
    }

    // --- Initialize Software Explorer ---
    async function initSoftwareExplorer() {
      currentEnvironment = "software";
      const preset = document.getElementById("swPresetSelect").value;
      const isDiff = (preset === "Regression Hunt");
      const res = await apiCall(`/environments/software?preset=${encodeURIComponent(preset)}&differential_mode=${isDiff}&seed=42&budget=20`, "POST");
      currentSessionId = res.session_id;
      renderSoftwareState(res.initial_state);
    }

    // --- Initialize NPC World ---
    async function initNPCWorld() {
      currentEnvironment = "npc_world";
      const preset = document.getElementById("npcPresetSelect").value;
      const char = document.getElementById("npcCharSelect").value;
      const res = await apiCall(`/environments/npc-world?preset=${encodeURIComponent(preset)}&character=${encodeURIComponent(char)}&seed=42&budget=20`, "POST");
      currentSessionId = res.session_id;
      renderNPCState(res.initial_state);
    }

    async function switchNPCCharacter() {
      const char = document.getElementById("npcCharSelect").value;
      if (!currentSessionId) return;
      const state = await apiCall(`/environments/npc-world/${currentSessionId}/select-character?character_name=${encodeURIComponent(char)}`, "POST");
      renderNPCState(state);
    }

    // --- Execution Controls ---
    async function stepSession() {
      if (!currentSessionId) return;
      const res = await apiCall(`/sessions/${currentSessionId}/step`, "POST");
      if (currentEnvironment === "unknown_machine") renderUnknownMachineState(res.session_state);
      else if (currentEnvironment === "software") renderSoftwareState(res.session_state);
      else if (currentEnvironment === "npc_world") renderNPCState(res.session_state);
    }

    async function executeRecommendedAction() {
      if (!currentSessionId) return;
      stepSession();
    }

    async function executeManualAction(act) {
      if (!currentSessionId) return;
      const res = await apiCall(`/sessions/${currentSessionId}/action`, "POST", {
        action_id: act.id,
        action_type: act.action_type,
        target: act.target,
        parameters: act.parameters || {},
        cost: act.cost || 1
      });
      if (currentEnvironment === "unknown_machine") renderUnknownMachineState(res.session_state);
      else if (currentEnvironment === "software") renderSoftwareState(res.session_state);
      else if (currentEnvironment === "npc_world") renderNPCState(res.session_state);
    }

    async function runUntilBudget() {
      for (let i = 0; i < 20; i++) {
        const state = await apiCall(`/sessions/${currentSessionId}/state`);
        if (state.is_finished) break;
        await stepSession();
      }
    }

    async function resetCurrentSession() {
      if (!currentSessionId) return;
      const state = await apiCall(`/sessions/${currentSessionId}/reset`, "POST");
      if (currentEnvironment === "unknown_machine") renderUnknownMachineState(state);
      else if (currentEnvironment === "software") renderSoftwareState(state);
      else if (currentEnvironment === "npc_world") renderNPCState(state);
    }

    async function refreshCurrentSession() {
      if (!currentSessionId) return;
      const state = await apiCall(`/sessions/${currentSessionId}/state`);
      if (currentEnvironment === "unknown_machine") renderUnknownMachineState(state);
      else if (currentEnvironment === "software") renderSoftwareState(state);
      else if (currentEnvironment === "npc_world") renderNPCState(state);
    }

    // --- Renderers ---
    function renderUnknownMachineState(state) {
      document.getElementById("umBudgetBadge").innerText = `Budget: ${state.budget_spent} / ${state.budget_limit}`;
      document.getElementById("umRulesBadge").innerText = `${state.accepted_rules.length} Verified Rules`;

      // Inputs X1..X5
      const inputsBox = document.getElementById("umInputPins");
      inputsBox.innerHTML = "";
      const pubInputs = state.public_environment_state.inputs || {};
      for (const [pin, val] of Object.entries(pubInputs)) {
        inputsBox.innerHTML += `
          <div class="pin-row">
            <button class="pin-btn ${val ? 'pin-high' : ''}" onclick="togglePin('${pin}', ${val})">
              <span>${pin}</span><span>${val}</span>
            </button>
          </div>`;
      }

      // Outputs Y1..Y3
      const outputsBox = document.getElementById("umOutputPins");
      outputsBox.innerHTML = "";
      const pubOutputs = state.public_environment_state.outputs || {};
      for (const [pin, val] of Object.entries(pubOutputs)) {
        outputsBox.innerHTML += `
          <div class="pin-row">
            <span class="pin-out ${val ? 'active' : ''}">${pin}: ${val}</span>
          </div>`;
      }

      // VOI Box
      if (state.recommended_action) {
        document.getElementById("umRecAction").innerText = `${state.recommended_action.action_type.toUpperCase()} on ${state.recommended_action.target}`;
        document.getElementById("umRecVoi").innerText = state.recommended_action.expected_voi;
        document.getElementById("umRecCost").innerText = state.recommended_action.cost;
        document.getElementById("umRecDist").innerText = (state.recommended_action.distinguishes_hypotheses || []).length + " hypotheses";
        document.getElementById("umRecRationale").innerText = state.recommended_action.rationale;
      } else {
        document.getElementById("umRecAction").innerText = "Discovery Complete / Budget Reached";
      }

      // Hypotheses
      const hypBox = document.getElementById("umHypothesesList");
      hypBox.innerHTML = "";
      state.hypotheses.slice(0, 8).forEach(h => {
        hypBox.innerHTML += `
          <div class="hyp-item">
            <div class="hyp-header">
              <span>${h.id} (${h.relation_type})</span>
              <span class="priority-${h.proposal_priority}">${h.proposal_priority}</span>
            </div>
            <div style="font-size: 0.75rem; color: var(--text-muted);">${h.description}</div>
            <div style="font-size: 0.7rem; color: var(--text-muted); margin-top: 4px;">
              Matches: ${h.empirical_support} | Violations: ${h.empirical_counterexamples}
            </div>
          </div>`;
      });

      renderExplainGrid("umExplainGrid", state.explanation);
    }

    function togglePin(pin, currentVal) {
      executeManualAction({
        id: `act_set_${pin}_${1 - currentVal}`,
        action_type: "set_input",
        target: pin,
        parameters: { value: 1 - currentVal },
        cost: 1
      });
    }

    function renderSoftwareState(state) {
      document.getElementById("swStateBadge").innerText = `State: ${state.public_environment_state.current_state}`;
      const disc = state.public_environment_state.discovered_states || [];
      document.getElementById("swDiscoveredCount").innerText = disc.length;

      const tags = document.getElementById("swDiscoveredTags");
      tags.innerHTML = disc.map(s => `<span class="badge badge-TRUE">${s}</span>`).join(" ");

      const regCount = state.public_environment_state.detected_regressions_count || 0;
      document.getElementById("swRegBadge").innerText = `${regCount} Regressions Found`;

      // Actions
      const actsGrid = document.getElementById("swActionsGrid");
      actsGrid.innerHTML = "";
      state.available_actions.forEach(a => {
        actsGrid.innerHTML += `
          <button class="btn btn-sm" onclick='executeManualAction(${JSON.stringify(a)})'>
            ${a.target} (cost: ${a.cost})
          </button>`;
      });

      // Transitions
      const transList = document.getElementById("swTransitionList");
      transList.innerHTML = "";
      const trans = state.public_environment_state.discovered_transitions || [];
      trans.forEach(t => {
        transList.innerHTML += `
          <div class="belief-item">
            <span><strong>${t.from}</strong> ──[${t.action}]──► <strong>${t.to}</strong></span>
          </div>`;
      });

      renderExplainGrid("swExplainGrid", state.explanation);
    }

    function renderNPCState(state) {
      const activeChar = state.public_environment_state.selected_npc || "Alice";
      document.getElementById("npcActiveName").innerText = activeChar;

      const p = state.public_environment_state.selected_npc_perspective || {};
      document.getElementById("npcKnowsList").innerText = (p.knows && p.knows.length) ? p.knows.join(", ") : "No confirmed truths yet";
      document.getElementById("npcSuspectsList").innerText = (p.suspects && p.suspects.length) ? p.suspects.join("; ") : "No active suspicions";

      const confs = p.conflicts || [];
      document.getElementById("npcConflictBadge").innerText = `${confs.length} Conflicts`;
      document.getElementById("npcConflictsList").innerText = confs.length ? confs.join(", ") : "None";

      // Curiosity Actions
      const actBox = document.getElementById("npcActionsList");
      actBox.innerHTML = "";
      state.available_actions.slice(0, 6).forEach(a => {
        actBox.innerHTML += `
          <div class="belief-item">
            <span><strong>${a.action_type}</strong>: ${a.target} (Cost: ${a.cost})</span>
            <button class="btn btn-sm btn-primary" onclick='executeManualAction(${JSON.stringify(a)})'>Investigate</button>
          </div>`;
      });

      // Diffusion / Rumours
      const diffList = document.getElementById("npcDiffusionList");
      diffList.innerHTML = "";
      const diffs = state.public_environment_state.diffusion_records || [];
      diffs.forEach(d => {
        diffList.innerHTML += `
          <div class="hyp-item">
            <div style="font-weight: 600;">"${d.fact}"</div>
            <div style="font-size: 0.75rem; color: var(--text-muted);">Origin: ${d.original_source} | Hops: ${d.hop_count} | Holder: ${d.current_holder}</div>
            <div style="font-size: 0.7rem; font-family: var(--mono); color: #4338ca; margin-top: 4px;">Chain: ${d.provenance_chain.join(" → ")}</div>
          </div>`;
      });

      renderExplainGrid("npcExplainGrid", state.explanation);
    }

    function renderExplainGrid(gridId, exp) {
      if (!exp) return;
      const el = document.getElementById(gridId);
      el.innerHTML = `
        <div class="explain-block"><div class="explain-label">1. WHAT I OBSERVED</div>${exp.what_i_observed}</div>
        <div class="explain-block"><div class="explain-label">2. WHAT I CURRENTLY KNOW</div>${exp.what_i_currently_know}</div>
        <div class="explain-block"><div class="explain-label">3. WHAT I SUSPECT</div>${exp.what_i_suspect}</div>
        <div class="explain-block"><div class="explain-label">4. WHY I SUSPECT IT</div>${exp.why_i_suspect_it}</div>
        <div class="explain-block"><div class="explain-label">5. WHAT I CANNOT YET DETERMINE</div>${exp.what_i_cannot_yet_determine}</div>
        <div class="explain-block"><div class="explain-label">6. RECOMMENDED TEST</div>${exp.what_test_would_be_most_useful_next}</div>
        <div class="explain-block"><div class="explain-label">7. WHY HIGH INFORMATION VALUE</div>${exp.why_that_test_has_high_information_value}</div>
        <div class="explain-block"><div class="explain-label">8. WHAT CHANGED</div>${exp.what_changed_after_the_test}</div>
      `;
    }

    async function revealMachine() {
      if (!currentSessionId) return;
      const res = await apiCall(`/environments/unknown-machine/${currentSessionId}/reveal`, "POST");
      const comp = res.comparison;
      const evalData = res.unseen_evaluation;

      let html = `
        <div style="padding: 10px; background: #ecfdf5; border: 1px solid #a7f3d0; border-radius: 4px; margin-bottom: 16px;">
          <h4 style="color: #065f46; font-size: 0.95rem;">Unseen Configuration Prediction Accuracy: <strong>${Math.round(evalData.prediction_accuracy * 100)}%</strong></h4>
          <p style="font-size: 0.8rem; color: #047857;">Correct predictions: ${evalData.correct_predictions} / ${evalData.total_predictions} across 8 test vectors.</p>
        </div>
        <h4 style="font-size: 0.9rem; margin-bottom: 8px;">Ground Truth Hidden Mechanics:</h4>
        <ul style="font-size: 0.85rem; padding-left: 20px; margin-bottom: 16px;">
      `;
      comp.true_rules_detailed.forEach(r => {
        html += `<li><strong>${r.mechanic_type}</strong>: ${r.description}</li>`;
      });
      html += `</ul><h4 style="font-size: 0.9rem; margin-bottom: 8px;">Correctly Recovered Mechanics (${comp.correct_mechanics.length}):</h4><ul style="font-size: 0.85rem; padding-left: 20px;">`;
      comp.correct_mechanics.forEach(c => {
        html += `<li>${c.mechanic} (Discovered: ${c.discovered_rule})</li>`;
      });
      html += `</ul>`;

      document.getElementById("revealModalBody").innerHTML = html;
      document.getElementById("revealModal").classList.add("active");
    }

    async function loadCrossDemoMetrics() {
      const data = await apiCall("/dashboard/overview");
      document.getElementById("crossDemoContent").innerHTML = `
        <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px;">
          <div class="panel">
            <h4>Unknown Machine</h4>
            <p>Active Sessions: ${data.environments.unknown_machine.active_sessions}</p>
            <p>Avg Info Gain / Cost: ${data.environments.unknown_machine.avg_info_gain_per_cost}</p>
            <p>Avg Discovered Rules: ${data.environments.unknown_machine.avg_rules_discovered}</p>
          </div>
          <div class="panel">
            <h4>Software Explorer</h4>
            <p>Active Sessions: ${data.environments.software_explorer.active_sessions}</p>
            <p>Avg Info Gain / Cost: ${data.environments.software_explorer.avg_info_gain_per_cost}</p>
            <p>Avg Discovered Rules: ${data.environments.software_explorer.avg_rules_discovered}</p>
          </div>
          <div class="panel">
            <h4>NPC World</h4>
            <p>Active Sessions: ${data.environments.npc_world.active_sessions}</p>
            <p>Avg Conflicts Detected: ${data.environments.npc_world.avg_conflicts_detected}</p>
            <p>Avg Curiosity Steps: ${data.environments.npc_world.avg_actions_taken}</p>
          </div>
        </div>
      `;
    }

    function toggleOmniscientView() {
      const box = document.getElementById("npcTrueWorldBox");
      if (box.style.display === "none") {
        box.style.display = "block";
        apiCall(`/sessions/${currentSessionId}/state`).then(s => {
          document.getElementById("npcTrueWorldContent").innerText = JSON.stringify(s.public_environment_state, null, 2);
        });
      } else {
        box.style.display = "none";
      }
    }

    function closeModal(id) {
      document.getElementById(id).classList.remove("active");
    }

    // Default initialization
    window.onload = () => {
      // Default view is landing
    };
  </script>
</body>
</html>
"""

from src.acre.ui.learning_dashboard import ACRE_LEARNING_HTML_UI
from src.acre.ui.arena_dashboard import ACRE_ARENA_HTML_UI

