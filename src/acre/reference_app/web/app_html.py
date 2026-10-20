"""HTML & JavaScript Single-Page Application for ACRE Generative UI Reference App (v7.0-GA).

Implements:
- 4 Primary Application Screens:
  1. Generative Workspace (multi-component dynamic layout, prompt input, conversational modifications)
  2. Component Library (searchable catalog of 100 components with props schemas and live previews)
  3. Developer Inspector (real-time pipeline breakdown, SVG canonical graph, DAG visualizer, latency)
  4. Scenario Gallery (30 diverse end-to-end runnable scenarios)
- Interactive Component Renderers for 100 components across 6 families
- State management and interaction event dispatching (toggle tasks, sort tables, step wizards, cart adjustments, timers, filters)
- Light/Dark theme switching adhering to Section 12 design specifications
"""

GENUI_REFERENCE_APP_HTML = r'''<!doctype html>
<html lang="en" class="light">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>ACRE · Generative UI Reference Application (v7.0-GA)</title>
  <style>
    :root {
      --bg: #f8fafc;
      --card-bg: #ffffff;
      --border: #e2e8f0;
      --text: #0f172a;
      --muted: #64748b;
      --accent: #4f46e5;
    }
    .dark {
      --bg: #0b0f19;
      --card-bg: #131b2e;
      --border: #1e293b;
      --text: #f8fafc;
      --muted: #94a3b8;
      --accent: #6366f1;
    }
    body { font-family: 'Inter', sans-serif; background-color: var(--bg); color: var(--text); }
    code, pre, .font-mono { font-family: 'JetBrains Mono', monospace; }
    .card-panel { background-color: var(--card-bg); border: 1px solid var(--border); }
    .tab-active { border-bottom: 2px solid var(--accent); color: var(--accent); font-weight: 700; }
  </style>
  <link rel="stylesheet" href="/api/genui/assets/components.css">
  <script src="/api/genui/assets/components.js"></script>
</head>
<body class="min-h-screen flex flex-col transition-colors duration-200">

  <!-- Top App Navigation Bar -->
  <header class="card-panel border-b border-slate-200 dark:border-slate-800 px-6 py-4 flex items-center justify-between sticky top-0 z-50 backdrop-blur bg-white/90 dark:bg-slate-900/90">
    <div class="flex items-center space-x-4">
      <div class="h-9 w-9 rounded-lg bg-indigo-600 flex items-center justify-center font-black text-white text-lg shadow-md shadow-indigo-500/20">
        a
      </div>
      <div>
        <div class="flex items-center gap-2">
          <h1 class="text-base font-bold tracking-tight">ACRE Generative UI</h1>
          <span class="px-2 py-0.5 rounded-full text-[10px] font-extrabold uppercase tracking-wider bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-400">
            v7.0-GA Reference App
          </span>
          <span class="px-2 py-0.5 rounded text-[10px] font-mono bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400">
            100 Universal Components
          </span>
        </div>
        <p class="text-xs text-slate-500 dark:text-slate-400">Universal Declarative Semantic UI with Zero-Parser Extensibility</p>
      </div>
    </div>

    <!-- Navigation Tabs -->
    <nav class="flex space-x-6 text-xs font-semibold text-slate-500 dark:text-slate-400">
      <button onclick="switchTab('workspace')" id="tab-btn-workspace" class="py-2 tab-active flex items-center gap-1.5">
        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2V6zM14 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2V6zM4 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2v-2zM14 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2v-2z"/></svg>
        Workspace
      </button>
      <button onclick="switchTab('library')" id="tab-btn-library" class="py-2 flex items-center gap-1.5">
        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10"/></svg>
        Components
      </button>
      <button onclick="switchTab('inspector')" id="tab-btn-inspector" class="py-2 flex items-center gap-1.5">
        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 20l4-16m4 4l4 4-4 4M6 16l-4-4 4-4"/></svg>
        Developer Inspector
      </button>
      <button onclick="switchTab('gallery')" id="tab-btn-gallery" class="py-2 flex items-center gap-1.5">
        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z"/></svg>
        Scenarios
      </button>
    </nav>

    <!-- Theme Toggle & Telemetry -->
    <div class="flex items-center space-x-4 text-xs font-mono">
      <a href="/genui/v2" id="genui-edge-link" class="text-xs" title="Open de nieuwe shadcn chat-playground">GenUI Edge ↗</a>
      <div class="hidden md:flex items-center gap-2 text-slate-500 dark:text-slate-400">
        <span class="h-2 w-2 rounded-full bg-emerald-500 animate-pulse"></span>
        <span>Local CPU (0.32 ms)</span>
      </div>
      <button onclick="toggleTheme()" class="p-1.5 rounded-lg border border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition">
        <svg id="theme-icon" class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M20.354 15.354A9 9 0 018.646 3.646 9.003 9.003 0 0012 21a9.003 9.003 0 008.354-5.646z"/></svg>
      </button>
    </div>
  </header>

  <!-- Main View Container -->
  <main class="flex-1 p-6 max-w-7xl w-full mx-auto space-y-6">

    <!-- ═══════════════════════════════════════════════════════════════════ -->
    <!-- SCREEN 1: GENERATIVE WORKSPACE -->
    <!-- ═══════════════════════════════════════════════════════════════════ -->
    <div id="screen-workspace" class="space-y-6">
      
      <!-- Prompt Input Card -->
      <div class="card-panel rounded-2xl p-5 shadow-sm space-y-4">
        <div class="flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
          <div class="relative flex-1">
            <input type="text" id="prompt-input" 
                   placeholder="Describe what you want to see (e.g. 'Show my tasks for today, add a calendar preview for tomorrow, and display a breakdown of my monthly expenses.')"
                   class="w-full bg-slate-50 dark:bg-slate-900/80 border border-slate-300 dark:border-slate-700 rounded-xl px-4 py-3 text-sm focus:outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 text-slate-900 dark:text-white placeholder-slate-400 font-sans"
                   onkeydown="if(event.key==='Enter') executePrompt();">
          </div>
          <button onclick="executePrompt()" id="generate-btn"
                  class="px-6 py-3 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs uppercase tracking-wider transition shadow-sm flex items-center justify-center gap-2">
            <span>Generate Interface</span>
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M14 5l7 7m0 0l-7 7m7-7H3"/></svg>
          </button>
        </div>

        <!-- Suggestion Pills -->
        <div class="flex flex-wrap items-center gap-2 text-xs">
          <span class="text-slate-400 font-medium">Try:</span>
          <button onclick="setPromptAndRun('Show my tasks for today, add a calendar preview for tomorrow, and display a breakdown of my monthly expenses.')"
                  class="px-2.5 py-1 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-indigo-50 dark:hover:bg-indigo-950/50 hover:text-indigo-600 transition">
            Tasks + Calendar + Expenses
          </button>
          <button onclick="setPromptAndRun('Toon mijn omzet van deze maand en vergelijk die met vorige maand')"
                  class="px-2.5 py-1 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-indigo-50 dark:hover:bg-indigo-950/50 hover:text-indigo-600 transition">
            Revenue KPI & Comparison (Dutch)
          </button>
          <button onclick="setPromptAndRun('Maak een boodschappenlijst met melk, brood en eieren')"
                  class="px-2.5 py-1 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-indigo-50 dark:hover:bg-indigo-950/50 hover:text-indigo-600 transition">
            Grocery Checklist
          </button>
          <button onclick="setPromptAndRun('Bar chart of cloud spend by category')"
                  class="px-2.5 py-1 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-indigo-50 dark:hover:bg-indigo-950/50 hover:text-indigo-600 transition">
            Cloud Spend Bar Chart
          </button>
        </div>
      </div>

      <!-- Error Notification Banner -->
      <div id="gen-error-banner" class="hidden p-4 rounded-xl bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-900 text-xs text-rose-700 dark:text-rose-300 flex items-center justify-between shadow-sm">
        <div class="flex items-center gap-2.5">
          <svg class="w-4 h-4 text-rose-500 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
          <span id="gen-error-message" class="font-medium">Error message</span>
        </div>
        <button onclick="document.getElementById('gen-error-banner').classList.add('hidden')" class="text-rose-400 hover:text-rose-600 font-bold px-2 text-base leading-none">&times;</button>
      </div>

      <!-- Execution Status Bar -->
      <div id="execution-status-bar" class="hidden flex items-center justify-between px-4 py-2.5 rounded-xl bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs font-mono text-slate-600 dark:text-slate-400">
        <div class="flex items-center gap-3">
          <span class="flex items-center gap-1.5 text-emerald-600 dark:text-emerald-400 font-bold">
            <span class="h-2 w-2 rounded-full bg-emerald-500"></span>
            <span id="stat-dag">DAG Valid</span>
          </span>
          <span>•</span>
          <span>Bound Components: <strong id="stat-components" class="text-slate-900 dark:text-white">3</strong></span>
          <span>•</span>
          <span>Polarity: <strong id="stat-polarity" class="text-slate-900 dark:text-white">POSITIVE</strong></span>
        </div>
        <div class="flex items-center gap-3">
          <span>Execution Latency: <strong id="stat-latency" class="text-indigo-600 dark:text-indigo-400">0.32 ms</strong></span>
          <button id="btn-toggle-editor-card" onclick="toggleDataEditorCard()" class="px-2.5 py-1 rounded-md text-[11px] font-semibold bg-indigo-50 dark:bg-indigo-950/60 hover:bg-indigo-100 dark:hover:bg-indigo-900 text-indigo-700 dark:text-indigo-300 border border-indigo-200/60 dark:border-indigo-800/60 transition flex items-center gap-1.5" title="Bekijk dataherkomst en pas eigenschappen aan">
            <span>✏️</span>
            <span>Data & Herkomst</span>
          </button>
        </div>
      </div>

      <!-- Data Provenance & Interactive Editor Card (Above Scene Canvas) -->
      <div id="data-editor-card" class="hidden card-panel rounded-2xl p-5 shadow-sm space-y-4 mb-6 border border-indigo-200/80 dark:border-indigo-800/80 bg-gradient-to-b from-indigo-50/20 via-white to-white dark:from-indigo-950/20 dark:via-slate-900 dark:to-slate-900 transition-all duration-200">
        <!-- Dynamically rendered by renderDataEditorCard -->
      </div>

      <!-- Dynamic Scene Container -->
      <div id="scene-canvas" class="grid grid-cols-1 md:grid-cols-12 gap-6">
        <!-- Components dynamically rendered here -->
      </div>

      <!-- Conversational Modification Bar -->
      <div id="conversational-bar" class="card-panel rounded-xl p-4 shadow-sm flex items-center gap-3">
        <div class="p-2 rounded-lg bg-indigo-50 dark:bg-indigo-950/50 text-indigo-600 dark:text-indigo-400">
          <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z"/></svg>
        </div>
        <input type="text" id="correction-input"
               placeholder="Make a conversational adjustment (e.g. 'Make the chart a bar chart instead', 'Remove the expense card', 'No, 13:30 is the reminder time')"
               class="flex-1 bg-transparent text-sm focus:outline-none text-slate-900 dark:text-white placeholder-slate-400 font-sans"
               onkeydown="if(event.key==='Enter') executeCorrection();">
        <button onclick="executeCorrection()"
                class="px-4 py-2 rounded-lg bg-slate-900 dark:bg-slate-100 text-white dark:text-slate-900 font-semibold text-xs hover:opacity-90 transition">
          Apply Update
        </button>
      </div>

    </div>

    <!-- ═══════════════════════════════════════════════════════════════════ -->
    <!-- SCREEN 2: COMPONENT LIBRARY (100 SCHEMAS) -->
    <!-- ═══════════════════════════════════════════════════════════════════ -->
    <div id="screen-library" class="space-y-6 hidden">
      <div class="library-heading flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div class="library-kicker"><i></i><span id="component-count">Component collection</span></div>
          <h2>Interactive components.</h2>
          <p>Interactive components for the interfaces you imagine. Explore a component, try its controls, and bring it into your workspace.</p>
        </div>
        <div class="flex items-center gap-3">
          <input type="text" id="lib-search" placeholder="Search components, props..." oninput="filterComponentLibrary()"
                 class="bg-slate-50 dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded-lg px-3 py-1.5 text-xs text-slate-900 dark:text-white focus:outline-none focus:border-indigo-500 w-56">
        </div>
      </div>

      <!-- Family Filters -->
      <div class="flex flex-wrap gap-2 text-xs font-mono" id="family-pills">
        <button onclick="setLibraryFamily('all')" class="fam-pill px-3 py-1 rounded-full bg-indigo-600 text-white font-bold" data-fam="all">All (100)</button>
        <button onclick="setLibraryFamily('information')" class="fam-pill px-3 py-1 rounded-full bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-300 dark:hover:bg-slate-700" data-fam="information">Information (16)</button>
        <button onclick="setLibraryFamily('visualization')" class="fam-pill px-3 py-1 rounded-full bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-300 dark:hover:bg-slate-700" data-fam="visualization">Visualization (17)</button>
        <button onclick="setLibraryFamily('forms')" class="fam-pill px-3 py-1 rounded-full bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-300 dark:hover:bg-slate-700" data-fam="forms">Forms & Input (17)</button>
        <button onclick="setLibraryFamily('productivity')" class="fam-pill px-3 py-1 rounded-full bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-300 dark:hover:bg-slate-700" data-fam="productivity">Productivity (16)</button>
        <button onclick="setLibraryFamily('commerce')" class="fam-pill px-3 py-1 rounded-full bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-300 dark:hover:bg-slate-700" data-fam="commerce">Commerce & Finance (8)</button>
        <button onclick="setLibraryFamily('workflow')" class="fam-pill px-3 py-1 rounded-full bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-300 dark:hover:bg-slate-700" data-fam="workflow">Workflow & Utility (26)</button>
      </div>

      <!-- Library Grid -->
      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6" id="library-grid">
        <!-- Component cards populated here -->
      </div>
    </div>

    <!-- ═══════════════════════════════════════════════════════════════════ -->
    <!-- SCREEN 3: DEVELOPER INSPECTOR -->
    <!-- ═══════════════════════════════════════════════════════════════════ -->
    <div id="screen-inspector" class="space-y-6 hidden">
      <div>
        <h2 class="text-xl font-bold tracking-tight">ACRE Pipeline Developer Inspector</h2>
        <p class="text-xs text-slate-500 dark:text-slate-400 mt-1">Real-time pipeline diagnostics, Canonical Semantic Graph, SceneGraph DAG, and Latency breakdown</p>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
        
        <!-- Left: Canonical Graph & Scene Graph SVG -->
        <div class="lg:col-span-2 space-y-6">
          <div class="card-panel rounded-xl p-5 space-y-3">
            <div class="flex items-center justify-between">
              <h3 class="text-sm font-bold">Canonical Semantic Graph (Universal Pivot)</h3>
              <span class="text-xs font-mono text-emerald-600 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-950 px-2 py-0.5 rounded border border-emerald-200 dark:border-emerald-800">Grounding Certified</span>
            </div>
            <div id="graph-svg-container" class="h-64 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 flex items-center justify-center font-mono text-xs text-slate-500 overflow-hidden relative">
              <svg id="canonical-svg" class="w-full h-full"></svg>
            </div>
          </div>

          <!-- Props Binding Provenance -->
          <div class="card-panel rounded-xl p-5 space-y-3">
            <h3 class="text-sm font-bold">Props Provenance & Data Binding Inspection</h3>
            <div class="overflow-x-auto">
              <table class="w-full text-left text-xs font-mono border-collapse" id="provenance-table">
                <thead class="border-b border-slate-200 dark:border-slate-800 text-slate-400">
                  <tr>
                    <th class="py-2 px-3">Component</th>
                    <th class="py-2 px-3">Property</th>
                    <th class="py-2 px-3">Bound Value</th>
                    <th class="py-2 px-3">Type</th>
                    <th class="py-2 px-3">Status</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-100 dark:divide-slate-800/60" id="provenance-tbody">
                  <!-- Provenance rows rendered dynamically -->
                </tbody>
              </table>
            </div>
          </div>

          <!-- Diagram Engine Model & Mermaid DSL Inspector -->
          <div class="card-panel rounded-xl p-5 space-y-3" id="diagram-inspector-card">
            <div class="flex items-center justify-between">
              <h3 class="text-sm font-bold">Universal Diagram Engine (AST & Mermaid DSL)</h3>
              <span id="diagram-inspector-badge" class="text-xs font-mono text-indigo-600 dark:text-indigo-400 bg-indigo-50 dark:bg-indigo-950 px-2 py-0.5 rounded border border-indigo-200 dark:border-indigo-800">Deterministic AST Compiler</span>
            </div>
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs font-mono">
              <div>
                <div class="text-slate-400 mb-1 flex justify-between items-center">
                  <span>Canonical Diagram Model (JSON AST)</span>
                </div>
                <pre id="diagram-ast-pre" class="p-3 bg-slate-900 text-slate-200 rounded-lg max-h-56 overflow-auto text-[11px]">No active diagram in scene.</pre>
              </div>
              <div>
                <div class="text-slate-400 mb-1 flex justify-between items-center">
                  <span>Generated Mermaid DSL</span>
                  <button onclick="copyDiagramInspectorDsl()" class="text-indigo-400 hover:text-indigo-300 text-[10px]">Copy</button>
                </div>
                <pre id="diagram-dsl-pre" class="p-3 bg-slate-900 text-emerald-400 rounded-lg max-h-56 overflow-auto text-[11px]">No active diagram in scene.</pre>
              </div>
            </div>
          </div>
        </div>

        <!-- Right: Diagnostics & Latency -->
        <div class="space-y-6">
          <div class="card-panel rounded-xl p-5 space-y-4">
            <h3 class="text-sm font-bold">Stage Latency Breakdown</h3>
            <div class="space-y-3 text-xs font-mono" id="latency-breakdown-list">
              <!-- Latencies rendered dynamically -->
            </div>
          </div>

          <div class="card-panel rounded-xl p-5 space-y-4">
            <h3 class="text-sm font-bold">Hardware Profile (Local Dev Laptop)</h3>
            <div class="space-y-2.5 text-xs font-mono text-slate-600 dark:text-slate-400">
              <div class="flex justify-between">
                <span>Compute Device:</span>
                <strong class="text-slate-900 dark:text-white">NVIDIA RTX 2000 Ada</strong>
              </div>
              <div class="flex justify-between">
                <span>VRAM Capacity:</span>
                <strong class="text-slate-900 dark:text-white">8.59 GB GDDR6</strong>
              </div>
              <div class="flex justify-between">
                <span>Inference Path:</span>
                <strong class="text-emerald-600 dark:text-emerald-400">CPU-Native Fast-Path</strong>
              </div>
              <div class="flex justify-between">
                <span>Fast-Path P50:</span>
                <strong class="text-emerald-600 dark:text-emerald-400">0.317 ms</strong>
              </div>
              <div class="flex justify-between">
                <span>Adaptive Route Mean:</span>
                <strong class="text-indigo-600 dark:text-indigo-400">8.31 ms</strong>
              </div>
            </div>
          </div>
        </div>

      </div>
    </div>

    <!-- ═══════════════════════════════════════════════════════════════════ -->
    <!-- SCREEN 4: SCENARIO GALLERY (28 RUNNABLE SCENARIOS) -->
    <!-- ═══════════════════════════════════════════════════════════════════ -->
    <div id="screen-gallery" class="space-y-6 hidden">
      <div>
        <h2 class="text-xl font-bold tracking-tight">Scenario Gallery (28 End-to-End Scenarios)</h2>
        <p class="text-xs text-slate-500 dark:text-slate-400 mt-1">Live, runnable scenarios testing single components, multi-intent dashboards, multilingual queries, and conversational deltas</p>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6" id="gallery-grid">
        <!-- 28 scenarios rendered dynamically -->
      </div>
    </div>

  </main>

  <script>
    // Global Application State
    let currentTab = 'workspace';
    let currentScene = null;
    let currentPriorGraph = null;
    let lastGenData = null;
    let currentEditorNodeId = null;
    let componentsCatalog = [];
    let scenariosCatalog = [];
    let activeLibraryFamily = 'all';
    let componentActionQueue = Promise.resolve();
    let sceneRevision = 0;
    let libraryPreviewObserver = null;
    let mermaidLoading = null;
    const mermaidPreviews = new Map();

    function ensureMermaid() {
      if (window.mermaid) return Promise.resolve();
      if (!mermaidLoading) mermaidLoading = new Promise((resolve, reject) => {
        const script = document.createElement('script');
        script.src = '/api/genui/assets/mermaid.js';
        script.onload = resolve;
        script.onerror = () => { mermaidLoading = null; reject(new Error('Unable to load diagram renderer')); };
        document.head.appendChild(script);
      });
      return mermaidLoading;
    }

    function escapeHtml(value) {
      return String(value ?? '').replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
    }

    // Theme Management
    function toggleTheme() {
      const isDark = document.documentElement.classList.toggle('dark');
      document.documentElement.dataset.theme = isDark ? 'dark' : 'light';
      localStorage.setItem('acre_theme', isDark ? 'dark' : 'light');
      for (const [id, preview] of mermaidPreviews) {
        if (document.getElementById(id)) renderMermaidSvg(id, preview.code, preview.nodeId);
        else mermaidPreviews.delete(id);
      }
    }
    if (localStorage.getItem('acre_theme') !== 'light') {
      document.documentElement.classList.add('dark');
    }
    document.documentElement.dataset.theme = document.documentElement.classList.contains('dark') ? 'dark' : 'light';

    // Tab Switching
    function switchTab(tabId) {
      currentTab = tabId;
      ['workspace', 'library', 'inspector', 'gallery'].forEach(t => {
        const btn = document.getElementById('tab-btn-' + t);
        const scr = document.getElementById('screen-screen-' + t) || document.getElementById('screen-' + t);
        if (t === tabId) {
          btn.classList.add('tab-active');
          scr.classList.remove('hidden');
        } else {
          btn.classList.remove('tab-active');
          scr.classList.add('hidden');
        }
      });
      if (tabId === 'library' && componentsCatalog.length === 0) loadComponentLibrary();
      if (tabId === 'gallery' && scenariosCatalog.length === 0) loadScenarioGallery();
      if (tabId === 'inspector') updateInspector();
    }

    function showGenerationError(msg) {
      const banner = document.getElementById('gen-error-banner');
      const text = document.getElementById('gen-error-message');
      if (banner && text) {
        text.textContent = msg;
        banner.classList.remove('hidden');
      }
    }

    // Prompt Execution
    async function executePrompt(promptText) {
      const inputEl = document.getElementById('prompt-input');
      const prompt = (typeof promptText === 'string' && promptText.trim()) ? promptText.trim() : (inputEl ? inputEl.value.trim() : '');
      if (!prompt) return;

      if (inputEl) inputEl.value = prompt;
      const btn = document.getElementById('generate-btn');
      if (btn) {
        btn.disabled = true;
        btn.classList.add('opacity-50');
      }

      // Hide prior error banner
      const errBanner = document.getElementById('gen-error-banner');
      if (errBanner) errBanner.classList.add('hidden');

      // Immediate visual loading indicator in canvas
      const canvas = document.getElementById('scene-canvas');
      if (canvas) {
        canvas.innerHTML = `
          <div class="col-span-full py-16 flex flex-col items-center justify-center space-y-3">
            <div class="h-8 w-8 border-2 border-indigo-600 border-t-transparent rounded-full animate-spin"></div>
            <p class="text-xs font-mono text-slate-500 animate-pulse">Grounding semantic intent & composing SceneGraph...</p>
          </div>
        `;
      }

      try {
        const res = await fetch('/api/genui/generate', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ prompt: prompt })
        });
        if (!res.ok) {
          throw new Error(`Server returned HTTP ${res.status}: ${res.statusText}`);
        }
        const data = await res.json();
        renderSceneResult(data);
      } catch (err) {
        console.error('Error generating UI scene:', err);
        showGenerationError(err.message || 'Failed to generate interface.');
        if (canvas) {
          canvas.innerHTML = `
            <div class="col-span-full py-12 text-center text-xs text-rose-500">
              Generation failed: ${err.message || 'Server error'}. Please check your prompt or server logs.
            </div>
          `;
        }
      } finally {
        if (btn) {
          btn.disabled = false;
          btn.classList.remove('opacity-50');
        }
      }
    }

    function setPromptAndRun(prompt) {
      document.getElementById('prompt-input').value = prompt;
      executePrompt(prompt);
      if (currentTab !== 'workspace') switchTab('workspace');
    }

    // Conversational Correction
    async function executeCorrection() {
      const q = document.getElementById('correction-input').value.trim();
      if (!q || !currentScene || !currentPriorGraph) return;

      try {
        const res = await fetch('/api/genui/patch', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            query: q,
            prior_graph: currentPriorGraph,
            current_scene: currentScene
          })
        });
        const data = await res.json();
        renderSceneResult(data);
        document.getElementById('correction-input').value = '';
      } catch (err) {
        console.error('Error applying conversational correction:', err);
      }
    }

    // Action Dispatcher (Standard Event Contract)
    async function dispatchComponentAction(componentId, actionName, payload) {
      if (!currentScene) return;
      const revision = sceneRevision;
      componentActionQueue = componentActionQueue.then(async () => {
      if (revision !== sceneRevision) return;
      try {
        const res = await fetch('/api/genui/action', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            componentId: componentId,
            action: actionName,
            payload: payload || {},
            current_scene: currentScene
          })
        });
        if (!res.ok) throw new Error('Unable to save component changes');
        const data = await res.json();
        if (revision === sceneRevision && data.scene_graph) {
          currentScene = data.scene_graph;
          renderSceneFromGraph(currentScene);
          const editorCard = document.getElementById('data-editor-card');
          if (editorCard && !editorCard.classList.contains('hidden') && currentEditorNodeId) {
            renderDataEditorCard(currentEditorNodeId);
          }
        }
      } catch (err) {
        console.error('Error dispatching action:', err);
        document.getElementById('gen-error-message').textContent = err.message;
        document.getElementById('gen-error-banner').classList.remove('hidden');
      }
      });
      return componentActionQueue;
    }

    // Render Scene Result from API
    function renderSceneResult(data) {
      sceneRevision += 1;
      currentScene = data.scene_graph;
      currentPriorGraph = data.canonical_graph;
      document.getElementById('conversational-bar').classList.remove('hidden');
      lastGenData = data;

      // Update status bar
      const bar = document.getElementById('execution-status-bar');
      bar.classList.remove('hidden');
      document.getElementById('stat-dag').textContent = data.is_valid_dag ? 'DAG Valid (0 Cycles)' : 'Cycle Detected';
      document.getElementById('stat-components').textContent = data.bound_components.length;
      document.getElementById('stat-polarity').textContent = data.action_polarity;
      document.getElementById('stat-latency').textContent = data.total_latency_ms.toFixed(2) + ' ms';

      renderSceneFromGraph(currentScene);
      const editorCard = document.getElementById('data-editor-card');
      if (editorCard && !editorCard.classList.contains('hidden')) {
        renderDataEditorCard(currentEditorNodeId);
      }
      updateInspector(data);
    }

    // Render Scene Nodes into DOM
    function renderSceneFromGraph(sceneGraph) {
      const canvas = document.getElementById('scene-canvas');
      const compNodes = Object.values(sceneGraph.nodes).filter(n => n.node_type === 'COMPONENT');
      const liveIds = new Set(compNodes.map(n => 'rendered-' + n.id));
      Array.from(canvas.children).forEach(el => {
        if (!liveIds.has(el.id)) { window.AcreComponents?.unmountWithin(el); el.remove(); }
      });
      if (compNodes.length === 0) {
        canvas.innerHTML = '<div class="col-span-full py-12 text-center text-slate-400">No components generated.</div>';
        return;
      }

      compNodes.forEach((node, nodeIndex) => {
        const existing = document.getElementById(`rendered-${node.id}`);
        const cardWrapper = existing || document.createElement('div');
        const layout = node.layout || (node.properties && node.properties.layout) || {};
        const span = layout.col_span;
        let colSpanClass = 'col-span-12';
        if (span === 3) {
          colSpanClass = 'col-span-12 sm:col-span-6 lg:col-span-3';
        } else if (span === 4) {
          colSpanClass = 'col-span-12 md:col-span-6 lg:col-span-4';
        } else if (span === 6) {
          colSpanClass = 'col-span-12 md:col-span-6';
        } else if (span === 8) {
          colSpanClass = 'col-span-12 lg:col-span-8';
        } else if (span === 12) {
          colSpanClass = 'col-span-12';
        } else {
          if (compNodes.length === 1) colSpanClass = 'col-span-12';
          else if (compNodes.length === 2) colSpanClass = 'col-span-12 md:col-span-6';
          else if (compNodes.length === 3) colSpanClass = 'col-span-12 md:col-span-4';
          else if (compNodes.length === 4) colSpanClass = 'col-span-12 sm:col-span-6 lg:col-span-3';
          else colSpanClass = 'col-span-12 md:col-span-6 lg:col-span-4';
        }
        cardWrapper.className = `card-panel rounded-2xl p-5 shadow-sm space-y-4 ${colSpanClass} transition-all duration-200`;
        cardWrapper.id = `rendered-${node.id}`;

        const isMultiInstance = node.instance_id && node.instance_id !== node.component_id;
        const instanceBadge = isMultiInstance
          ? `<span class="text-[10px] font-mono px-2 py-0.5 rounded bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400 font-bold border border-indigo-200/50 dark:border-indigo-800/50">${node.instance_id}</span>`
          : '';

        // Header with live Data Editor trigger
        if (!existing) cardWrapper.innerHTML = `
          <div class="component-meta">
            <h3>${escapeHtml(node.label || node.component_id)}</h3>
            <button type="button" title="Edit component data">Edit data ↗</button>
          </div>
          <div class="comp-body-container pt-1" id="body-${node.id}"></div>
        `;
        cardWrapper.querySelector('.component-meta h3').textContent = node.label || node.component_id;
        cardWrapper.querySelector('.component-meta button').onclick = () => openDataEditor(node.id);
        if (!existing) canvas.appendChild(cardWrapper);
        else if (canvas.children[nodeIndex] !== cardWrapper) {
          if (canvas.moveBefore) canvas.moveBefore(cardWrapper, canvas.children[nodeIndex] || null);
          else canvas.insertBefore(cardWrapper, canvas.children[nodeIndex] || null);
        }

        const bodyContainer = cardWrapper.querySelector(`#body-${node.id}`);
        mountComponentRenderer(node, bodyContainer);
      });
    }

    // ── Universal Component Data & Props Editor Card (Above Scene Canvas) ──

    function openDataEditor(nodeId) {
      const card = document.getElementById('data-editor-card');
      if (!card) return;
      card.classList.remove('hidden');
      renderDataEditorCard(nodeId);
      card.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }

    function closeDataEditorCard() {
      const card = document.getElementById('data-editor-card');
      if (card) card.classList.add('hidden');
    }

    function toggleDataEditorCard() {
      const card = document.getElementById('data-editor-card');
      if (!card) return;
      if (card.classList.contains('hidden')) {
        openDataEditor(currentEditorNodeId);
      } else {
        closeDataEditorCard();
      }
    }

    function renderDataEditorCard(nodeId) {
      const card = document.getElementById('data-editor-card');
      if (!card || !currentScene || !currentScene.nodes) return;

      const compNodes = Object.values(currentScene.nodes).filter(n => n.node_type === 'COMPONENT');
      if (compNodes.length === 0) {
        card.classList.add('hidden');
        return;
      }

      if (!nodeId || !currentScene.nodes[nodeId]) {
        nodeId = compNodes[0].id;
      }
      currentEditorNodeId = nodeId;
      const node = currentScene.nodes[nodeId];
      const props = node.properties || {};

      // Determine provenance info
      const gr = (lastGenData && lastGenData.grounding_results) ? lastGenData.grounding_results[node.component_id] : null;
      const fieldProv = (node.field_provenance) || (gr ? gr.field_provenance : {}) || {};
      const executionPolicy = (lastGenData && lastGenData.execution_policy) || 'VIEW';
      const actionPolarity = (lastGenData && lastGenData.action_polarity) || 'POSITIVE';

      // Semantic provenance detection
      let sourceIcon = '📦';
      let sourceTitle = 'Data Provider: Dynamische Databron';
      let sourceDesc = 'Data direct opgehaald uit de databron en gebonden aan component eigenschappen.';
      let sourceBadge = 'bg-indigo-50 text-indigo-900 border-indigo-200 dark:bg-indigo-950/60 dark:text-indigo-200 dark:border-indigo-800';

      const itemsProv = fieldProv['items'] || '';
      if (itemsProv === 'data_provider_tasks') {
        sourceIcon = '📦';
        sourceTitle = 'Data Bron: Taken Datastore (ReferenceDataProvider: tasks)';
        sourceDesc = 'Bestaande taken opgehaald uit de databron (beleid: VIEW_EXISTING). Er zijn geen data records gefabriceerd.';
        sourceBadge = 'bg-emerald-50 text-emerald-900 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-200 dark:border-emerald-800';
      } else if (itemsProv === 'data_provider_products') {
        sourceIcon = '📦';
        sourceTitle = 'Data Bron: Product Catalogus (ReferenceDataProvider: products)';
        sourceDesc = 'Producten opgehaald uit de actieve product catalogus datastore.';
        sourceBadge = 'bg-emerald-50 text-emerald-900 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-200 dark:border-emerald-800';
      } else if (itemsProv === 'graph_item_nodes_explicit_draft') {
        sourceIcon = '🧠';
        sourceTitle = 'NLU Intent Extractie: Nieuwe Concept Invoer (Draft Payload)';
        sourceDesc = 'Direct geëxtraheerd uit de gebruikersinstructie als nieuw aan te maken items (beleid: CREATE_DRAFT).';
        sourceBadge = 'bg-sky-50 text-sky-900 border-sky-200 dark:bg-sky-950/60 dark:text-sky-200 dark:border-sky-800';
      } else if (itemsProv === 'ambiguous_intent_hold') {
        sourceIcon = '🛡️';
        sourceTitle = 'NLU Veiligheidsfilter: Dubbelzinnige Invoer';
        sourceDesc = 'Gebruikersinvoer is ambigue; items worden conform data-integriteit niet gefabriceerd.';
        sourceBadge = 'bg-amber-50 text-amber-900 border-amber-200 dark:bg-amber-950/60 dark:text-amber-200 dark:border-amber-800';
      } else if (itemsProv === 'data_provider_filtered_empty') {
        sourceIcon = '🔍';
        sourceTitle = 'Data Provider Filter: Geen records gevonden';
        sourceDesc = 'Gefilterd op zoekcriteria; geen items kwamen overeen in de databron.';
        sourceBadge = 'bg-slate-100 text-slate-800 border-slate-300 dark:bg-slate-800 dark:text-slate-200 dark:border-slate-700';
      } else if (fieldProv['files']) {
        sourceIcon = '📂';
        sourceTitle = 'NLU Semantic Graph: Bestandsreferenties';
        sourceDesc = 'Bestandsverwijzingen gedetecteerd in context en gebonden aan component props.';
        sourceBadge = 'bg-blue-50 text-blue-900 border-blue-200 dark:bg-blue-950/60 dark:text-blue-200 dark:border-blue-800';
      } else if (fieldProv['contacts']) {
        sourceIcon = '👥';
        sourceTitle = 'NLU Semantic Graph: Contactpersonen';
        sourceDesc = 'Contactpersonen gedetecteerd in context en gekoppeld aan de contact directory.';
        sourceBadge = 'bg-indigo-50 text-indigo-900 border-indigo-200 dark:bg-indigo-950/60 dark:text-indigo-200 dark:border-indigo-800';
      } else {
        sourceIcon = '🔮';
        sourceTitle = 'Universal Schema Grounder: Declaratieve Binding';
        sourceDesc = 'Eigenschappen automatisch gegrond op basis van de Canonical Semantic Graph en Component Schema.';
        sourceBadge = 'bg-purple-50 text-purple-900 border-purple-200 dark:bg-purple-950/60 dark:text-purple-200 dark:border-purple-800';
      }

      // Check for examples, filters or exclusions in graph
      const nluExamples = [];
      const nluFilters = [];
      const nluExcludes = [];
      if (lastGenData && lastGenData.canonical_graph && lastGenData.canonical_graph.nodes) {
        const cNodes = Array.isArray(lastGenData.canonical_graph.nodes)
          ? lastGenData.canonical_graph.nodes
          : Object.values(lastGenData.canonical_graph.nodes);
        cNodes.forEach(cn => {
          const attrs = cn.attributes || {};
          if (attrs.is_example || attrs.semantic_role === 'example_item') {
            nluExamples.push(cn.value);
          }
          if (attrs.is_filter || attrs.semantic_role === 'category_filter' || cn.node_type === 'FILTER') {
            nluFilters.push(cn.value);
          }
          if (attrs.is_excluded) {
            nluExcludes.push(cn.value);
          }
        });
      }

      // Component switcher tabs HTML
      const tabsHtml = compNodes.map(cn => {
        const isAct = cn.id === nodeId;
        const actClass = isAct
          ? 'bg-indigo-600 text-white font-bold shadow-sm'
          : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700 font-medium';
        return `<button onclick="renderDataEditorCard('${cn.id}')" class="px-2.5 py-1 rounded-lg text-xs transition flex items-center gap-1.5 ${actClass}">
          <span>${cn.label || cn.component_id}</span>
          <span class="text-[9px] opacity-75 font-mono">(${cn.component_id})</span>
        </button>`;
      }).join('');

      // Field provenance pills
      const provEntries = Object.entries(fieldProv);
      const provPills = provEntries.length > 0 ? provEntries.map(([fKey, fProv]) => {
        return `<span class="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-mono bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-slate-700 dark:text-slate-300">
          <strong class="text-indigo-600 dark:text-indigo-400">${fKey}:</strong>
          <span>${fProv}</span>
        </span>`;
      }).join(' ') : '<span class="text-[10px] text-slate-400 italic">Geen specifieke veld-provenance geregistreerd</span>';

      card.innerHTML = `
        <!-- Card Header -->
        <div class="flex flex-col sm:flex-row sm:items-center justify-between pb-3 border-b border-slate-200 dark:border-slate-800 gap-3">
          <div class="flex items-center gap-3">
            <span class="text-xl p-2 rounded-xl bg-indigo-100 dark:bg-indigo-900/60 text-indigo-600 dark:text-indigo-300">✏️</span>
            <div>
              <div class="flex items-center gap-2 flex-wrap">
                <h3 class="font-bold text-sm text-slate-900 dark:text-white">Data Aanpassen & Herkomst (Provenance)</h3>
                <span class="text-[10px] font-mono px-2 py-0.5 rounded-full bg-indigo-100 dark:bg-indigo-950 text-indigo-700 dark:text-indigo-300 font-semibold border border-indigo-200 dark:border-indigo-800">${node.label} (${node.component_id})</span>
              </div>
              <p class="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                Deze card toont waar de data vandaan komt en laat je eigenschappen direct aanpassen voor de interface hieronder.
              </p>
            </div>
          </div>
          <div class="flex items-center gap-2">
            <button onclick="closeDataEditorCard()" class="px-2.5 py-1 rounded-lg text-xs font-semibold text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200 bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 transition">✕ Sluiten</button>
          </div>
        </div>

        <!-- Component Switcher Tabs (if multiple components in scene) -->
        ${compNodes.length > 1 ? `
          <div class="flex items-center gap-2 overflow-x-auto pb-1">
            <span class="text-xs text-slate-400 font-medium whitespace-nowrap">Selecteer Component:</span>
            <div class="flex items-center gap-1.5">
              ${tabsHtml}
            </div>
          </div>
        ` : ''}

        <!-- Data Herkomst & Contextual Intelligence Banner -->
        <div class="p-3.5 rounded-xl border ${sourceBadge} space-y-2">
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div class="flex items-center gap-2">
              <span class="text-base">${sourceIcon}</span>
              <span class="text-xs font-bold">${sourceTitle}</span>
            </div>
            <div class="flex items-center gap-2 text-[10px] font-mono flex-wrap">
              <span class="px-2 py-0.5 rounded bg-white/70 dark:bg-slate-900/70 border border-current">Policy: <strong>${executionPolicy}</strong></span>
              <span class="px-2 py-0.5 rounded bg-white/70 dark:bg-slate-900/70 border border-current">Polarity: <strong>${actionPolarity}</strong></span>
            </div>
          </div>
          <p class="text-xs opacity-90 leading-relaxed">${sourceDesc}</p>

          ${(nluExamples.length > 0 || nluFilters.length > 0 || nluExcludes.length > 0) ? `
            <div class="pt-2 border-t border-current/15 flex flex-wrap gap-2 text-[10px]">
              ${nluFilters.length > 0 ? `<span class="px-2 py-0.5 rounded bg-white/60 dark:bg-slate-900/60">🔍 <strong>Filters:</strong> ${nluFilters.join(', ')}</span>` : ''}
              ${nluExamples.length > 0 ? `<span class="px-2 py-0.5 rounded bg-white/60 dark:bg-slate-900/60">💡 <strong>Voorbeelden (geen records):</strong> ${nluExamples.join(', ')}</span>` : ''}
              ${nluExcludes.length > 0 ? `<span class="px-2 py-0.5 rounded bg-white/60 dark:bg-slate-900/60">🚫 <strong>Uitgesloten:</strong> ${nluExcludes.join(', ')}</span>` : ''}
            </div>
          ` : ''}

          <div class="pt-1.5 border-t border-current/15 flex items-center gap-1.5 flex-wrap">
            <span class="text-[10px] font-medium opacity-75">Veld Provenance:</span>
            ${provPills}
          </div>
        </div>

        <!-- Live JSON Data Editor -->
        <div class="space-y-1.5">
          <div class="flex items-center justify-between text-xs">
            <span class="font-semibold text-slate-700 dark:text-slate-300">Component Properties (Live JSON):</span>
            <div class="flex items-center gap-2">
              <span id="editor-parse-status" class="text-[10px] font-mono text-emerald-600 dark:text-emerald-400 font-bold">Geldig JSON</span>
              <button onclick="copyEditorJson()" class="text-[10px] text-slate-400 hover:text-slate-600 dark:hover:text-slate-200">Kopieer JSON</button>
            </div>
          </div>
          <textarea id="props-editor-textarea" rows="10"
                    oninput="validateEditorJson()"
                    class="w-full p-3.5 rounded-xl bg-slate-950 text-emerald-400 font-mono text-xs focus:outline-none focus:ring-2 focus:ring-indigo-500 leading-relaxed border border-slate-800 shadow-inner">${JSON.stringify(props, null, 2)}</textarea>
        </div>

        <!-- Footer Action Bar -->
        <div class="flex flex-col sm:flex-row sm:items-center justify-between pt-2 border-t border-slate-200 dark:border-slate-800 gap-3">
          <div class="flex items-center gap-1.5 text-[11px] text-slate-500 dark:text-slate-400">
            <span class="text-indigo-500 font-bold">💡</span>
            <span>Wijzigingen worden direct doorgevoerd in de component hieronder via de SceneGraph.</span>
          </div>
          <div class="flex items-center gap-2 justify-end">
            <button onclick="resetEditorData('${node.id}')" class="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 text-slate-600 dark:text-slate-300 text-xs font-semibold hover:bg-slate-50 dark:hover:bg-slate-800 transition">Herstel Origineel</button>
            <button onclick="applyEditorData('${node.id}')" class="px-4 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-bold shadow-sm transition flex items-center gap-1.5">
              <span>✓</span>
              <span>Toepassen op Interface</span>
            </button>
          </div>
        </div>
      `;
    }

    function validateEditorJson() {
      const ta = document.getElementById('props-editor-textarea');
      const stat = document.getElementById('editor-parse-status');
      if (!ta || !stat) return false;
      try {
        JSON.parse(ta.value);
        stat.textContent = 'Geldig JSON';
        stat.className = 'text-[10px] font-mono text-emerald-600 dark:text-emerald-400 font-bold';
        return true;
      } catch (e) {
        stat.textContent = 'Ongeldig JSON: ' + e.message.slice(0, 30);
        stat.className = 'text-[10px] font-mono text-rose-500 font-bold';
        return false;
      }
    }

    function copyEditorJson() {
      const ta = document.getElementById('props-editor-textarea');
      if (ta) {
        navigator.clipboard.writeText(ta.value);
        const stat = document.getElementById('editor-parse-status');
        if (stat) {
          const orig = stat.textContent;
          stat.textContent = 'Gekopieerd!';
          setTimeout(() => { stat.textContent = orig; }, 1500);
        }
      }
    }

    function resetEditorData(nodeId) {
      if (!currentScene || !currentScene.nodes || !currentScene.nodes[nodeId]) return;
      const p = currentScene.nodes[nodeId].properties || {};
      const ta = document.getElementById('props-editor-textarea');
      if (ta) {
        ta.value = JSON.stringify(p, null, 2);
        validateEditorJson();
      }
    }

    async function applyEditorData(nodeId) {
      const ta = document.getElementById('props-editor-textarea');
      if (!ta) return;
      try {
        const updated = JSON.parse(ta.value);
        await dispatchComponentAction(nodeId, 'update_all_props', { properties: updated });
        renderDataEditorCard(nodeId);
        const stat = document.getElementById('editor-parse-status');
        if (stat) {
          stat.textContent = '✓ Toegepast op Interface!';
          stat.className = 'text-[10px] font-mono text-emerald-600 dark:text-emerald-400 font-bold';
          setTimeout(validateEditorJson, 2500);
        }
      } catch (err) {
        alert('Fout in JSON: ' + err.message);
      }
    }

    // ═════════════════════════════════════════════════════════════════════
    // UNIVERSAL DIAGRAM ENGINE RENDERERS & VISUAL CANVAS EDITOR
    // ═════════════════════════════════════════════════════════════════════

    const diagramZoomState = {};

    function toggleDiagramSource(nodeId) {
      const srcEl = document.getElementById(`diagram-source-${nodeId}`);
      const btn = document.getElementById(`toggle-src-btn-${nodeId}`);
      if (!srcEl || !btn) return;
      const isHidden = srcEl.classList.contains('hidden');
      if (isHidden) {
        srcEl.classList.remove('hidden');
        btn.textContent = 'Hide DSL';
      } else {
        srcEl.classList.add('hidden');
        btn.textContent = 'DSL Code';
      }
    }

    function copyDiagramCode(nodeId) {
      const node = currentScene && currentScene.nodes ? currentScene.nodes[nodeId] : null;
      const code = node && node.properties ? (node.properties.mermaid_code || '') : '';
      if (code) {
        navigator.clipboard.writeText(code);
        const btn = document.getElementById(`copy-btn-${nodeId}`);
        if (btn) {
          const orig = btn.innerHTML;
          btn.innerHTML = `<span class="text-emerald-500 font-bold">✓ Copied</span>`;
          setTimeout(() => { btn.innerHTML = orig; }, 1500);
        }
      }
    }

    function zoomDiagram(nodeId, factor) {
      const target = document.querySelector(`#diagram-viewport-${nodeId} .diagram-pan-target`);
      if (!target) return;
      diagramZoomState[nodeId] = (diagramZoomState[nodeId] || 1.0) * factor;
      diagramZoomState[nodeId] = Math.min(Math.max(diagramZoomState[nodeId], 0.3), 3.0);
      target.style.transform = `scale(${diagramZoomState[nodeId]})`;
    }

    function resetDiagramZoom(nodeId) {
      const target = document.querySelector(`#diagram-viewport-${nodeId} .diagram-pan-target`);
      if (!target) return;
      diagramZoomState[nodeId] = 1.0;
      target.style.transform = 'scale(1.0)';
    }

    async function applyManualDsl(nodeId) {
      const ta = document.getElementById(`raw-dsl-textarea-${nodeId}`);
      if (!ta) return;
      const newDsl = ta.value;
      await dispatchComponentAction(nodeId, 'update_mermaid_code', { code: newDsl });
    }

    function renderDiagramViewer(node, container) {
      const p = node.properties || {};
      const code = p.mermaid_code || 'flowchart TD\n  start([Start]) --> finish([Finish])';
      const title = p.title || 'Diagram';
      const dtype = p.diagram_type || 'flowchart';
      const diagId = 'mermaid-' + node.id.replace(/[^a-zA-Z0-9_-]/g, '_');

      container.innerHTML = `
        <div class="space-y-3" id="wrapper-${node.id}">
          <div class="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-slate-200 dark:border-slate-800 text-xs">
            <div class="flex items-center gap-2">
              <span class="px-2 py-0.5 rounded text-[11px] font-mono bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400 font-semibold border border-indigo-200 dark:border-indigo-800">
                ${dtype.toUpperCase()}
              </span>
              <span class="font-medium text-slate-700 dark:text-slate-300">${title}</span>
            </div>
            <div class="flex items-center gap-1.5 font-mono">
              <button onclick="toggleDiagramSource('${node.id}')" id="toggle-src-btn-${node.id}" class="px-2 py-1 rounded bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 text-[11px] transition">
                DSL Code
              </button>
              <button onclick="copyDiagramCode('${node.id}')" id="copy-btn-${node.id}" class="px-2 py-1 rounded bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 text-[11px] transition flex items-center gap-1">
                <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 7v8a2 2 0 002 2h6M8 7V5a2 2 0 012-2h4.586a1 1 0 01.707.293l4.414 4.414a1 1 0 01.293.707V15a2 2 0 01-2 2h-2M8 7H6a2 2 0 00-2 2v10a2 2 0 002 2h8a2 2 0 002-2v-2"></path></svg>
                <span>Copy</span>
              </button>
              <button onclick="zoomDiagram('${node.id}', 1.2)" class="px-2 py-1 rounded bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 text-[11px]">
                +
              </button>
              <button onclick="zoomDiagram('${node.id}', 0.8)" class="px-2 py-1 rounded bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 text-[11px]">
                -
              </button>
              <button onclick="resetDiagramZoom('${node.id}')" class="px-2 py-1 rounded bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 text-[11px]">
                ↺
              </button>
            </div>
          </div>

          <div id="diagram-source-${node.id}" class="hidden">
            <div class="relative">
              <textarea id="raw-dsl-textarea-${node.id}" rows="6" class="w-full p-3 font-mono text-xs bg-slate-900 text-emerald-400 rounded-lg border border-slate-700 focus:outline-none resize-y">${code}</textarea>
              <button onclick="applyManualDsl('${node.id}')" class="absolute bottom-2 right-2 px-2.5 py-1 bg-indigo-600 hover:bg-indigo-500 text-white rounded text-[11px] font-semibold">Apply Changes</button>
            </div>
          </div>

          <div id="diagram-viewport-${node.id}" class="overflow-auto max-h-[500px] p-4 bg-slate-50/60 dark:bg-slate-900/40 rounded-xl border border-slate-200/80 dark:border-slate-800 flex items-center justify-center min-h-[220px]">
            <div id="${diagId}" class="diagram-pan-target transition-transform duration-150 origin-center text-center">
              <div class="animate-pulse text-xs text-slate-400">Rendering diagram...</div>
            </div>
          </div>
        </div>
      `;

      setTimeout(() => {
        renderMermaidSvg(diagId, code, node.id);
      }, 50);
    }

    async function renderMermaidSvg(elementId, code, nodeId) {
      const el = document.getElementById(elementId);
      if (!el) return;
      for (const id of mermaidPreviews.keys()) if (!document.getElementById(id)) mermaidPreviews.delete(id);
      const renderState = {code, nodeId};
      mermaidPreviews.set(elementId, renderState);
      if (!window.mermaid) {
        try { await ensureMermaid(); } catch {
          el.innerHTML = '<pre class="acre-code">' + escapeHtml(code) + '</pre>';
          return;
        }
      }
      if (!el.isConnected) return;
      try {
        const uniqueId = 'svg_' + elementId + '_' + Math.random().toString(36).substr(2, 9);
        const isDark = document.documentElement.classList.contains('dark');
        const themeStyle = getComputedStyle(document.documentElement);
        const themeToken = name => themeStyle.getPropertyValue(name).trim();
        mermaid.initialize({
          startOnLoad: false,
          securityLevel: 'strict',
          theme: 'base',
          fontFamily: 'Inter, sans-serif',
          themeVariables: {
            darkMode: isDark,
            primaryColor: themeToken('--brand-soft'),
            primaryTextColor: themeToken('--ink'),
            primaryBorderColor: themeToken('--chart-1'),
            lineColor: themeToken('--chart-1'),
            secondaryColor: themeToken('--warning-soft'),
            tertiaryColor: themeToken('--data-soft'),
            edgeLabelBackground: themeToken('--surface')
          }
        });
        const { svg } = await mermaid.render(uniqueId, code);
        if (el.isConnected && mermaidPreviews.get(elementId) === renderState) el.innerHTML = svg;
      } catch (err) {
        console.warn('Mermaid rendering warning:', err);
        el.innerHTML = `
          <div class="p-3 bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 rounded-lg text-left text-xs space-y-2">
            <div class="font-semibold text-amber-800 dark:text-amber-300">Mermaid Render Preview</div>
            <pre class="font-mono text-[11px] text-slate-700 dark:text-slate-300 overflow-x-auto whitespace-pre">${escapeHtml(code)}</pre>
          </div>
        `;
      }
    }

    // Interactive Diagram Editor & Visual Graph Canvas
    function renderDiagramEditor(node, container) {
      const p = node.properties || {};
      const dModel = p.diagram_model || { nodes: [], edges: [] };
      const code = p.mermaid_code || '';
      const isReadOnly = p.read_only === true;

      container.innerHTML = `
        <div class="space-y-3" id="editor-wrapper-${node.id}">
          <div class="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-slate-200 dark:border-slate-800 text-xs">
            <div class="flex items-center gap-1.5 flex-wrap">
              ${!isReadOnly ? `
                <button onclick="editorAddNode('${node.id}', 'process')" class="px-2.5 py-1 rounded-lg bg-indigo-50 hover:bg-indigo-100 dark:bg-indigo-950 dark:hover:bg-indigo-900 text-indigo-600 dark:text-indigo-400 font-semibold border border-indigo-200 dark:border-indigo-800 flex items-center gap-1 transition">
                  <span>+</span> Step
                </button>
                <button onclick="editorAddNode('${node.id}', 'decision')" class="px-2.5 py-1 rounded-lg bg-amber-50 hover:bg-amber-100 dark:bg-amber-950 dark:hover:bg-amber-900 text-amber-600 dark:text-amber-400 font-semibold border border-amber-200 dark:border-amber-800 flex items-center gap-1 transition">
                  <span>◇</span> Decision
                </button>
                <button onclick="editorAddNode('${node.id}', 'database')" class="px-2.5 py-1 rounded-lg bg-emerald-50 hover:bg-emerald-100 dark:bg-emerald-950 dark:hover:bg-emerald-900 text-emerald-600 dark:text-emerald-400 font-semibold border border-emerald-200 dark:border-emerald-800 flex items-center gap-1 transition">
                  <span>⛃</span> Data
                </button>
                <button onclick="editorToggleDirection('${node.id}')" class="px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300 font-medium transition">
                  ↕ ${dModel.direction || 'TD'}
                </button>
              ` : ''}
            </div>
            <div class="flex items-center gap-2">
              <button onclick="toggleEditorViewMode('${node.id}')" id="editor-view-toggle-${node.id}" class="px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300 text-xs font-medium transition">
                Toggle DSL
              </button>
              <button onclick="copyDiagramCode('${node.id}')" class="px-2.5 py-1 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-medium transition">
                Export Mermaid
              </button>
            </div>
          </div>

          <div id="editor-dsl-view-${node.id}" class="hidden">
            <textarea rows="7" class="w-full p-3 font-mono text-xs bg-slate-900 text-emerald-400 rounded-lg border border-slate-700 focus:outline-none resize-y">${code}</textarea>
          </div>

          <div id="editor-canvas-view-${node.id}" class="relative bg-slate-50 dark:bg-slate-950/70 rounded-xl border border-slate-200 dark:border-slate-800 h-[380px] overflow-hidden select-none" style="background-image: radial-gradient(rgba(148, 163, 184, 0.25) 1px, transparent 1px); background-size: 16px 16px;">
            <svg id="editor-svg-layer-${node.id}" class="absolute inset-0 w-full h-full pointer-events-none z-0">
              <defs>
                <marker id="arrow-${node.id}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                  <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--brand)" />
                </marker>
              </defs>
            </svg>
            <div id="editor-nodes-layer-${node.id}" class="absolute inset-0 w-full h-full z-10 pointer-events-auto"></div>
          </div>
        </div>
      `;

      setTimeout(() => {
        mountInteractiveGraphNodes(node.id, dModel);
      }, 50);
    }

    function toggleEditorViewMode(nodeId) {
      const dslView = document.getElementById(`editor-dsl-view-${nodeId}`);
      const canvasView = document.getElementById(`editor-canvas-view-${nodeId}`);
      const btn = document.getElementById(`editor-view-toggle-${nodeId}`);
      if (!dslView || !canvasView || !btn) return;
      if (dslView.classList.contains('hidden')) {
        dslView.classList.remove('hidden');
        canvasView.classList.add('hidden');
        btn.textContent = 'Visual Canvas';
      } else {
        dslView.classList.add('hidden');
        canvasView.classList.remove('hidden');
        btn.textContent = 'Toggle DSL';
      }
    }

    function editorAddNode(nodeId, kind) {
      const label = kind === 'decision' ? 'Check Condition?' : (kind === 'database' ? 'Data Store' : 'New Step');
      const id = 'step_' + Math.random().toString(36).substr(2, 6);
      dispatchComponentAction(nodeId, 'add_diagram_node', {
        id: id,
        label: label,
        kind: kind,
        position: { x: 180 + Math.random() * 80, y: 120 + Math.random() * 60 }
      });
    }

    function editorToggleDirection(nodeId) {
      dispatchComponentAction(nodeId, 'toggle_diagram_direction', {});
    }

    function mountInteractiveGraphNodes(nodeId, dModel) {
      const nodesContainer = document.getElementById(`editor-nodes-layer-${nodeId}`);
      const svgLayer = document.getElementById(`editor-svg-layer-${nodeId}`);
      if (!nodesContainer || !svgLayer) return;

      nodesContainer.innerHTML = '';
      const nodes = dModel.nodes || [];
      const edges = dModel.edges || [];

      nodes.forEach((n, idx) => {
        const nodeEl = document.createElement('div');
        const pos = n.position || { x: 80 + (idx % 3) * 160, y: 40 + Math.floor(idx / 3) * 100 };
        nodeEl.id = `graph-node-${nodeId}-${n.id}`;
        nodeEl.className = 'absolute cursor-move transition-shadow hover:shadow-lg rounded-xl flex items-center justify-between px-3 py-2 text-xs font-semibold';
        nodeEl.style.left = `${pos.x}px`;
        nodeEl.style.top = `${pos.y}px`;
        nodeEl.style.minWidth = '130px';

        if (n.kind === 'decision' || n.shape === 'diamond') {
          nodeEl.className += ' bg-amber-500/10 dark:bg-amber-950/60 border-2 border-amber-500 text-amber-700 dark:text-amber-300';
        } else if (n.kind === 'database' || n.shape === 'cylinder') {
          nodeEl.className += ' bg-emerald-500/10 dark:bg-emerald-950/60 border-2 border-emerald-500 text-emerald-700 dark:text-emerald-300';
        } else if (n.kind === 'start' || n.kind === 'end') {
          nodeEl.className += ' bg-sky-500/10 dark:bg-sky-950/60 border-2 border-sky-500 text-sky-700 dark:text-sky-300 rounded-full';
        } else {
          nodeEl.className += ' bg-white dark:bg-slate-900 border-2 border-indigo-500 text-slate-800 dark:text-slate-100 shadow-sm';
        }

        nodeEl.innerHTML = `
          <div class="flex-1 truncate select-none" ondblclick="editNodeLabelPrompt('${nodeId}', '${n.id}', '${escapeHtml(n.label)}')">${escapeHtml(n.label)}</div>
          <button onclick="event.stopPropagation(); dispatchComponentAction('${nodeId}', 'remove_diagram_node', { node_id: '${n.id}' })" class="ml-2 text-slate-400 hover:text-rose-500 text-xs">×</button>
        `;

        let startX, startY, origX, origY;
        nodeEl.onmousedown = (e) => {
          if (e.target.tagName === 'BUTTON' || e.target.tagName === 'INPUT') return;
          e.preventDefault();
          startX = e.clientX;
          startY = e.clientY;
          origX = parseFloat(nodeEl.style.left) || 0;
          origY = parseFloat(nodeEl.style.top) || 0;

          document.onmousemove = (me) => {
            const dx = me.clientX - startX;
            const dy = me.clientY - startY;
            const newX = Math.max(10, origX + dx);
            const newY = Math.max(10, origY + dy);
            nodeEl.style.left = `${newX}px`;
            nodeEl.style.top = `${newY}px`;
            n.position = { x: newX, y: newY };
            redrawEdges(nodeId, nodes, edges, svgLayer);
          };

          document.onmouseup = () => {
            document.onmousemove = null;
            document.onmouseup = null;
            const curX = parseFloat(nodeEl.style.left) || 0;
            const curY = parseFloat(nodeEl.style.top) || 0;
            dispatchComponentAction(nodeId, 'move_diagram_node', {
              node_id: n.id,
              position: { x: curX, y: curY }
            });
          };
        };

        nodesContainer.appendChild(nodeEl);
      });

      redrawEdges(nodeId, nodes, edges, svgLayer);
    }

    function redrawEdges(nodeId, nodes, edges, svgLayer) {
      if (!svgLayer) return;
      const defs = svgLayer.querySelector('defs');
      svgLayer.innerHTML = '';
      if (defs) svgLayer.appendChild(defs);

      const nodeMap = {};
      nodes.forEach(n => {
        const el = document.getElementById(`graph-node-${nodeId}-${n.id}`);
        if (el) {
          nodeMap[n.id] = {
            x: el.offsetLeft + el.offsetWidth / 2,
            y: el.offsetTop + el.offsetHeight / 2
          };
        } else if (n.position) {
          nodeMap[n.id] = { x: n.position.x + 65, y: n.position.y + 20 };
        }
      });

      edges.forEach(e => {
        const s = nodeMap[e.source];
        const t = nodeMap[e.target];
        if (!s || !t) return;

        const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
        const dx = t.x - s.x;
        const dy = t.y - s.y;
        const cx1 = s.x + dx * 0.5;
        const cy1 = s.y;
        const cx2 = s.x + dx * 0.5;
        const cy2 = t.y;
        path.setAttribute('d', `M ${s.x} ${s.y} C ${cx1} ${cy1}, ${cx2} ${cy2}, ${t.x} ${t.y}`);
        path.setAttribute('stroke', '#6366f1');
        path.setAttribute('stroke-width', '2');
        path.setAttribute('fill', 'none');
        path.setAttribute('marker-end', `url(#arrow-${nodeId})`);
        if (e.style === 'dotted') path.setAttribute('stroke-dasharray', '4 4');
        svgLayer.appendChild(path);

        if (e.label || e.condition) {
          const lblText = document.createElementNS('http://www.w3.org/2000/svg', 'text');
          lblText.setAttribute('x', String((s.x + t.x) / 2));
          lblText.setAttribute('y', String((s.y + t.y) / 2 - 4));
          lblText.setAttribute('fill', '#818cf8');
          lblText.setAttribute('font-size', '10px');
          lblText.setAttribute('font-family', 'JetBrains Mono, monospace');
          lblText.setAttribute('text-anchor', 'middle');
          lblText.textContent = e.label || e.condition;
          svgLayer.appendChild(lblText);
        }
      });
    }

    function editNodeLabelPrompt(nodeId, nId, curLabel) {
      const newLabel = prompt('Edit step label:', curLabel);
      if (newLabel && newLabel.trim() !== curLabel) {
        dispatchComponentAction(nodeId, 'edit_diagram_node', {
          node_id: nId,
          label: newLabel.trim()
        });
      }
    }

    function copyDiagramInspectorDsl() {
      const pre = document.getElementById('diagram-dsl-pre');
      if (pre && pre.textContent) {
        navigator.clipboard.writeText(pre.textContent);
      }
    }

    // ═════════════════════════════════════════════════════════════════════
    // INTERACTIVE COMPONENT RENDERERS (Covering all 100 components)
    // ═════════════════════════════════════════════════════════════════════

    function mountComponentRenderer(node, container) {
      const cid = node.component_id;
      const p = node.properties || {};
      if (window.AcreComponents?.mount(node, container, false)) return;
      container.classList.add('acre-diagram');

      // ── Universal Diagram Engine Components (Tier 1 & Tier 2) ───────────
      if (['diagram_viewer', 'flowchart_diagram', 'sequence_diagram', 'state_diagram', 'er_diagram'].includes(cid)) {
        renderDiagramViewer(node, container);
        return;
      }
      if (cid === 'diagram_editor') {
        renderDiagramEditor(node, container);
        return;
      }

      // ── Family D: Productivity ──────────────────────────────────────
      if (cid === 'task_list' || cid === 'todo_list_card') {
        const items = p.items || [];
        container.innerHTML = `
          <div class="space-y-2.5">
            <div class="space-y-1.5" id="task-items-${node.id}">
              ${items.length === 0 ? `
                <div class="py-5 text-center text-slate-400 dark:text-slate-500 text-xs italic">
                  No existing tasks match the criteria.
                </div>
              ` : items.map(item => `
                <div class="flex items-center justify-between p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 text-xs">
                  <label class="flex items-center gap-2.5 cursor-pointer">
                    <input type="checkbox" ${item.completed ? 'checked' : ''} 
                           onchange="dispatchComponentAction('${node.id}', 'toggle_item', { itemId: '${item.id}' })"
                           class="rounded text-indigo-600 focus:ring-indigo-500 h-4 w-4">
                    <span class="${item.completed ? 'line-through text-slate-400' : 'text-slate-800 dark:text-slate-200'}">${item.title}</span>
                  </label>
                  <span class="px-1.5 py-0.5 rounded text-[10px] font-mono uppercase ${item.priority === 'high' ? 'bg-rose-100 text-rose-700 dark:bg-rose-950 dark:text-rose-400' : 'bg-slate-200 dark:bg-slate-800 text-slate-600 dark:text-slate-400'}">${item.due || item.priority || 'Task'}</span>
                </div>
              `).join('')}
            </div>
            <div class="pt-2 flex gap-2">
              <input type="text" placeholder="Add a new task..." id="new-task-input-${node.id}"
                     onkeydown="if(event.key==='Enter'){ dispatchComponentAction('${node.id}', 'add_item', { title: this.value }); this.value=''; }"
                     class="flex-1 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg px-2.5 py-1.5 text-xs text-slate-800 dark:text-slate-200 focus:outline-none">
              <button onclick="const el=document.getElementById('new-task-input-${node.id}'); if(el.value){ dispatchComponentAction('${node.id}', 'add_item', { title: el.value }); el.value=''; }"
                      class="px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700">Add</button>
            </div>
          </div>
        `;
      }
      else if (cid === 'interactive_checklist') {
        const rawItems = p.items || [];
        const items = rawItems.map((item, idx) => {
          if (typeof item === 'string') {
            return { id: `item_${idx+1}`, title: item, completed: false };
          }
          return { id: item.id || `item_${idx+1}`, title: item.title || item.name || 'Item', completed: !!item.completed };
        });
        const completedCount = items.filter(i => i.completed).length;
        const pct = items.length ? Math.round((completedCount / items.length) * 100) : 0;
        container.innerHTML = `
          <div class="space-y-3">
            <div class="flex items-center justify-between text-xs">
              <span class="text-slate-500 font-medium">Completion Progress</span>
              <span class="font-bold text-indigo-600 dark:text-indigo-400">${completedCount} of ${items.length} (${pct}%)</span>
            </div>
            <div class="w-full bg-slate-200 dark:bg-slate-800 h-2 rounded-full overflow-hidden">
              <div class="bg-indigo-600 h-full transition-all duration-300" style="width: ${pct}%"></div>
            </div>
            <div class="space-y-1.5 pt-1">
              ${items.map(item => `
                <div class="flex items-center p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 text-xs">
                  <label class="flex items-center gap-2.5 cursor-pointer">
                    <input type="checkbox" ${item.completed ? 'checked' : ''}
                           onchange="dispatchComponentAction('${node.id}', 'toggle_item', { itemId: '${item.id}' })"
                           class="rounded text-indigo-600 focus:ring-indigo-500 h-4 w-4">
                    <span class="${item.completed ? 'line-through text-slate-400' : 'text-slate-800 dark:text-slate-200'}">${item.title}</span>
                  </label>
                </div>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'calendar_day_view') {
        const slots = p.slots || [];
        container.innerHTML = `
          <div class="space-y-3">
            <div class="flex items-center justify-between pb-1 border-b border-slate-100 dark:border-slate-800 text-xs">
              <span class="font-bold text-slate-800 dark:text-slate-200">${p.day_label || 'Schedule'}</span>
              <span class="text-slate-400">${slots.length} appointments</span>
            </div>
            <div class="space-y-2">
              ${slots.map(s => `
                <div class="flex items-start gap-3 p-2.5 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 text-xs">
                  <span class="px-2 py-1 rounded bg-indigo-50 dark:bg-indigo-950/80 text-indigo-600 dark:text-indigo-400 font-mono font-bold">${s.time}</span>
                  <div class="flex-1">
                    <div class="font-semibold text-slate-900 dark:text-slate-100">${s.title}</div>
                    <div class="text-[11px] text-slate-400">Duration: ${s.duration || '30m'}</div>
                  </div>
                </div>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'calendar_event_card') {
        container.innerHTML = `
          <div class="space-y-3">
            <div class="flex items-center justify-between">
              <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-indigo-100 text-indigo-800 dark:bg-indigo-950 dark:text-indigo-300 uppercase">${p.title || 'Meeting'}</span>
              <span class="text-xs text-slate-500 font-mono">${p.time || '14:00'}</span>
            </div>
            <div class="text-base font-bold text-slate-900 dark:text-white">${p.title || 'Discussion'}</div>
            <div class="space-y-1.5 text-xs text-slate-600 dark:text-slate-300">
              <div class="flex items-center gap-2">
                <span class="text-slate-400">Date:</span>
                <span class="font-semibold">${p.date || 'Tomorrow'}</span>
              </div>
              <div class="flex items-center gap-2">
                <span class="text-slate-400">Attendees:</span>
                <span class="font-semibold text-indigo-600 dark:text-indigo-400">${(p.attendees && p.attendees.length) ? p.attendees.join(', ') : (p.person || 'Team')}</span>
              </div>
              <div class="flex items-center gap-2">
                <span class="text-slate-400">Location:</span>
                <span>${p.location || 'Online Room'}</span>
              </div>
            </div>
            <div class="pt-2 flex gap-2">
              <button class="flex-1 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700">Confirm Event</button>
            </div>
          </div>
        `;
      }
      else if (cid === 'reminder_card') {
        container.innerHTML = `
          <div class="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 text-xs space-y-2">
            <div class="flex items-center justify-between">
              <span class="font-bold text-amber-800 dark:text-amber-300 flex items-center gap-1.5">
                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9"/></svg>
                ${p.title || 'Reminder Alert'}
              </span>
              <span class="px-2 py-0.5 rounded text-[10px] font-mono bg-amber-200 dark:bg-amber-900 text-amber-900 dark:text-amber-200">${p.offset || '-PT15M'}</span>
            </div>
            <p class="text-slate-700 dark:text-slate-300">Target: <strong>${p.parent_event || 'Upcoming Event'}</strong> at ${p.time || 'Scheduled Time'}</p>
          </div>
        `;
      }
      else if (cid === 'kanban_board') {
        const cols = p.columns || [];
        container.innerHTML = `
          <div class="grid grid-cols-3 gap-2 text-xs">
            ${cols.map(c => `
              <div class="p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 space-y-2">
                <div class="font-bold text-slate-700 dark:text-slate-300 text-[11px] uppercase">${c.title}</div>
                <div class="space-y-1.5">
                  ${(c.cards || []).map(card => `
                    <div class="p-1.5 rounded bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-[11px] shadow-sm">
                      ${card.title}
                    </div>
                  `).join('')}
                </div>
              </div>
            `).join('')}
          </div>
        `;
      }

      // ── Family B: Data Visualization ─────────────────────────────────
      else if (cid === 'kpi_card') {
        container.innerHTML = `
          <div class="space-y-2">
            <div class="flex items-center justify-between text-xs text-slate-500">
              <span>${p.metric || 'Metric'}</span>
              <span class="px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-[10px] font-mono">${p.period || 'Current'}</span>
            </div>
            <div class="text-3xl font-extrabold text-slate-900 dark:text-white">${p.value || '€ 0.00'}</div>
            <div class="flex items-center gap-1.5 text-xs font-semibold ${p.trend === 'down' ? 'text-rose-600' : 'text-emerald-600'}">
              <span>${p.trend === 'down' ? '↓' : '↑'}</span>
              <span>${p.delta || '+0.0%'}</span>
              <span class="text-slate-400 font-normal">vs prior period</span>
            </div>
          </div>
        `;
      }
      else if (cid === 'comparison_card') {
        container.innerHTML = `
          <div class="space-y-3 text-xs">
            <div class="flex justify-between items-center text-slate-500">
              <span class="font-bold">${p.metric_name || 'Comparison Target'}</span>
              <span class="font-mono text-indigo-600 dark:text-indigo-400 font-bold">${p.delta_value || '+0.0%'}</span>
            </div>
            <div class="grid grid-cols-2 gap-3 p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
              <div>
                <div class="text-slate-400 text-[11px]">${p.current_period || 'Current'}</div>
                <div class="text-base font-bold text-slate-900 dark:text-white mt-0.5">${p.current_value || '€ 0.00'}</div>
              </div>
              <div>
                <div class="text-slate-400 text-[11px]">${p.prior_period || 'Prior'}</div>
                <div class="text-base font-bold text-slate-500 mt-0.5">${p.prior_value || '€ 0.00'}</div>
              </div>
            </div>
          </div>
        `;
      }
      else if (cid === 'bar_chart') {
        const cats = p.categories || ['A', 'B', 'C', 'D'];
        const vals = p.values || [40, 60, 80, 50];
        const maxV = Math.max(...vals, 1);
        container.innerHTML = `
          <div class="space-y-3">
            <div class="text-xs font-bold text-slate-800 dark:text-slate-200">${p.title || 'Bar Chart'}</div>
            <div class="space-y-2 pt-1">
              ${cats.map((cat, i) => {
                const pct = Math.round((vals[i] / maxV) * 100);
                return `
                  <div class="space-y-1 text-xs">
                    <div class="flex justify-between text-[11px] text-slate-600 dark:text-slate-400">
                      <span>${cat}</span>
                      <span class="font-mono font-bold">${vals[i]}</span>
                    </div>
                    <div class="w-full bg-slate-100 dark:bg-slate-800 h-2.5 rounded-full overflow-hidden">
                      <div class="bg-indigo-600 h-full rounded-full transition-all duration-300" style="width: ${pct}%"></div>
                    </div>
                  </div>
                `;
              }).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'line_chart') {
        const labels = p.labels || ['M', 'T', 'W', 'T', 'F', 'S', 'S'];
        const series = (p.series && p.series[0]) ? p.series[0].data : [20, 35, 45, 40, 60, 75, 90];
        const maxV = Math.max(...series, 1);
        const pts = series.map((v, i) => {
          const x = 20 + i * (260 / (series.length - 1));
          const y = 90 - (v / maxV) * 70;
          return `${x},${y}`;
        }).join(' ');
        container.innerHTML = `
          <div class="space-y-2">
            <div class="text-xs font-bold text-slate-800 dark:text-slate-200">${p.title || 'Trend Line Chart'}</div>
            <svg viewBox="0 0 300 110" class="w-full h-24 overflow-visible">
              <polyline fill="none" stroke="var(--brand)" stroke-width="2.5" points="${pts}" stroke-linecap="round" stroke-linejoin="round"/>
              ${series.map((v, i) => {
                const x = 20 + i * (260 / (series.length - 1));
                const y = 90 - (v / maxV) * 70;
                return `<circle cx="${x}" cy="${y}" r="3.5" fill="var(--brand)" stroke="#ffffff" stroke-width="1.5"/>`;
              }).join('')}
            </svg>
            <div class="flex justify-between text-[10px] font-mono text-slate-400 px-2">
              ${labels.map(l => `<span>${l}</span>`).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'donut_chart') {
        const segs = p.segments || [
          { label: 'Engineering', value: 45, color: '#6366f1' },
          { label: 'Marketing', value: 30, color: '#10b981' },
          { label: 'Operations', value: 25, color: '#f59e0b' }
        ];
        container.innerHTML = `
          <div class="space-y-3">
            <div class="text-xs font-bold text-slate-800 dark:text-slate-200">${p.title || 'Donut Distribution'}</div>
            <div class="flex items-center gap-4">
              <div class="h-20 w-20 rounded-full border-8 border-indigo-600 flex items-center justify-center font-bold text-xs">100%</div>
              <div class="flex-1 space-y-1.5 text-xs">
                ${segs.map(s => `
                  <div class="flex justify-between items-center text-[11px]">
                    <span class="flex items-center gap-1.5">
                      <span class="h-2 w-2 rounded-full" style="background-color: ${s.color || '#6366f1'}"></span>
                      <span>${s.label}</span>
                    </span>
                    <span class="font-mono font-bold">${s.value}%</span>
                  </div>
                `).join('')}
              </div>
            </div>
          </div>
        `;
      }
      else if (cid === 'data_table') {
        const cols = p.columns || [{ key: 'name', label: 'Name' }, { key: 'status', label: 'Status' }];
        const rows = p.rows || [];
        container.innerHTML = `
          <div class="space-y-2">
            <div class="flex items-center justify-between text-xs">
              <span class="font-bold text-slate-800 dark:text-slate-200">${p.title || 'Data Table'}</span>
              <span class="text-[11px] text-slate-400">${rows.length} records</span>
            </div>
            <div class="overflow-x-auto">
              <table class="w-full text-left text-xs border-collapse">
                <thead class="border-b border-slate-200 dark:border-slate-800 text-slate-400 font-mono text-[11px]">
                  <tr>
                    ${cols.map(c => `
                      <th class="py-1.5 px-2 cursor-pointer hover:text-indigo-600"
                          onclick="dispatchComponentAction('${node.id}', 'sort', { column: '${c.key}' })">
                        ${c.label} ↕
                      </th>
                    `).join('')}
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-100 dark:divide-slate-800/60">
                  ${rows.map(r => `
                    <tr class="hover:bg-slate-50 dark:hover:bg-slate-900/40">
                      ${cols.map(c => `<td class="py-2 px-2 text-slate-800 dark:text-slate-200">${r[c.key] || ''}</td>`).join('')}
                    </tr>
                  `).join('')}
                </tbody>
              </table>
            </div>
          </div>
        `;
      }

      // ── Family E: Commerce & Finance ─────────────────────────────────
      else if (cid === 'expense_breakdown') {
        const cats = p.categories || [];
        container.innerHTML = `
          <div class="space-y-3">
            <div class="flex items-center justify-between">
              <span class="text-xs text-slate-500 font-medium">Total Expenditures</span>
              <span class="text-base font-extrabold text-slate-900 dark:text-white">${p.total_expense || '€ 0.00'}</span>
            </div>
            <div class="space-y-2">
              ${cats.map(c => `
                <div class="space-y-1 text-xs">
                  <div class="flex justify-between text-[11px]">
                    <span class="text-slate-700 dark:text-slate-300 font-medium">${c.name}</span>
                    <span class="font-mono font-bold">${c.amount} (${c.percentage}%)</span>
                  </div>
                  <div class="w-full bg-slate-100 dark:bg-slate-800 h-2 rounded-full overflow-hidden">
                    <div class="bg-indigo-600 h-full rounded-full" style="width: ${c.percentage}%"></div>
                  </div>
                </div>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'product_card') {
        container.innerHTML = `
          <div class="space-y-3">
            <div class="h-28 rounded-xl bg-slate-100 dark:bg-slate-900 flex items-center justify-center text-slate-400 text-xs">
              [Product Image Placeholder]
            </div>
            <div class="flex justify-between items-start">
              <div>
                <h4 class="font-bold text-sm text-slate-900 dark:text-white">${p.name || 'Product'}</h4>
                <div class="text-xs text-amber-500 mt-0.5">★ ${p.rating || 4.8} / 5.0</div>
              </div>
              <div class="text-base font-black text-indigo-600 dark:text-indigo-400">${p.price || '€ 99.00'}</div>
            </div>
            <button onclick="dispatchComponentAction('${node.id}', 'add_to_cart')"
                    class="w-full py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs transition">
              Add to Shopping Cart
            </button>
          </div>
        `;
      }
      else if (cid === 'shopping_cart') {
        const items = p.items || [];
        container.innerHTML = `
          <div class="space-y-3 text-xs">
            <div class="space-y-2">
              ${items.map(itm => `
                <div class="flex items-center justify-between p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
                  <div>
                    <div class="font-semibold text-slate-900 dark:text-white">${itm.name}</div>
                    <div class="text-[11px] text-slate-400">${itm.price}</div>
                  </div>
                  <div class="flex items-center gap-2">
                    <button onclick="dispatchComponentAction('${node.id}', 'edit_quantity', { itemId: '${itm.id}', delta: -1 })" class="h-6 w-6 rounded bg-slate-200 dark:bg-slate-800 flex items-center justify-center font-bold">-</button>
                    <span class="font-mono font-bold">${itm.quantity}</span>
                    <button onclick="dispatchComponentAction('${node.id}', 'edit_quantity', { itemId: '${itm.id}', delta: 1 })" class="h-6 w-6 rounded bg-slate-200 dark:bg-slate-800 flex items-center justify-center font-bold">+</button>
                  </div>
                </div>
              `).join('')}
            </div>
            <div class="pt-2 border-t border-slate-200 dark:border-slate-800 space-y-1 text-slate-600 dark:text-slate-400">
              <div class="flex justify-between"><span>Subtotal:</span><span class="font-mono">${p.subtotal || '€ 0.00'}</span></div>
              <div class="flex justify-between"><span>Tax (21%):</span><span class="font-mono">${p.tax || '€ 0.00'}</span></div>
              <div class="flex justify-between text-sm font-bold text-slate-900 dark:text-white pt-1">
                <span>Total:</span><span class="font-mono text-indigo-600 dark:text-indigo-400">${p.total || '€ 0.00'}</span>
              </div>
            </div>
            <button class="w-full py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs">Proceed to Checkout</button>
          </div>
        `;
      }

      // ── Family C: Forms & Input ──────────────────────────────────────
      else if (cid === 'form_container') {
        const fields = p.fields || [];
        container.innerHTML = `
          <div class="space-y-3 text-xs">
            ${fields.map(f => `
              <div class="space-y-1">
                <label class="font-semibold text-slate-700 dark:text-slate-300">${f.label}</label>
                ${f.type === 'textarea' ? `
                  <textarea rows="2" class="w-full bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-2 focus:outline-none">${f.value || ''}</textarea>
                ` : `
                  <input type="text" value="${f.value || ''}" class="w-full bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg px-2.5 py-1.5 focus:outline-none">
                `}
              </div>
            `).join('')}
            <button class="w-full py-2 rounded-xl bg-indigo-600 text-white font-semibold text-xs hover:bg-indigo-700">${p.submit_label || 'Save'}</button>
          </div>
        `;
      }
      else if (cid === 'wizard_form') {
        const step = p.current_step || 1;
        const total = p.total_steps || 3;
        container.innerHTML = `
          <div class="space-y-3 text-xs">
            <div class="flex items-center justify-between text-[11px] text-slate-500 font-mono">
              <span>Step ${step} of ${total}</span>
              <span class="font-bold text-indigo-600 dark:text-indigo-400">${p.step_title || 'Configuration'}</span>
            </div>
            <div class="w-full bg-slate-200 dark:bg-slate-800 h-2 rounded-full overflow-hidden">
              <div class="bg-indigo-600 h-full transition-all" style="width: ${(step/total)*100}%"></div>
            </div>
            <div class="p-4 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 text-center text-slate-600 dark:text-slate-300">
              Active configuration panel for Stage ${step}
            </div>
            <div class="flex justify-between pt-2">
              <button onclick="dispatchComponentAction('${node.id}', 'step_back')" ${step <= 1 ? 'disabled' : ''} class="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 disabled:opacity-40">Previous</button>
              <button onclick="dispatchComponentAction('${node.id}', 'step_forward')" ${step >= total ? 'disabled' : ''} class="px-4 py-1.5 rounded-lg bg-indigo-600 text-white font-semibold hover:bg-indigo-700 disabled:opacity-40">Next Step</button>
            </div>
          </div>
        `;
      }

      // ── Family A: Information ────────────────────────────────────────
      else if (cid === 'tabs_card') {
        const tabs = p.tabs || [];
        const activeId = p.active_tab_id || (tabs[0] ? tabs[0].id : '');
        const activeTab = tabs.find(t => t.id === activeId) || tabs[0] || {};
        container.innerHTML = `
          <div class="space-y-3 text-xs">
            <div class="flex border-b border-slate-200 dark:border-slate-800 gap-2">
              ${tabs.map(t => `
                <button onclick="dispatchComponentAction('${node.id}', 'select_tab', { tabId: '${t.id}' })"
                        class="py-1.5 px-3 border-b-2 font-semibold ${t.id === activeId ? 'border-indigo-600 text-indigo-600' : 'border-transparent text-slate-400 hover:text-slate-600'}">
                  ${t.label}
                </button>
              `).join('')}
            </div>
            <div class="p-3 rounded-lg bg-slate-50 dark:bg-slate-900/60 text-slate-700 dark:text-slate-300">
              ${activeTab.content || 'Content area'}
            </div>
          </div>
        `;
      }
      else if (cid === 'accordion_card' || cid === 'accordion_panel') {
        const items = p.items || [];
        const activeIdx = p.active_index || 0;
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            ${items.map((itm, i) => `
              <div class="rounded-lg border border-slate-200 dark:border-slate-800 overflow-hidden">
                <button onclick="dispatchComponentAction('${node.id}', 'toggle_accordion', { index: ${i === activeIdx ? -1 : i} })"
                        class="w-full p-2.5 bg-slate-50 dark:bg-slate-900/60 font-semibold text-left flex justify-between items-center text-slate-800 dark:text-slate-200">
                  <span>${itm.title}</span>
                  <span class="text-slate-400 font-mono">${i === activeIdx ? '−' : '+'}</span>
                </button>
                ${i === activeIdx ? `<div class="p-2.5 bg-white dark:bg-slate-950 text-slate-600 dark:text-slate-300 border-t border-slate-200 dark:border-slate-800">${itm.content}</div>` : ''}
              </div>
            `).join('')}
          </div>
        `;
      }
      else if (cid === 'scatter_plot') {
        const pts = p.points || [
          { x: 0.32, y: 100, label: 'Fast-Path' },
          { x: 8.31, y: 100, label: 'Adaptive B12' },
          { x: 159.5, y: 98.5, label: 'Dense GPU' },
          { x: 4807, y: 94.2, label: 'LLM Baseline' }
        ];
        const xVals = pts.map(pt => Number(pt.x) || 0);
        const yVals = pts.map(pt => Number(pt.y) || 0);
        const minX = Math.min(...xVals, 0);
        const maxX = Math.max(...xVals, 100);
        const minY = Math.min(...yVals, 80);
        const maxY = Math.max(...yVals, 100);
        const svgW = 280, svgH = 120, pad = 30;
        
        const isLog = (maxX / Math.max(minX, 0.01)) > 50;
        const plotPts = pts.map(pt => {
          const vx = Number(pt.x) || 0;
          const vy = Number(pt.y) || 0;
          const normX = isLog 
            ? (Math.log10(Math.max(vx, 0.1)) - Math.log10(Math.max(minX, 0.1))) / (Math.log10(Math.max(maxX, 0.1)) - Math.log10(Math.max(minX, 0.1)) || 1)
            : (vx - minX) / (maxX - minX || 1);
          const normY = (vy - minY) / (maxY - minY || 1);
          const cx = pad + normX * (svgW - pad * 2);
          const cy = (svgH - pad) - normY * (svgH - pad * 2);
          return { ...pt, cx, cy };
        });

        container.innerHTML = `
          <div class="space-y-3 text-xs">
            <div class="flex items-center justify-between">
              <span class="font-bold text-slate-800 dark:text-slate-200">${p.title || 'Scatter Coordinate Plot'}</span>
              <span class="text-[11px] font-mono text-slate-400">${p.x_label || 'X'} vs ${p.y_label || 'Y'}</span>
            </div>
            <div class="p-2 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
              <svg viewBox="0 0 ${svgW} ${svgH}" class="w-full h-28 overflow-visible font-mono text-[9px]">
                <line x1="${pad}" y1="${svgH - pad}" x2="${svgW - pad}" y2="${svgH - pad}" stroke="#94a3b8" stroke-width="1.5"/>
                <line x1="${pad}" y1="${pad - 10}" x2="${pad}" y2="${svgH - pad}" stroke="#94a3b8" stroke-width="1.5"/>
                <line x1="${pad}" y1="${svgH/2}" x2="${svgW - pad}" y2="${svgH/2}" stroke="#cbd5e1" stroke-dasharray="3,3" stroke-width="0.75" class="dark:stroke-slate-700"/>
                <text x="${svgW - pad}" y="${svgH - 8}" fill="#94a3b8" text-anchor="end">${p.x_label || 'X'}</text>
                <text x="${pad}" y="${pad - 14}" fill="#94a3b8">${p.y_label || 'Y'}</text>
                ${plotPts.map(pt => `
                  <g>
                    <circle cx="${pt.cx}" cy="${pt.cy}" r="4.5" fill="var(--brand)" stroke="#ffffff" stroke-width="1.5"/>
                    <text x="${pt.cx}" y="${pt.cy - 7}" fill="#475569" class="dark:fill-slate-300 font-bold" text-anchor="middle">${pt.label || ''}</text>
                  </g>
                `).join('')}
              </svg>
            </div>
            <div class="divide-y divide-slate-100 dark:divide-slate-800/60">
              ${pts.map(pt => `
                <div class="flex justify-between items-center py-1 text-[11px]">
                  <span class="font-medium text-slate-700 dark:text-slate-300 flex items-center gap-1.5">
                    <span class="h-2 w-2 rounded-full bg-indigo-500"></span>
                    ${pt.label || 'Point'}
                  </span>
                  <span class="font-mono text-slate-500">${p.x_label || 'x'}: <strong>${pt.x}</strong>, ${p.y_label || 'y'}: <strong>${pt.y}</strong></span>
                </div>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'sparkline_card') {
        const data = p.data || [12, 14, 18, 15, 22, 28, 25, 34, 42];
        const maxV = Math.max(...data, 1);
        const pts = data.map((v, i) => `${i * (140 / (data.length - 1))},${35 - (v / maxV) * 28}`).join(' ');
        container.innerHTML = `
          <div class="space-y-2">
            <div class="flex justify-between items-center text-xs text-slate-500">
              <span>${p.title || 'Sparkline Telemetry'}</span>
              <span class="text-emerald-600 font-bold font-mono">${p.trend || '+15.4%'}</span>
            </div>
            <div class="flex items-end justify-between gap-4">
              <div class="text-2xl font-black text-slate-900 dark:text-white">${p.current_value || p.value || '1,280'}</div>
              <svg viewBox="0 0 140 38" class="w-28 h-8 overflow-visible">
                <polyline fill="none" stroke="#10b981" stroke-width="2" points="${pts}" stroke-linecap="round" stroke-linejoin="round"/>
              </svg>
            </div>
          </div>
        `;
      }
      else if (cid === 'gauge_card' || cid === 'gauge_chart') {
        const val = Number(p.value !== undefined ? p.value : 75);
        const minV = Number(p.min_val !== undefined ? p.min_val : (p.min_value !== undefined ? p.min_value : 0));
        const maxV = Number(p.max_val !== undefined ? p.max_val : (p.max_value !== undefined ? p.max_value : 100));
        const pct = Math.min(Math.max((val - minV) / (maxV - minV || 1), 0), 1);
        container.innerHTML = `
          <div class="space-y-2 text-center text-xs">
            <div class="font-bold text-slate-700 dark:text-slate-300">${p.title || 'Gauge Meter'}</div>
            <div class="relative flex flex-col items-center justify-center pt-2">
              <svg viewBox="0 0 180 100" class="w-40 h-24 overflow-visible">
                <path d="M 20 90 A 70 70 0 0 1 160 90" fill="none" stroke="#e2e8f0" stroke-width="14" stroke-linecap="round" class="dark:stroke-slate-800"/>
                <path d="M 20 90 A 70 70 0 0 1 160 90" fill="none" stroke="var(--brand)" stroke-width="14" stroke-linecap="round"
                      stroke-dasharray="220" stroke-dashoffset="${220 - pct * 220}"/>
              </svg>
              <div class="text-2xl font-black text-slate-900 dark:text-white -mt-7">${val} <span class="text-xs font-normal text-slate-400">${p.unit || '%'}</span></div>
            </div>
            <div class="flex justify-between text-[10px] font-mono text-slate-400 px-6">
              <span>Min: ${minV}${p.unit || ''}</span>
              <span>Max: ${maxV}${p.unit || ''}</span>
            </div>
            <div class="pt-2 px-4 space-y-1 border-t border-slate-100 dark:border-slate-800/60">
              <div class="flex justify-between items-center text-[10px] text-slate-400">
                <span>Interactief aanpassen:</span>
                <span class="font-mono font-bold text-indigo-600 dark:text-indigo-400">${val} ${p.unit || '%'}</span>
              </div>
              <input type="range" min="${minV}" max="${maxV}" step="1" value="${val}"
                     oninput="dispatchComponentAction('${node.id}', 'update_gauge', { value: this.value })"
                     class="w-full accent-indigo-600 cursor-pointer">
            </div>
          </div>
        `;
      }
      else if (cid === 'funnel_chart') {
        const stages = p.stages || [
          { name: 'Visitors', value: '10,000', percentage: 100 },
          { name: 'Signups', value: '3,200', percentage: 32 },
          { name: 'Qualified', value: '1,400', percentage: 14 },
          { name: 'Converted', value: '620', percentage: 6.2 }
        ];
        container.innerHTML = `
          <div class="space-y-2.5 text-xs">
            <div class="font-bold text-slate-800 dark:text-slate-200">${p.title || 'Conversion Funnel'}</div>
            <div class="space-y-1.5 pt-1">
              ${stages.map((st, i) => `
                <div class="space-y-1">
                  <div class="flex justify-between text-[11px] text-slate-600 dark:text-slate-400">
                    <span class="font-medium">${st.name}</span>
                    <span class="font-mono font-bold">${st.value} (${st.percentage}%)</span>
                  </div>
                  <div class="w-full bg-slate-100 dark:bg-slate-800 h-2.5 rounded overflow-hidden flex justify-center">
                    <div class="bg-indigo-600 h-full rounded transition-all duration-300" style="width: ${st.percentage}%"></div>
                  </div>
                </div>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'area_chart') {
        const labels = p.labels || ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'];
        const values = (p.series && p.series[0]) ? p.series[0].data : (p.values || [25, 45, 30, 65, 80, 95]);
        const maxV = Math.max(...values, 1);
        const w = 280, h = 80;
        const pts = values.map((v, i) => `${i * (w / (values.length - 1))},${h - (v / maxV) * (h - 10)}`);
        const polyPts = pts.join(' ');
        const areaPts = `0,${h} ${polyPts} ${w},${h}`;
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <div class="font-bold text-slate-800 dark:text-slate-200">${p.title || 'Area Chart'}</div>
            <svg viewBox="0 0 ${w} ${h}" class="w-full h-24 overflow-visible">
              <defs>
                <linearGradient id="area-grad-${node.id}" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stop-color="#6366f1" stop-opacity="0.35"/>
                  <stop offset="100%" stop-color="#6366f1" stop-opacity="0.0"/>
                </linearGradient>
              </defs>
              <polygon fill="url(#area-grad-${node.id})" points="${areaPts}"/>
              <polyline fill="none" stroke="var(--brand)" stroke-width="2.5" points="${polyPts}" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
            <div class="flex justify-between text-[10px] font-mono text-slate-400 px-1">
              ${labels.map(l => `<span>${l}</span>`).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'text_block') {
        const sizeClass = p.size === 'lg' ? 'text-base' : p.size === 'xl' ? 'text-lg font-bold' : p.size === 'sm' ? 'text-xs' : 'text-sm';
        const alignClass = p.align === 'center' ? 'text-center' : p.align === 'right' ? 'text-right' : 'text-left';
        container.innerHTML = `
          <div class="${sizeClass} ${alignClass} text-slate-800 dark:text-slate-200 leading-relaxed font-sans">
            ${p.content || p.text || 'Informational text content.'}
          </div>
        `;
      }
      else if (cid === 'rich_text') {
        const md = p.markdown || p.content || '';
        const html = md
          .replace(/^### (.*$)/gim, '<h3 class="text-sm font-bold text-slate-900 dark:text-white mt-2 mb-1">$1</h3>')
          .replace(/^## (.*$)/gim, '<h2 class="text-base font-bold text-slate-900 dark:text-white mt-3 mb-1">$1</h2>')
          .replace(/^# (.*$)/gim, '<h1 class="text-lg font-extrabold text-slate-900 dark:text-white mt-3 mb-1.5">$1</h1>')
          .replace(/\*\*(.*)\*\*/gim, '<strong class="font-bold text-slate-900 dark:text-white">$1</strong>')
          .replace(/\*(.*)\*/gim, '<em class="italic">$1</em>')
          .replace(/\[([^\]]+)\]\(([^)]+)\)/gim, '<a href="$2" target="_blank" class="text-indigo-600 hover:underline">$1</a>')
          .replace(/\n/gim, '<br/>');
        container.innerHTML = `
          <div class="text-xs text-slate-700 dark:text-slate-300 leading-relaxed space-y-2">
            ${html}
          </div>
        `;
      }
      else if (cid === 'heading_card') {
        container.innerHTML = `
          <div class="space-y-1.5">
            ${p.badge ? `<span class="px-2 py-0.5 rounded text-[10px] font-bold bg-indigo-100 text-indigo-800 dark:bg-indigo-950 dark:text-indigo-300 uppercase">${p.badge}</span>` : ''}
            <h2 class="text-lg font-bold text-slate-900 dark:text-white tracking-tight">${p.title || 'Section Heading'}</h2>
            ${p.subtitle ? `<p class="text-xs text-slate-500 dark:text-slate-400">${p.subtitle}</p>` : ''}
            ${p.divider ? `<div class="border-b border-slate-200 dark:border-slate-800 pt-2"></div>` : ''}
          </div>
        `;
      }
      else if (cid === 'badge_group') {
        const badges = p.badges || [{ label: 'Beta', color: 'indigo' }, { label: 'Active', color: 'emerald' }];
        container.innerHTML = `
          <div class="space-y-2">
            ${p.title ? `<div class="text-xs font-bold text-slate-700 dark:text-slate-300">${p.title}</div>` : ''}
            <div class="flex flex-wrap gap-2">
              ${badges.map(b => `
                <span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-slate-100 dark:bg-slate-800 text-slate-800 dark:text-slate-200 border border-slate-200 dark:border-slate-700">
                  <span class="h-2 w-2 rounded-full bg-indigo-500"></span>
                  <span>${b.label || b}</span>
                  ${b.count ? `<span class="px-1.5 py-0.2 rounded-full text-[10px] bg-slate-200 dark:bg-slate-700 font-mono">${b.count}</span>` : ''}
                </span>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'key_value_details' || cid === 'key_value_display') {
        const rawEntries = p.entries || p.items || [];
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <div class="flex justify-between items-center pb-1 border-b border-slate-100 dark:border-slate-800">
              <span class="font-bold text-slate-800 dark:text-slate-200">${p.title || 'Details'}</span>
              <span class="text-[11px] text-slate-400">${rawEntries.length} items</span>
            </div>
            <div class="divide-y divide-slate-100 dark:divide-slate-800/60">
              ${rawEntries.map(it => `
                <div class="py-2 flex justify-between items-center">
                  <span class="text-slate-500 dark:text-slate-400 font-medium">${it.label || it.key}</span>
                  <span class="font-mono font-bold text-slate-800 dark:text-slate-200">${it.value}</span>
                </div>
              `).join('')}
            </div>
            <div class="pt-2 flex gap-2 border-t border-slate-100 dark:border-slate-800/60">
              <input type="text" placeholder="Label..." id="new-kv-label-${node.id}" class="w-28 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg px-2 py-1 text-xs focus:outline-none">
              <input type="text" placeholder="Waarde..." id="new-kv-value-${node.id}"
                     onkeydown="if(event.key==='Enter'){ const l=document.getElementById('new-kv-label-${node.id}'); if(this.value.trim()){ dispatchComponentAction('${node.id}', 'add_entry', { label: l?l.value.trim():'Item', value: this.value.trim() }); this.value=''; if(l) l.value=''; } }"
                     class="flex-1 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg px-2.5 py-1 text-xs focus:outline-none">
              <button onclick="const lEl=document.getElementById('new-kv-label-${node.id}'); const vEl=document.getElementById('new-kv-value-${node.id}'); if(vEl && vEl.value.trim()){ dispatchComponentAction('${node.id}', 'add_entry', { label: lEl?lEl.value.trim():'Item', value: vEl.value.trim() }); vEl.value=''; if(lEl) lEl.value=''; }"
                      class="px-2.5 py-1 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 whitespace-nowrap">+ Toevoegen</button>
            </div>
          </div>
        `;
      }
      else if (cid === 'profile_card' || cid === 'avatar_card') {
        const name = p.name || 'User Name';
        const initials = name.split(' ').map(w => w[0]).join('').slice(0, 2).toUpperCase();
        container.innerHTML = `
          <div class="flex items-start gap-3 text-xs">
            <div class="h-12 w-12 rounded-full bg-gradient-to-tr from-indigo-600 to-violet-500 flex items-center justify-center font-bold text-white text-sm shadow-sm flex-shrink-0">
              ${initials}
            </div>
            <div class="flex-1 space-y-1">
              <div class="font-bold text-sm text-slate-900 dark:text-white">${name}</div>
              <div class="text-slate-500 dark:text-slate-400 font-medium">${p.role || 'Member'} • <span class="font-mono text-slate-400">${p.email || 'user@example.com'}</span></div>
              ${p.bio ? `<p class="text-[11px] text-slate-600 dark:text-slate-300 leading-relaxed pt-1">${p.bio}</p>` : ''}
              <div class="flex items-center gap-1.5 text-[11px] text-emerald-600 dark:text-emerald-400 pt-0.5">
                <span class="h-1.5 w-1.5 rounded-full bg-emerald-500"></span>
                <span>${p.status || 'Active'}</span>
              </div>
            </div>
          </div>
        `;
      }
      else if (cid === 'status_pill') {
        const isUp = (p.status_type || 'operational').toLowerCase() === 'operational';
        container.innerHTML = `
          <div class="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs">
            <div class="flex items-center gap-2.5">
              <span class="h-3 w-3 rounded-full ${isUp ? 'bg-emerald-500 animate-pulse' : 'bg-rose-500'}"></span>
              <div>
                <div class="font-bold text-slate-900 dark:text-white">${p.label || 'System Core'}</div>
                <div class="text-[10px] text-slate-400 font-mono">Uptime: ${p.uptime || '99.99%'}</div>
              </div>
            </div>
            <span class="px-2 py-0.5 rounded text-[10px] font-bold font-mono ${isUp ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300' : 'bg-rose-100 text-rose-800'} uppercase">
              ${p.status_code || (isUp ? 'OPERATIONAL' : 'DEGRADED')}
            </span>
          </div>
        `;
      }
      else if (cid === 'callout_card' || cid === 'alert_banner') {
        const sev = p.variant || p.severity || 'info';
        const colors = sev === 'error' || sev === 'danger' ? 'bg-rose-50 border-rose-200 text-rose-800 dark:bg-rose-950/40 dark:border-rose-900 dark:text-rose-300'
          : sev === 'warning' ? 'bg-amber-50 border-amber-200 text-amber-800 dark:bg-amber-950/40 dark:border-amber-900 dark:text-amber-300'
          : sev === 'success' ? 'bg-emerald-50 border-emerald-200 text-emerald-800 dark:bg-emerald-950/40 dark:border-emerald-900 dark:text-emerald-300'
          : 'bg-indigo-50 border-indigo-200 text-indigo-800 dark:bg-indigo-950/40 dark:border-indigo-900 dark:text-indigo-300';
        container.innerHTML = `
          <div class="p-3.5 rounded-xl border ${colors} text-xs space-y-1.5">
            <div class="flex items-center justify-between font-bold">
              <span>${p.title || 'Notification'}</span>
              ${p.dismissible ? '<button class="opacity-60 hover:opacity-100 font-mono text-[11px]">✕</button>' : ''}
            </div>
            <p class="leading-relaxed opacity-95">${p.message || p.content || 'Important update.'}</p>
          </div>
        `;
      }
      else if (cid === 'info_card') {
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <div class="flex items-center gap-2">
              <span class="p-1.5 rounded-lg bg-indigo-50 dark:bg-indigo-950 text-indigo-600 font-bold">ℹ</span>
              <h4 class="font-bold text-slate-900 dark:text-white">${p.title || 'Information Overview'}</h4>
            </div>
            <p class="text-slate-600 dark:text-slate-300 leading-relaxed">${p.description || p.content || 'Key operational notes for this section.'}</p>
            ${p.link_text ? `<a href="${p.link_url || '#'}" class="inline-block text-indigo-600 dark:text-indigo-400 font-semibold hover:underline mt-1">${p.link_text} →</a>` : ''}
          </div>
        `;
      }
      else if (cid === 'quote_card') {
        container.innerHTML = `
          <div class="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/40 border-l-4 border-indigo-600 text-xs space-y-2">
            <p class="italic text-slate-700 dark:text-slate-300">"${p.quote || 'Architecture is frozen and verified.'}"</p>
            <div class="flex items-center justify-between text-[11px] text-slate-400">
              <span class="font-bold text-slate-600 dark:text-slate-300">— ${p.author || 'ACRE Core'}</span>
              <span>${p.source || 'v7.0-GA'}</span>
            </div>
          </div>
        `;
      }
      else if (cid === 'text_input' || cid === 'single_input') {
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <label class="font-semibold text-slate-700 dark:text-slate-300">${p.label || 'Input Field'} ${p.required ? '<span class="text-rose-500">*</span>' : ''}</label>
            <div class="flex gap-2">
              <input type="text" placeholder="${p.placeholder || 'Enter value...'}" value="${p.value || ''}"
                     class="flex-1 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg px-3 py-2 text-xs focus:outline-none">
              <button class="px-4 py-2 rounded-lg bg-indigo-600 text-white font-semibold hover:bg-indigo-700">Submit</button>
            </div>
            ${p.helper_text ? `<p class="text-[11px] text-slate-400">${p.helper_text}</p>` : ''}
          </div>
        `;
      }
      else if (cid === 'multiline_input' || cid === 'textarea_input') {
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <label class="font-semibold text-slate-700 dark:text-slate-300">${p.label || 'Notes / Comments'}</label>
            <textarea rows="${p.rows || 3}" placeholder="${p.placeholder || 'Type here...'}"
                      class="w-full bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-2.5 text-xs focus:outline-none">${p.value || ''}</textarea>
            <div class="flex justify-between items-center text-[11px] text-slate-400">
              <span>Multiline formatting supported</span>
              <button class="px-3 py-1 rounded bg-indigo-600 text-white font-semibold">Save Notes</button>
            </div>
          </div>
        `;
      }
      else if (cid === 'number_input') {
        const val = p.value !== undefined ? p.value : 25;
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <label class="font-semibold text-slate-700 dark:text-slate-300">${p.label || 'Numeric Value'}</label>
            <div class="flex items-center gap-3">
              <input type="number" min="${p.min || 0}" max="${p.max || 1000}" step="${p.step || 1}" value="${val}"
                     class="w-32 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg px-3 py-2 text-xs font-mono font-bold focus:outline-none">
              <span class="text-slate-500 font-mono text-xs font-bold">${p.unit || ''}</span>
              <div class="text-[11px] text-slate-400">Range: [${p.min || 0} - ${p.max || 1000}]</div>
            </div>
          </div>
        `;
      }
      else if (cid === 'date_picker') {
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <label class="font-semibold text-slate-700 dark:text-slate-300">${p.label || 'Select Date'}</label>
            <input type="date" value="${p.selected_date || '2026-10-16'}" class="bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg px-3 py-2 text-xs focus:outline-none w-full">
            <div class="flex gap-2 pt-1 font-mono text-[11px]">
              <span class="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800">Today</span>
              <span class="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800">Tomorrow</span>
              <span class="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800">Next Week</span>
            </div>
          </div>
        `;
      }
      else if (cid === 'time_picker') {
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <label class="font-semibold text-slate-700 dark:text-slate-300">${p.label || 'Select Time'}</label>
            <input type="time" value="${p.selected_time || '14:30'}" class="bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg px-3 py-2 text-xs focus:outline-none w-full">
            <div class="flex gap-2 pt-1 font-mono text-[11px]">
              <span class="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800">09:00</span>
              <span class="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800">12:00</span>
              <span class="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800">15:00</span>
            </div>
          </div>
        `;
      }
      else if (cid === 'dropdown_select') {
        const opts = p.options || ['Standard', 'Expedited', 'Overnight'];
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <label class="font-semibold text-slate-700 dark:text-slate-300">${p.label || 'Select Option'}</label>
            <select class="w-full bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg px-3 py-2 text-xs focus:outline-none">
              ${opts.map(o => `<option ${o === p.selected_value ? 'selected' : ''}>${o}</option>`).join('')}
            </select>
          </div>
        `;
      }
      else if (cid === 'multi_select') {
        const opts = p.available_options || ['Frontend', 'Backend', 'QA', 'Design', 'DevOps'];
        const selected = p.selected_values || ['Frontend', 'Backend'];
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <label class="font-semibold text-slate-700 dark:text-slate-300">${p.label || 'Multi-Select Tags'}</label>
            <div class="flex flex-wrap gap-1.5">
              ${opts.map(o => {
                const isSel = selected.includes(o);
                return `
                  <span class="px-2.5 py-1 rounded-full text-xs font-semibold cursor-pointer transition ${isSel ? 'bg-indigo-600 text-white' : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300'}">
                    ${isSel ? '✓ ' : '+ '}${o}
                  </span>
                `;
              }).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'toggle_switch') {
        const chk = !!p.is_checked;
        container.innerHTML = `
          <div class="flex items-center justify-between p-2 text-xs">
            <div>
              <div class="font-bold text-slate-900 dark:text-white">${p.label || 'Enable Setting'}</div>
              <div class="text-[11px] text-slate-400">${p.description || 'Active toggle mode'}</div>
            </div>
            <div class="w-11 h-6 bg-indigo-600 rounded-full relative cursor-pointer p-0.5">
              <div class="w-5 h-5 bg-white rounded-full shadow-md transform ${chk ? 'translate-x-5' : 'translate-x-0'} transition"></div>
            </div>
          </div>
        `;
      }
      else if (cid === 'checkbox_group') {
        const opts = p.options || [
          { id: '1', label: 'Email Notifications', checked: true },
          { id: '2', label: 'SMS Alerts', checked: false }
        ];
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <div class="font-bold text-slate-800 dark:text-slate-200">${p.title || 'Checkboxes'}</div>
            <div class="space-y-1.5">
              ${opts.map(o => `
                <label class="flex items-center gap-2 p-1.5 rounded hover:bg-slate-50 dark:hover:bg-slate-900/60 cursor-pointer">
                  <input type="checkbox" ${o.checked ? 'checked' : ''} class="rounded text-indigo-600 focus:ring-indigo-500 h-4 w-4">
                  <span class="text-slate-700 dark:text-slate-300">${o.label}</span>
                </label>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'radio_group') {
        const opts = p.options || [
          { id: 'standard', label: 'Standard Delivery', description: '3-5 business days' },
          { id: 'express', label: 'Express Delivery', description: 'Next day guaranteed' }
        ];
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <div class="font-bold text-slate-800 dark:text-slate-200">${p.title || 'Select Option'}</div>
            <div class="space-y-2">
              ${opts.map((o, idx) => `
                <label class="flex items-start gap-2.5 p-2 rounded-lg border border-slate-200 dark:border-slate-800 cursor-pointer hover:border-indigo-500">
                  <input type="radio" name="rg_${node.id}" ${idx === 0 ? 'checked' : ''} class="mt-0.5 text-indigo-600">
                  <div>
                    <div class="font-semibold text-slate-900 dark:text-white">${o.label}</div>
                    <div class="text-[11px] text-slate-400">${o.description || ''}</div>
                  </div>
                </label>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'slider_control') {
        const val = p.current_value || 50;
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <div class="flex justify-between items-center">
              <label class="font-semibold text-slate-700 dark:text-slate-300">${p.label || 'Adjust Value'}</label>
              <span class="font-mono font-bold text-indigo-600 dark:text-indigo-400">${val} ${p.unit || ''}</span>
            </div>
            <input type="range" min="${p.min_value || 0}" max="${p.max_value || 100}" step="${p.step || 1}" value="${val}"
                   class="w-full accent-indigo-600 cursor-pointer">
            <div class="flex justify-between text-[10px] font-mono text-slate-400">
              <span>${p.min_value || 0}</span>
              <span>${p.max_value || 100}</span>
            </div>
          </div>
        `;
      }
      else if (cid === 'calendar_month_view') {
        const days = Array.from({length: 31}, (_, i) => i + 1);
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <div class="flex justify-between items-center font-bold text-slate-800 dark:text-slate-200 pb-1 border-b border-slate-100 dark:border-slate-800">
              <span>${p.month_label || 'October'} ${p.year || '2026'}</span>
              <span class="text-indigo-600 font-mono text-[11px]">Today: 16</span>
            </div>
            <div class="grid grid-cols-7 gap-1 text-center font-mono text-[10px] text-slate-400 pt-1">
              <span>Mo</span><span>Tu</span><span>We</span><span>Th</span><span>Fr</span><span>Sa</span><span>Su</span>
            </div>
            <div class="grid grid-cols-7 gap-1 text-center font-mono text-xs">
              ${days.map(d => `
                <div class="py-1 rounded ${d === 16 ? 'bg-indigo-600 text-white font-bold' : d % 7 === 0 ? 'text-slate-400' : 'hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300'}">
                  ${d}
                </div>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'timeline_card') {
        const events = p.events || [
          { timestamp: '10:00', title: 'Architecture Freeze', status: 'completed' },
          { timestamp: '14:30', title: 'Release Build', status: 'in_progress' }
        ];
        container.innerHTML = `
          <div class="space-y-3 text-xs">
            <div class="flex justify-between items-center pb-1 border-b border-slate-100 dark:border-slate-800">
              <span class="font-bold text-slate-800 dark:text-slate-200">${p.title || 'Timeline'}</span>
              <span class="text-[11px] text-slate-400">${events.length} gebeurtenissen</span>
            </div>
            <div class="relative pl-4 space-y-3 before:absolute before:left-1.5 before:top-2 before:bottom-2 before:w-0.5 before:bg-indigo-200 dark:before:bg-indigo-900">
              ${events.map((ev, eIdx) => `
                <div class="relative flex items-start justify-between group">
                  <div class="relative flex-1">
                    <div class="absolute -left-4 top-1.5 h-2.5 w-2.5 rounded-full ${ev.status === 'completed' ? 'bg-emerald-500' : 'bg-indigo-600'} border-2 border-white dark:border-slate-900"></div>
                    <div class="font-semibold text-slate-900 dark:text-white">${ev.title}</div>
                    <div class="text-[10px] text-slate-400 font-mono">${ev.timestamp}</div>
                    ${ev.description ? `<p class="text-[11px] text-slate-500 mt-0.5">${ev.description}</p>` : ''}
                  </div>
                  <button onclick="dispatchComponentAction('${node.id}', 'remove_timeline_event', { index: ${eIdx} })"
                          class="opacity-60 hover:opacity-100 text-rose-500 hover:text-rose-700 px-1 py-0.5 rounded text-[10px]" title="Verwijder stap">✕</button>
                </div>
              `).join('')}
            </div>
            <div class="pt-2 flex gap-2 border-t border-slate-100 dark:border-slate-800/60">
              <input type="text" placeholder="14:00" id="new-event-time-${node.id}" class="w-16 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg px-2 py-1 text-xs font-mono focus:outline-none">
              <input type="text" placeholder="Gebeurtenis / Stap toevoegen..." id="new-event-title-${node.id}"
                     onkeydown="if(event.key==='Enter'){ const t=document.getElementById('new-event-time-${node.id}'); if(this.value.trim()){ dispatchComponentAction('${node.id}', 'add_timeline_event', { time: t?t.value.trim():'12:00', title: this.value.trim() }); this.value=''; } }"
                     class="flex-1 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg px-2.5 py-1 text-xs focus:outline-none">
              <button onclick="const tEl=document.getElementById('new-event-time-${node.id}'); const titleEl=document.getElementById('new-event-title-${node.id}'); if(titleEl && titleEl.value.trim()){ dispatchComponentAction('${node.id}', 'add_timeline_event', { time: tEl?tEl.value.trim():'12:00', title: titleEl.value.trim() }); titleEl.value=''; }"
                      class="px-2.5 py-1 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 whitespace-nowrap">+ Stap</button>
            </div>
          </div>
        `;
      }
      else if (cid === 'notes_editor' || cid === 'notes_panel') {
        const content = p.body || p.content || '';
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <div class="flex justify-between items-center pb-1 border-b border-slate-100 dark:border-slate-800">
              <span class="font-bold text-slate-900 dark:text-white">${p.title || 'Document Notes'}</span>
              <span class="text-[10px] text-slate-400 font-mono">${p.last_modified || 'Autosaved'}</span>
            </div>
            <textarea id="notes-textarea-${node.id}" rows="5"
                      class="w-full p-3 rounded-xl bg-amber-50/50 dark:bg-slate-900/60 border border-amber-200/50 dark:border-slate-800 text-slate-700 dark:text-slate-300 leading-relaxed font-sans text-xs focus:outline-none focus:ring-1 focus:ring-indigo-500">${content}</textarea>
            <div class="flex justify-between items-center text-[10px] text-slate-400 pt-1">
              <span>Tekst direct bewerken</span>
              <button onclick="const el=document.getElementById('notes-textarea-${node.id}'); if(el){ dispatchComponentAction('${node.id}', 'update_notes', { content: el.value }); }"
                      class="px-3 py-1 rounded-lg bg-indigo-600 text-white font-medium hover:bg-indigo-700 shadow-sm">Notities Opslaan</button>
            </div>
          </div>
        `;
      }
      else if (cid === 'project_milestone') {
        const delivs = p.deliverables || ['Schema Certified', 'DAG Verified', 'Test Suite Green'];
        container.innerHTML = `
          <div class="space-y-3 text-xs">
            <div class="flex justify-between items-center">
              <div>
                <span class="font-bold text-sm text-slate-900 dark:text-white">${p.milestone_name || 'Q3 Delivery'}</span>
                <div class="text-[11px] text-slate-400">Target: ${p.target_date || '2026-10-31'}</div>
              </div>
              <span class="text-base font-extrabold text-indigo-600 dark:text-indigo-400 font-mono">${p.progress_pct || 85}%</span>
            </div>
            <div class="w-full bg-slate-100 dark:bg-slate-800 h-2.5 rounded-full overflow-hidden">
              <div class="bg-indigo-600 h-full rounded-full" style="width: ${p.progress_pct || 85}%"></div>
            </div>
            <div class="space-y-1 pt-1">
              ${delivs.map(d => `
                <div class="flex items-center gap-2 text-[11px] text-slate-600 dark:text-slate-300">
                  <span class="text-emerald-500 font-bold">✓</span>
                  <span>${d}</span>
                </div>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'activity_feed') {
        const acts = p.activities || [
          { user: 'Bernd', action: 'deployed', target: 'Universal Grounder', timestamp: '10m ago' },
          { user: 'Antigravity', action: 'verified', target: '59 test suites', timestamp: '2m ago' }
        ];
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <div class="font-bold text-slate-800 dark:text-slate-200">${p.title || 'Recent Activity'}</div>
            <div class="space-y-2">
              ${acts.map(a => `
                <div class="flex items-center justify-between p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
                  <div class="flex items-center gap-2">
                    <span class="h-6 w-6 rounded-full bg-indigo-600 text-white font-bold flex items-center justify-center text-[10px]">${a.user ? a.user[0] : 'U'}</span>
                    <span><strong>${a.user}</strong> ${a.action} <span class="text-indigo-600 dark:text-indigo-400">${a.target}</span></span>
                  </div>
                  <span class="text-[10px] text-slate-400 font-mono">${a.timestamp}</span>
                </div>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'pricing_comparison' || cid === 'pricing_table') {
        const tiers = p.tiers || [
          { name: 'Starter', price: '€ 0', period: '/mo', features: ['Core Components', 'Local Execution'] },
          { name: 'Enterprise', price: '€ 49', period: '/mo', features: ['All 60 Components', 'ACRE v7.0-GA DAG', '24/7 SLA'], is_featured: true }
        ];
        container.innerHTML = `
          <div class="space-y-3 text-xs">
            ${p.billing_interval ? `<div class="text-right text-[11px] font-mono text-slate-400">Billing: ${p.billing_interval}</div>` : ''}
            <div class="grid grid-cols-1 md:grid-cols-3 gap-3">
              ${tiers.map(t => `
                <div class="p-3 rounded-xl border ${t.is_featured || t.is_popular ? 'border-indigo-500 bg-indigo-50/20 dark:bg-indigo-950/20 shadow-sm' : 'border-slate-200 dark:border-slate-800'} flex flex-col justify-between space-y-2">
                  <div>
                    <div class="flex justify-between items-center">
                      <span class="font-bold text-slate-900 dark:text-white">${t.name}</span>
                      ${t.is_featured || t.is_popular ? '<span class="px-1.5 py-0.5 rounded text-[9px] font-bold bg-indigo-600 text-white">POPULAR</span>' : ''}
                    </div>
                    <div class="text-xl font-black text-slate-900 dark:text-white mt-1">${t.price} <span class="text-[10px] font-normal text-slate-400">${t.period || ''}</span></div>
                    <div class="space-y-1 pt-2">
                      ${(t.features || []).map(f => `<div class="text-[11px] text-slate-500 flex items-center gap-1.5"><span class="text-emerald-500 font-bold">✓</span> ${f}</div>`).join('')}
                    </div>
                  </div>
                  <button class="w-full py-1.5 rounded-lg ${t.is_featured || t.is_popular ? 'bg-indigo-600 text-white' : 'bg-slate-100 dark:bg-slate-800 text-slate-800 dark:text-slate-200'} font-semibold text-xs mt-2">${t.cta_label || 'Select Tier'}</button>
                </div>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'invoice_preview' || cid === 'invoice_summary') {
        const items = p.items || [{ description: 'Enterprise License', amount: '€ 1,200.00' }];
        container.innerHTML = `
          <div class="space-y-3 text-xs">
            <div class="flex justify-between items-start pb-2 border-b border-slate-100 dark:border-slate-800">
              <div>
                <div class="font-bold text-sm text-slate-900 dark:text-white">Invoice #${p.invoice_number || 'INV-2026-089'}</div>
                <div class="text-[11px] text-slate-400">Client: ${p.client_name || 'Standard Client'} • Due: ${p.due_date || '2026-11-15'}</div>
              </div>
              <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300">ISSUED</span>
            </div>
            <div class="space-y-1.5">
              ${items.map(it => `
                <div class="flex justify-between text-slate-700 dark:text-slate-300 py-1 border-b border-slate-50 dark:border-slate-900">
                  <div>
                    <span class="font-medium">${it.description || it.name}</span>
                    ${it.hours ? `<span class="text-[10px] text-slate-400 ml-1.5 font-mono">(${it.hours} hrs @ ${it.rate})</span>` : ''}
                  </div>
                  <span class="font-mono font-bold">${it.amount || it.price}</span>
                </div>
              `).join('')}
            </div>
            <div class="pt-2 border-t border-slate-100 dark:border-slate-800 flex justify-between font-bold text-slate-900 dark:text-white">
              <span>Total Invoice Amount:</span>
              <span class="text-indigo-600 dark:text-indigo-400 font-mono text-sm">${p.total || '€ 1,452.00'}</span>
            </div>
            <button class="w-full py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs">Pay Invoice Now</button>
          </div>
        `;
      }
      else if (cid === 'transaction_list' || cid === 'transaction_ledger') {
        const txs = p.transactions || [];
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <div class="flex justify-between items-center pb-1 border-b border-slate-100 dark:border-slate-800">
              <span class="font-bold text-slate-800 dark:text-slate-200">${p.title || p.account_name || 'Recent Transactions'}</span>
              <span class="font-mono font-bold text-indigo-600 dark:text-indigo-400">${p.balance ? 'Bal: ' + p.balance : txs.length + ' entries'}</span>
            </div>
            <div class="space-y-1.5">
              ${txs.map(t => {
                const amt = String(t.amount || '');
                const isNeg = amt.startsWith('-');
                return `
                  <div class="flex items-center justify-between p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
                    <div>
                      <div class="font-semibold text-slate-900 dark:text-white">${t.merchant || t.description || 'Transaction'}</div>
                      <div class="text-[10px] text-slate-400 font-mono">${t.date || ''} • ${t.category || 'General'}</div>
                    </div>
                    <span class="font-mono font-bold ${isNeg ? 'text-slate-800 dark:text-slate-200' : 'text-emerald-600 dark:text-emerald-400'}">${amt}</span>
                  </div>
                `;
              }).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'budget_tracker') {
        const alloc = Number(p.allocated) || 10000;
        const spent = Number(p.spent) || 0;
        const remaining = Math.max(alloc - spent, 0);
        const pct = Math.min(Math.round((spent / alloc) * 100), 100);
        const curr = p.currency || 'EUR';
        const currSymbol = curr === 'EUR' ? '€' : curr === 'USD' ? '$' : curr;
        container.innerHTML = `
          <div class="space-y-3 text-xs">
            <div class="flex justify-between items-center">
              <span class="font-bold text-slate-900 dark:text-white">${p.budget_name || 'Budget Tracker'}</span>
              <span class="font-mono font-bold ${pct > 90 ? 'text-rose-600' : 'text-indigo-600 dark:text-indigo-400'}">${pct}% Verbruikt</span>
            </div>
            <div class="w-full bg-slate-100 dark:bg-slate-800 h-3 rounded-full overflow-hidden p-0.5">
              <div class="h-full rounded-full transition-all duration-300 ${pct > 90 ? 'bg-rose-500' : 'bg-indigo-600'}" style="width: ${pct}%"></div>
            </div>
            <div class="grid grid-cols-3 gap-2 pt-1 text-center font-mono">
              <div class="p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
                <div class="text-[10px] text-slate-400">Gealloceerd</div>
                <div class="font-bold text-slate-800 dark:text-slate-200 mt-0.5">${currSymbol} ${alloc.toLocaleString()}</div>
              </div>
              <div class="p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
                <div class="text-[10px] text-slate-400">Uitgegeven</div>
                <div class="font-bold text-indigo-600 dark:text-indigo-400 mt-0.5">${currSymbol} ${spent.toLocaleString()}</div>
              </div>
              <div class="p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
                <div class="text-[10px] text-slate-400">Resterend</div>
                <div class="font-bold text-emerald-600 dark:text-emerald-400 mt-0.5">${currSymbol} ${remaining.toLocaleString()}</div>
              </div>
            </div>
            <div class="flex items-center justify-between pt-1 text-[11px] border-t border-slate-100 dark:border-slate-800">
              <span class="text-slate-400">Uitgaven aanpassen:</span>
              <div class="flex items-center gap-1.5">
                <button onclick="dispatchComponentAction('${node.id}', 'update_budget', { delta_spent: -1000 })" class="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 text-slate-700 dark:text-slate-300 font-mono font-bold">- €1k</button>
                <button onclick="dispatchComponentAction('${node.id}', 'update_budget', { delta_spent: +1000 })" class="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 text-slate-700 dark:text-slate-300 font-mono font-bold">+ €1k</button>
              </div>
            </div>
          </div>
        `;
      }
      else if (cid === 'product_comparison') {
        const prods = p.products || [];
        const feats = p.features || [];
        container.innerHTML = `
          <div class="space-y-3 text-xs overflow-x-auto">
            <table class="w-full text-left border-collapse">
              <thead>
                <tr class="border-b border-slate-200 dark:border-slate-800">
                  <th class="py-2 px-2 text-slate-400 font-mono text-[11px]">Feature</th>
                  ${prods.map(pr => `
                    <th class="py-2 px-2 font-bold text-slate-900 dark:text-white">
                      <div>${pr.name}</div>
                      <div class="text-[10px] text-indigo-600 font-mono font-normal">${pr.price || ''}</div>
                    </th>
                  `).join('')}
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100 dark:divide-slate-800/60">
                ${feats.map(f => `
                  <tr>
                    <td class="py-2 px-2 text-slate-500 font-medium">${f.name}</td>
                    ${prods.map(pr => `<td class="py-2 px-2 font-mono text-slate-800 dark:text-slate-200">${f[pr.id] || '—'}</td>`).join('')}
                  </tr>
                `).join('')}
              </tbody>
            </table>
          </div>
        `;
      }
      else if (cid === 'coupon_code_input') {
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <label class="font-semibold text-slate-700 dark:text-slate-300">${p.title || 'Promotional Coupon'}</label>
            <div class="flex gap-2">
              <input type="text" placeholder="${p.placeholder || 'e.g. DISCOUNT20'}" value="${p.applied_code || ''}"
                     class="flex-1 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg px-3 py-2 text-xs font-mono uppercase focus:outline-none">
              <button class="px-4 py-2 rounded-lg bg-indigo-600 text-white font-semibold">Apply</button>
            </div>
            ${p.discount_rate ? `<span class="inline-block px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">Active Discount: ${p.discount_rate}</span>` : ''}
          </div>
        `;
      }
      else if (cid === 'order_status_tracker') {
        const steps = p.steps || ['Confirmed', 'Processing', 'Shipped', 'Delivered'];
        const currentIdx = steps.indexOf(p.current_status || 'Shipped');
        const activeIdx = currentIdx >= 0 ? currentIdx : 2;
        container.innerHTML = `
          <div class="space-y-3 text-xs">
            <div class="flex justify-between items-center">
              <div>
                <span class="font-bold text-slate-900 dark:text-white">Order #${p.order_id || 'ORD-9821'}</span>
                <div class="text-[10px] text-slate-400 font-mono">${p.carrier || 'PostNL'}: ${p.tracking_number || '3S12345678'}</div>
              </div>
              <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-indigo-100 text-indigo-800 dark:bg-indigo-950 dark:text-indigo-300 uppercase">${p.current_status || 'In Transit'}</span>
            </div>
            <div class="grid grid-cols-4 gap-1 text-center pt-2">
              ${steps.map((st, i) => `
                <div class="space-y-1">
                  <div class="h-2 rounded-full ${i <= activeIdx ? 'bg-indigo-600' : 'bg-slate-200 dark:bg-slate-800'}"></div>
                  <div class="text-[10px] ${i <= activeIdx ? 'font-bold text-slate-800 dark:text-slate-200' : 'text-slate-400'}">${st}</div>
                </div>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'confirmation_dialog') {
        container.innerHTML = `
          <div class="p-4 rounded-xl bg-amber-50/80 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-xs space-y-3">
            <div class="flex items-center gap-2 text-amber-800 dark:text-amber-300 font-bold">
              <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"/></svg>
              <span>${p.title || 'Confirmation Required'}</span>
            </div>
            <p class="text-slate-700 dark:text-slate-300 leading-relaxed">${p.message || 'Are you sure you want to proceed with this operation?'}</p>
            <div class="flex justify-end gap-2 pt-1">
              <button class="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 text-slate-600 dark:text-slate-300 font-medium">${p.cancel_label || 'Cancel'}</button>
              <button class="px-4 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold">${p.confirm_label || 'Confirm & Proceed'}</button>
            </div>
          </div>
        `;
      }
      else if (cid === 'stepper_card' || cid === 'stepper_wizard') {
        const rawSteps = p.steps || [
          { number: 1, title: 'Profile' },
          { number: 2, title: 'Settings' },
          { number: 3, title: 'Review' }
        ];
        const stepNum = p.current_step || 1;
        const total = rawSteps.length || p.total_steps || 3;
        container.innerHTML = `
          <div class="space-y-3 text-xs">
            <div class="flex items-center justify-between pb-2 border-b border-slate-100 dark:border-slate-800">
              <span class="font-bold text-slate-900 dark:text-white">${p.step_title || (rawSteps[stepNum-1] ? rawSteps[stepNum-1].title : 'Process Step')}</span>
              <span class="font-mono text-indigo-600 dark:text-indigo-400 font-semibold">Step ${stepNum} of ${total}</span>
            </div>
            <div class="space-y-2">
              ${rawSteps.map((s, idx) => {
                const sNum = s.step || s.number || (idx + 1);
                const isPassed = sNum < stepNum;
                const isCurrent = sNum === stepNum;
                return `
                  <div class="flex items-start gap-2.5 p-2 rounded-lg ${isCurrent ? 'bg-indigo-50/60 dark:bg-indigo-950/40 border border-indigo-200 dark:border-indigo-800' : 'bg-slate-50 dark:bg-slate-900/40'}">
                    <div class="h-5 w-5 rounded-full flex items-center justify-center font-bold text-[10px] mt-0.5 ${isPassed ? 'bg-emerald-600 text-white' : isCurrent ? 'bg-indigo-600 text-white' : 'bg-slate-200 dark:bg-slate-800 text-slate-400'}">
                      ${isPassed ? '✓' : sNum}
                    </div>
                    <div class="flex-1">
                      <div class="font-semibold text-slate-900 dark:text-white">${s.title || s.label}</div>
                      ${s.description ? `<p class="text-[11px] text-slate-500 mt-0.5">${s.description}</p>` : ''}
                    </div>
                  </div>
                `;
              }).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'breadcrumbs') {
        const items = p.items || [{ label: 'Home' }, { label: 'Analytics' }, { label: 'Reports', is_active: true }];
        container.innerHTML = `
          <nav class="flex items-center gap-2 text-xs font-medium text-slate-500">
            ${items.map((it, idx) => `
              <span class="flex items-center gap-2 ${it.is_active ? 'font-bold text-indigo-600 dark:text-indigo-400' : 'hover:text-slate-700 dark:hover:text-slate-300 cursor-pointer'}">
                <span>${it.label}</span>
                ${idx < items.length - 1 ? '<span class="text-slate-300 dark:text-slate-700">/</span>' : ''}
              </span>
            `).join('')}
          </nav>
        `;
      }
      else if (cid === 'pagination_bar') {
        const cur = p.current_page || 1;
        container.innerHTML = `
          <div class="flex items-center justify-between text-xs text-slate-500">
            <span>Showing <strong>1-10</strong> of <strong>${p.total_items || 50}</strong> items</span>
            <div class="flex items-center gap-1 font-mono">
              <button class="px-2 py-1 rounded border border-slate-200 dark:border-slate-800 disabled:opacity-40">‹</button>
              ${[1, 2, 3, 4, 5].map(page => `
                <button class="px-2.5 py-1 rounded ${page === cur ? 'bg-indigo-600 text-white font-bold' : 'border border-slate-200 dark:border-slate-800 hover:bg-slate-100 dark:hover:bg-slate-800'}">
                  ${page}
                </button>
              `).join('')}
              <button class="px-2 py-1 rounded border border-slate-200 dark:border-slate-800">›</button>
            </div>
          </div>
        `;
      }
      else if (cid === 'search_results' || cid === 'search_toolbar') {
        const results = p.results || [];
        container.innerHTML = `
          <div class="space-y-2.5 text-xs">
            <div class="flex items-center justify-between pb-1 border-b border-slate-100 dark:border-slate-800">
              <span class="font-bold text-slate-900 dark:text-white">Results for "${p.query || 'Search'}"</span>
              <span class="px-2 py-0.5 rounded text-[10px] font-mono bg-indigo-50 dark:bg-indigo-950 text-indigo-600 dark:text-indigo-400 font-bold">${p.total_results || results.length} items</span>
            </div>
            <div class="space-y-2">
              ${results.map(r => `
                <div class="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 space-y-1 hover:border-indigo-500 cursor-pointer">
                  <div class="font-semibold text-indigo-600 dark:text-indigo-400 hover:underline">${r.title}</div>
                  <p class="text-[11px] text-slate-600 dark:text-slate-300 leading-relaxed">${r.snippet || ''}</p>
                </div>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'filter_bar') {
        const filters = p.filters || [
          { label: 'All', active: true, count: 24 },
          { label: 'Pending', active: false, count: 8 },
          { label: 'Completed', active: false, count: 16 }
        ];
        container.innerHTML = `
          <div class="flex flex-wrap items-center gap-2 text-xs">
            ${filters.map(f => `
              <button class="px-3 py-1 rounded-full font-semibold transition flex items-center gap-1.5 ${f.active ? 'bg-indigo-600 text-white' : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-200'}">
                <span>${f.label}</span>
                ${f.count !== undefined ? `<span class="px-1.5 py-0.2 rounded-full text-[10px] ${f.active ? 'bg-indigo-700' : 'bg-slate-200 dark:bg-slate-700'}">${f.count}</span>` : ''}
              </button>
            `).join('')}
          </div>
        `;
      }
      else if (cid === 'file_list') {
        const files = p.files || [];
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <div class="flex justify-between items-center pb-1 border-b border-slate-100 dark:border-slate-800">
              <span class="font-bold text-slate-800 dark:text-slate-200">${p.title || 'Files & Documents'}</span>
              <span class="text-[11px] text-slate-400">${files.length} items</span>
            </div>
            <div class="space-y-1.5">
              ${files.map(f => `
                <div class="flex items-center justify-between p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
                  <div class="flex items-center gap-2">
                    <span class="text-base">📄</span>
                    <div>
                      <div class="font-semibold text-slate-900 dark:text-white">${f.name}</div>
                      <div class="text-[10px] text-slate-400 font-mono">${f.size || ''} • ${f.modified || 'Recent'}</div>
                    </div>
                  </div>
                  <div class="flex items-center gap-1.5">
                    <button class="px-2 py-1 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:text-indigo-600 font-medium text-[11px]">Download</button>
                    <button onclick="dispatchComponentAction('${node.id}', 'remove_file', { name: '${(f.name || '').replace(/'/g, "\\'")}' })" class="px-2 py-1 rounded bg-rose-50 dark:bg-rose-950 text-rose-600 hover:bg-rose-100 dark:hover:bg-rose-900 font-bold text-[11px]" title="Verwijder bestand">✕</button>
                  </div>
                </div>
              `).join('')}
            </div>
            <div class="flex items-center gap-2 pt-2 border-t border-slate-100 dark:border-slate-800">
              <input id="add-file-input-${node.id}" type="text" placeholder="Nieuw bestand (bv. analyse.pdf)..." class="flex-1 px-2.5 py-1 text-xs rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-200" onkeydown="if(event.key==='Enter'){ const v=this.value.trim(); if(v){ dispatchComponentAction('${node.id}', 'add_file', { name: v }); this.value=''; } }">
              <button onclick="const el=document.getElementById('add-file-input-${node.id}'); const v=el?el.value.trim():''; if(v){ dispatchComponentAction('${node.id}', 'add_file', { name: v }); el.value=''; }" class="px-3 py-1 bg-indigo-600 hover:bg-indigo-700 text-white rounded font-semibold text-xs">+ Bestand</button>
            </div>
          </div>
        `;
      }
      else if (cid === 'file_upload' || cid === 'file_dropzone') {
        const fmts = (p.allowed_types || p.supported_formats || ['PDF', 'PNG', 'CSV']).join(', ');
        container.innerHTML = `
          <div class="border-2 border-dashed border-indigo-200 dark:border-indigo-900/60 rounded-xl p-6 text-center space-y-2 bg-indigo-50/20 dark:bg-indigo-950/10">
            <div class="h-10 w-10 mx-auto rounded-full bg-indigo-100 dark:bg-indigo-950 text-indigo-600 flex items-center justify-center font-bold text-lg">☁</div>
            <div class="font-bold text-xs text-slate-800 dark:text-slate-200">${p.title || p.label || 'Drag & Drop files here'}</div>
            <div class="text-[10px] text-slate-400 font-mono">Supported: ${fmts} (Max ${p.max_size_mb || 25} MB)</div>
            <button class="px-3 py-1.5 rounded-lg bg-indigo-600 text-white font-semibold text-xs mt-1">Browse Files</button>
          </div>
        `;
      }
      else if (cid === 'action_menu') {
        const acts = p.actions || [];
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <div class="font-bold text-slate-800 dark:text-slate-200 pb-1 border-b border-slate-100 dark:border-slate-800">${p.title || 'Actions'}</div>
            <div class="grid grid-cols-2 gap-2">
              ${acts.map(a => `
                <button class="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 hover:border-indigo-500 flex items-center justify-between font-medium text-slate-800 dark:text-slate-200 transition">
                  <span class="flex items-center gap-1.5">
                    ${a.icon ? `<span>${a.icon}</span>` : ''}
                    <span>${a.label || a.title || 'Action'}</span>
                  </span>
                  ${a.shortcut ? `<span class="text-[10px] font-mono text-slate-400">${a.shortcut}</span>` : ''}
                </button>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'notification_center') {
        const notifs = p.notifications || [];
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <div class="flex items-center justify-between pb-1 border-b border-slate-100 dark:border-slate-800">
              <span class="font-bold text-slate-800 dark:text-slate-200">${p.title || 'Notifications'}</span>
              <span class="px-2 py-0.5 rounded text-[10px] font-mono bg-indigo-50 dark:bg-indigo-950 text-indigo-600 dark:text-indigo-400 font-bold">${notifs.length} new</span>
            </div>
            <div class="space-y-1.5">
              ${notifs.map(n => `
                <div class="p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 flex items-start gap-2.5">
                  <span class="h-2 w-2 rounded-full mt-1.5 ${n.unread ? 'bg-indigo-600' : 'bg-slate-300 dark:bg-slate-700'}"></span>
                  <div class="flex-1">
                    <div class="font-semibold text-slate-900 dark:text-white">${n.title || n.message}</div>
                    ${n.body ? `<p class="text-[11px] text-slate-500 mt-0.5">${n.body}</p>` : ''}
                    <div class="text-[10px] text-slate-400 font-mono mt-1">${n.time || n.timestamp || 'Just now'}</div>
                  </div>
                </div>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'status_monitor') {
        const isUp = (p.status || 'operational').toLowerCase() === 'operational';
        container.innerHTML = `
          <div class="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 space-y-2 text-xs">
            <div class="flex items-center justify-between">
              <div class="flex items-center gap-2">
                <span class="h-3 w-3 rounded-full ${isUp ? 'bg-emerald-500 animate-pulse' : 'bg-rose-500'}"></span>
                <span class="font-bold text-slate-900 dark:text-white">${p.service_name || 'System Service'}</span>
              </div>
              <span class="px-2 py-0.5 rounded text-[10px] font-bold font-mono ${isUp ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300' : 'bg-rose-100 text-rose-800'} uppercase">
                ${p.status || 'ONLINE'}
              </span>
            </div>
            <div class="grid grid-cols-3 gap-2 pt-1 font-mono text-[11px]">
              <div class="p-2 rounded bg-white dark:bg-slate-800 border border-slate-100 dark:border-slate-700/60">
                <div class="text-[10px] text-slate-400">Uptime</div>
                <div class="font-bold text-slate-800 dark:text-slate-200 mt-0.5">${p.uptime || '99.99%'}</div>
              </div>
              <div class="p-2 rounded bg-white dark:bg-slate-800 border border-slate-100 dark:border-slate-700/60">
                <div class="text-[10px] text-slate-400">Latency</div>
                <div class="font-bold text-indigo-600 dark:text-indigo-400 mt-0.5">${p.latency_ms || 1.2} ms</div>
              </div>
              <div class="p-2 rounded bg-white dark:bg-slate-800 border border-slate-100 dark:border-slate-700/60">
                <div class="text-[10px] text-slate-400">Checked</div>
                <div class="font-bold text-slate-600 dark:text-slate-400 mt-0.5">${p.last_checked || 'Just now'}</div>
              </div>
            </div>
          </div>
        `;
      }
      else if (cid === 'document_preview') {
        container.innerHTML = `
          <div class="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 space-y-2 text-xs">
            <div class="flex items-center justify-between pb-2 border-b border-slate-200 dark:border-slate-800">
              <div class="flex items-center gap-2">
                <span class="text-base">📑</span>
                <span class="font-bold text-slate-900 dark:text-white">${p.title || 'Document Preview'}</span>
              </div>
              <span class="px-2 py-0.5 rounded text-[10px] font-mono bg-slate-200 dark:bg-slate-800">${p.document_type || 'PDF'} • ${p.pages_count || 1} pages</span>
            </div>
            <div class="p-3 bg-white dark:bg-slate-950 rounded-lg border border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-300 font-serif leading-relaxed text-xs">
              ${p.snippet || 'Document text content preview...'}
            </div>
          </div>
        `;
      }
      else if (cid === 'contact_list') {
        const contacts = p.contacts || [];
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <div class="flex justify-between items-center pb-1 border-b border-slate-100 dark:border-slate-800">
              <span class="font-bold text-slate-800 dark:text-slate-200">${p.title || 'Contact Directory'}</span>
              <span class="text-[11px] text-slate-400">${contacts.length} contacts</span>
            </div>
            <div class="space-y-2">
              ${contacts.map(c => `
                <div class="flex items-center justify-between p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
                  <div class="flex items-center gap-2.5">
                    <div class="h-7 w-7 rounded-full bg-indigo-600 text-white font-bold flex items-center justify-center text-[10px]">
                      ${(c.name || 'U').split(' ').map(w => w[0]).join('').slice(0, 2).toUpperCase()}
                    </div>
                    <div>
                      <div class="font-semibold text-slate-900 dark:text-white">${c.name}</div>
                      <div class="text-[10px] text-slate-400">${c.role || ''} • <span class="text-indigo-600 dark:text-indigo-400">${c.dept || ''}</span></div>
                    </div>
                  </div>
                  <div class="flex items-center gap-1.5">
                    <a href="mailto:${c.email || '#'}" class="px-2.5 py-1 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:text-indigo-600 font-mono text-[10px]">Email</a>
                    <button onclick="dispatchComponentAction('${node.id}', 'remove_contact', { name: '${(c.name || '').replace(/'/g, "\\'")}' })" class="px-2 py-1 rounded bg-rose-50 dark:bg-rose-950 text-rose-600 hover:bg-rose-100 dark:hover:bg-rose-900 font-bold text-[11px]" title="Verwijder contact">✕</button>
                  </div>
                </div>
              `).join('')}
            </div>
            <div class="flex items-center gap-2 pt-2 border-t border-slate-100 dark:border-slate-800">
              <input id="add-contact-name-${node.id}" type="text" placeholder="Naam (bv. Jan Jansen)..." class="flex-1 px-2.5 py-1 text-xs rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-200" onkeydown="if(event.key==='Enter'){ const n=document.getElementById('add-contact-name-${node.id}'); const r=document.getElementById('add-contact-role-${node.id}'); if(n&&n.value.trim()){ dispatchComponentAction('${node.id}', 'add_contact', { name: n.value.trim(), role: r?r.value.trim():'' }); n.value=''; if(r)r.value=''; } }">
              <input id="add-contact-role-${node.id}" type="text" placeholder="Rol..." class="w-24 px-2 py-1 text-xs rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-200" onkeydown="if(event.key==='Enter'){ const n=document.getElementById('add-contact-name-${node.id}'); const r=document.getElementById('add-contact-role-${node.id}'); if(n&&n.value.trim()){ dispatchComponentAction('${node.id}', 'add_contact', { name: n.value.trim(), role: r?r.value.trim():'' }); n.value=''; if(r)r.value=''; } }">
              <button onclick="const n=document.getElementById('add-contact-name-${node.id}'); const r=document.getElementById('add-contact-role-${node.id}'); if(n&&n.value.trim()){ dispatchComponentAction('${node.id}', 'add_contact', { name: n.value.trim(), role: r?r.value.trim():'' }); n.value=''; if(r)r.value=''; }" class="px-3 py-1 bg-indigo-600 hover:bg-indigo-700 text-white rounded font-semibold text-xs">+ Contact</button>
            </div>
          </div>
        `;
      }
      else if (cid === 'schedule_agenda_overview') {
        container.innerHTML = `
          <div class="space-y-3 text-xs">
            <div class="flex justify-between items-center pb-1 border-b border-slate-100 dark:border-slate-800">
              <span class="font-bold text-slate-900 dark:text-white">Daily Agenda Overview</span>
              <span class="font-mono text-indigo-600 dark:text-indigo-400 font-bold">${p.date || 'Today'}</span>
            </div>
            <div class="grid grid-cols-3 gap-2 text-center font-mono">
              <div class="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
                <div class="text-2xl font-black text-slate-900 dark:text-white">${p.meetings_count !== undefined ? p.meetings_count : 3}</div>
                <div class="text-[10px] text-slate-400 mt-0.5">Meetings</div>
              </div>
              <div class="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
                <div class="text-2xl font-black text-indigo-600 dark:text-indigo-400">${p.tasks_count !== undefined ? p.tasks_count : 5}</div>
                <div class="text-[10px] text-slate-400 mt-0.5">Pending Tasks</div>
              </div>
              <div class="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
                <div class="text-2xl font-black text-emerald-600 dark:text-emerald-400">${p.focus_hours !== undefined ? p.focus_hours : 4.0}h</div>
                <div class="text-[10px] text-slate-400 mt-0.5">Focus Time</div>
              </div>
            </div>
            <div class="p-2.5 rounded-lg bg-indigo-50/50 dark:bg-indigo-950/30 text-indigo-900 dark:text-indigo-200 text-[11px] flex items-center justify-between">
              <span>Next meeting in 45 minutes</span>
              <button class="font-semibold underline">Open Agenda →</button>
            </div>
          </div>
        `;
      }
      else if (cid === 'progress_indicator' || cid === 'metric_counter') {
        const pct = p.percent !== undefined ? p.percent : (p.current && p.total ? Math.round((p.current / p.total) * 100) : 50);
        container.innerHTML = `
          <div class="space-y-2 text-xs">
            <div class="flex justify-between items-center">
              <span class="font-bold text-slate-800 dark:text-slate-200">${p.label || 'Progress Indicator'}</span>
              <span class="font-mono font-extrabold text-indigo-600 dark:text-indigo-400">${pct}%</span>
            </div>
            <div class="w-full bg-slate-100 dark:bg-slate-800 h-3 rounded-full overflow-hidden p-0.5">
              <div class="bg-indigo-600 h-full rounded-full transition-all duration-300" style="width: ${pct}%"></div>
            </div>
            <div class="flex justify-between text-[11px] text-slate-500 font-mono">
              <span>${p.status_text || `${p.current || 0} / ${p.total || 100}`}</span>
              <span>${pct >= 100 ? 'Complete' : 'In Progress'}</span>
            </div>
          </div>
        `;
      }
      else if (cid === 'empty_state') {
        container.innerHTML = `
          <div class="py-8 px-4 text-center space-y-2">
            <div class="text-3xl text-slate-300 dark:text-slate-700">📭</div>
            <h4 class="font-bold text-sm text-slate-800 dark:text-slate-200">${p.title || 'No Records Found'}</h4>
            <p class="text-xs text-slate-400 max-w-sm mx-auto">${p.description || 'There are currently no items matching this criteria.'}</p>
            ${p.cta_label ? `<button class="px-4 py-1.5 rounded-lg bg-indigo-600 text-white font-semibold text-xs mt-2">${p.cta_label}</button>` : ''}
          </div>
        `;
      }

      else if (cid === 'smart_thermostat_card') {
        const temp = p.target_temperature !== undefined ? p.target_temperature : 21.0;
        const mode = (p.mode || 'eco').toLowerCase();
        const room = p.room || 'Living Room';
        container.innerHTML = `
          <div class="space-y-4 text-xs">
            <div class="flex items-center justify-between pb-1 border-b border-slate-100 dark:border-slate-800">
              <div class="flex items-center gap-2">
                <span class="p-1.5 rounded-lg bg-amber-50 dark:bg-amber-950 text-amber-600 font-bold">🌡️</span>
                <div>
                  <div class="font-bold text-slate-900 dark:text-white capitalize">${room}</div>
                  <div class="text-[10px] text-slate-400 font-mono">IoT Smart Thermostat</div>
                </div>
              </div>
              <span class="px-2 py-0.5 rounded text-[10px] font-bold font-mono uppercase ${mode === 'heat' ? 'bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300' : mode === 'cool' ? 'bg-sky-100 text-sky-800 dark:bg-sky-950 dark:text-sky-300' : 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'}">
                ${mode}
              </span>
            </div>

            <!-- Temperature Dial / Value -->
            <div class="flex flex-col items-center justify-center py-4 bg-slate-50 dark:bg-slate-900/60 rounded-2xl border border-slate-200 dark:border-slate-800">
              <div class="text-4xl font-black text-slate-900 dark:text-white font-mono tracking-tight flex items-baseline">
                <span>${temp}</span>
                <span class="text-xl text-slate-400 ml-1">°C</span>
              </div>
              <span class="text-[11px] text-slate-400 mt-1 font-medium">Target Ambient Temperature</span>

              <div class="flex items-center gap-4 mt-3">
                <button onclick="dispatchComponentAction('${node.id}', 'update_all_props', { properties: Object.assign({}, (currentScene.nodes['${node.id}']||{}).properties, { target_temperature: Math.round((${temp} - 0.5) * 10) / 10 }) })"
                        class="h-9 w-9 rounded-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 shadow-sm flex items-center justify-center font-bold text-slate-700 dark:text-slate-200 hover:bg-slate-100 text-base">
                  –
                </button>
                <div class="h-2 w-24 bg-slate-200 dark:bg-slate-700 rounded-full overflow-hidden">
                  <div class="h-full bg-gradient-to-r from-sky-500 via-emerald-500 to-rose-500 rounded-full" style="width: ${Math.min(Math.max((temp - 15) / 15 * 100, 10), 100)}%"></div>
                </div>
                <button onclick="dispatchComponentAction('${node.id}', 'update_all_props', { properties: Object.assign({}, (currentScene.nodes['${node.id}']||{}).properties, { target_temperature: Math.round((${temp} + 0.5) * 10) / 10 }) })"
                        class="h-9 w-9 rounded-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 shadow-sm flex items-center justify-center font-bold text-slate-700 dark:text-slate-200 hover:bg-slate-100 text-base">
                  +
                </button>
              </div>
            </div>

            <!-- Mode Selector -->
            <div class="grid grid-cols-3 gap-2">
              ${['heat', 'cool', 'eco'].map(m => `
                <button onclick="dispatchComponentAction('${node.id}', 'update_all_props', { properties: Object.assign({}, (currentScene.nodes['${node.id}']||{}).properties, { mode: '${m}' }) })"
                        class="py-1.5 rounded-lg border text-center font-semibold capitalize transition ${mode === m ? 'bg-indigo-600 border-indigo-600 text-white shadow-sm' : 'bg-slate-50 dark:bg-slate-900 border-slate-200 dark:border-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-100'}">
                  ${m === 'heat' ? '🔥 Heat' : m === 'cool' ? '❄️ Cool' : '🌿 Eco'}
                </button>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'car_rental_card') {
        const vClass = (p.vehicle_class || 'SUV').toUpperCase();
        const pLoc = p.pickup_location || 'Amsterdam';
        const rLoc = p.return_location || pLoc;
        const days = p.rental_days || 3;
        const hasInsurance = !!p.insurance_included;
        container.innerHTML = `
          <div class="space-y-3.5 text-xs">
            <div class="flex items-center justify-between pb-1 border-b border-slate-100 dark:border-slate-800">
              <div class="flex items-center gap-2">
                <span class="p-1.5 rounded-lg bg-indigo-50 dark:bg-indigo-950 text-indigo-600 font-bold">🚗</span>
                <div>
                  <div class="font-bold text-slate-900 dark:text-white">${vClass} Vehicle Rental</div>
                  <div class="text-[10px] text-slate-400 font-mono">Mobility Service Provider</div>
                </div>
              </div>
              <span class="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-indigo-100 text-indigo-800 dark:bg-indigo-950 dark:text-indigo-300 uppercase">
                ${days} ${days === 1 ? 'Day' : 'Days'}
              </span>
            </div>

            <div class="p-3 bg-slate-50 dark:bg-slate-900/60 rounded-xl border border-slate-200 dark:border-slate-800 space-y-2">
              <div class="flex items-center gap-3">
                <span class="h-2 w-2 rounded-full bg-emerald-500"></span>
                <div class="flex-1">
                  <div class="text-[10px] text-slate-400 uppercase font-mono">Pickup Location</div>
                  <div class="font-semibold text-slate-900 dark:text-white">${pLoc}</div>
                </div>
              </div>
              <div class="border-l-2 border-dashed border-slate-200 dark:border-slate-700 ml-1 h-3"></div>
              <div class="flex items-center gap-3">
                <span class="h-2 w-2 rounded-full bg-rose-500"></span>
                <div class="flex-1">
                  <div class="text-[10px] text-slate-400 uppercase font-mono">Return Location</div>
                  <div class="font-semibold text-slate-900 dark:text-white">${rLoc}</div>
                </div>
              </div>
            </div>

            <div class="flex items-center justify-between p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 text-[11px]">
              <span class="text-slate-600 dark:text-slate-300">Insurance & Protection:</span>
              <span class="font-bold ${hasInsurance ? 'text-emerald-600 dark:text-emerald-400' : 'text-slate-500'}">
                ${hasInsurance ? '🛡️ Full Coverage Included' : 'Standard Liability'}
              </span>
            </div>

            <button class="w-full py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs shadow-sm transition">
              Confirm Rental Reservation
            </button>
          </div>
        `;
      }
      else if (cid === 'restaurant_reservation_card') {
        const rest = p.restaurant_name || 'Restaurant';
        const party = p.party_size || 2;
        const rDate = p.reservation_date || 'Today';
        const rTime = p.reservation_time || '19:30';
        const area = p.seating_area || 'Indoor';
        container.innerHTML = `
          <div class="space-y-3.5 text-xs">
            <div class="flex items-center justify-between pb-1 border-b border-slate-100 dark:border-slate-800">
              <div class="flex items-center gap-2">
                <span class="p-1.5 rounded-lg bg-rose-50 dark:bg-rose-950 text-rose-600 font-bold">🍽️</span>
                <div>
                  <div class="font-bold text-slate-900 dark:text-white">${rest}</div>
                  <div class="text-[10px] text-slate-400">Hospitality Booking</div>
                </div>
              </div>
              <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300">
                ${party} Guests
              </span>
            </div>

            <div class="grid grid-cols-3 gap-2 font-mono text-center">
              <div class="p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
                <div class="text-[10px] text-slate-400">Date</div>
                <div class="font-bold text-slate-800 dark:text-slate-200 mt-0.5 truncate">${rDate}</div>
              </div>
              <div class="p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
                <div class="text-[10px] text-slate-400">Time</div>
                <div class="font-bold text-indigo-600 dark:text-indigo-400 mt-0.5">${rTime}</div>
              </div>
              <div class="p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
                <div class="text-[10px] text-slate-400">Area</div>
                <div class="font-bold text-slate-800 dark:text-slate-200 mt-0.5 capitalize truncate">${area}</div>
              </div>
            </div>

            <button class="w-full py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs shadow-sm">
              Confirm Table Reservation
            </button>
          </div>
        `;
      }
      else if (cid === 'job_applicant_card') {
        const candidate = p.candidate_name || 'Candidate';
        const role = p.role_applied || 'Software Engineer';
        const round = p.interview_round || 'Technical';
        const interviewer = p.interviewer_name || 'Hiring Lead';
        const initials = candidate.split(' ').map(w => w[0]).join('').slice(0, 2).toUpperCase();
        container.innerHTML = `
          <div class="space-y-3 text-xs">
            <div class="flex items-center gap-3">
              <div class="h-10 w-10 rounded-full bg-gradient-to-tr from-indigo-600 to-purple-600 text-white font-bold flex items-center justify-center text-sm shadow-sm">
                ${initials}
              </div>
              <div class="flex-1">
                <div class="font-bold text-slate-900 dark:text-white">${candidate}</div>
                <div class="text-[11px] text-slate-500 font-medium">${role}</div>
              </div>
              <span class="px-2 py-0.5 rounded text-[10px] font-bold uppercase bg-indigo-100 text-indigo-800 dark:bg-indigo-950 dark:text-indigo-300">
                ${round}
              </span>
            </div>

            <div class="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 flex items-center justify-between text-[11px]">
              <span class="text-slate-500">Interviewer:</span>
              <span class="font-semibold text-slate-800 dark:text-slate-200">${interviewer}</span>
            </div>

            <div class="flex gap-2 pt-1">
              <button class="flex-1 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs shadow-sm">Schedule Session</button>
              <button class="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-100 text-xs font-medium">Profile</button>
            </div>
          </div>
        `;
      }
      else if (cid === 'inventory_reorder_card') {
        const sku = p.product_sku || 'SKU-001';
        const curr = p.current_stock !== undefined ? p.current_stock : 12;
        const thresh = p.reorder_threshold !== undefined ? p.reorder_threshold : 20;
        const supp = p.supplier || 'Primary Supplier';
        const isLow = curr <= thresh;
        container.innerHTML = `
          <div class="space-y-3 text-xs">
            <div class="flex items-center justify-between pb-1 border-b border-slate-100 dark:border-slate-800">
              <div class="flex items-center gap-2">
                <span class="p-1.5 rounded-lg bg-indigo-50 dark:bg-indigo-950 text-indigo-600 font-bold">📦</span>
                <div>
                  <div class="font-bold text-slate-900 dark:text-white font-mono">${sku}</div>
                  <div class="text-[10px] text-slate-400">Supplier: ${supp}</div>
                </div>
              </div>
              <span class="px-2 py-0.5 rounded text-[10px] font-bold uppercase ${isLow ? 'bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300 animate-pulse' : 'bg-emerald-100 text-emerald-800'}">
                ${isLow ? 'Low Stock' : 'In Stock'}
              </span>
            </div>

            <div class="grid grid-cols-2 gap-2 font-mono text-center">
              <div class="p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
                <div class="text-[10px] text-slate-400">Current Stock</div>
                <div class="text-lg font-black ${isLow ? 'text-rose-600 dark:text-rose-400' : 'text-slate-900 dark:text-white'}">${curr}</div>
              </div>
              <div class="p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
                <div class="text-[10px] text-slate-400">Reorder Threshold</div>
                <div class="text-lg font-black text-slate-700 dark:text-slate-300">${thresh}</div>
              </div>
            </div>

            <button class="w-full py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs shadow-sm">
              Place Reorder PO
            </button>
          </div>
        `;
      }

      // ── New Productivity & Workflow Renderers ──────────────────────────
      else if (cid === 'countdown_timer') {
        const dur = p.duration_seconds || 1500;
        let rem = p.remaining_seconds !== undefined ? p.remaining_seconds : dur;
        const isRunning = !!p.is_running;
        const mins = Math.floor(rem / 60);
        const secs = rem % 60;
        const timeStr = `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
        const pct = Math.max(0, Math.min(100, Math.round(((dur - rem) / (dur || 1)) * 100)));

        container.innerHTML = `
          <div class="space-y-4">
            <div class="flex items-center justify-between text-xs">
              <span class="font-bold text-slate-700 dark:text-slate-300">${p.title || 'Timer'}</span>
              <span class="px-2 py-0.5 rounded-full text-[10px] font-mono font-bold uppercase ${isRunning ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-400 animate-pulse' : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400'}">
                ${isRunning ? 'Running' : 'Paused'}
              </span>
            </div>

            <div class="flex flex-col items-center justify-center py-4 bg-slate-50 dark:bg-slate-900/60 rounded-xl border border-slate-200 dark:border-slate-800">
              <div id="timer-display-${node.id}" class="text-4xl font-black font-mono tracking-wider ${isRunning ? 'text-indigo-600 dark:text-indigo-400' : 'text-slate-800 dark:text-slate-200'}">
                ${timeStr}
              </div>
              <div class="w-48 bg-slate-200 dark:bg-slate-800 h-1.5 rounded-full overflow-hidden mt-3">
                <div id="timer-bar-${node.id}" class="bg-indigo-600 h-full transition-all duration-300" style="width: ${pct}%"></div>
              </div>
            </div>

            <div class="flex items-center justify-center gap-2">
              <button onclick="dispatchComponentAction('${node.id}', '${isRunning ? 'pause_timer' : 'start_timer'}', {})"
                      class="px-4 py-2 rounded-lg ${isRunning ? 'bg-amber-600 hover:bg-amber-700 text-white' : 'bg-indigo-600 hover:bg-indigo-700 text-white'} font-semibold text-xs transition shadow-sm flex items-center gap-1.5">
                <span>${isRunning ? '⏸ Pause' : '▶ Start'}</span>
              </button>
              <button onclick="dispatchComponentAction('${node.id}', 'reset_timer', {})"
                      class="px-3 py-2 rounded-lg bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-300 dark:hover:bg-slate-700 font-semibold text-xs transition">
                ↺ Reset
              </button>
              <button onclick="dispatchComponentAction('${node.id}', 'adjust_duration', { delta_seconds: 60 })"
                      class="px-2.5 py-2 rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 hover:text-indigo-600 font-mono text-xs transition" title="Add 1 minute">
                +1m
              </button>
              <button onclick="dispatchComponentAction('${node.id}', 'adjust_duration', { delta_seconds: -60 })"
                      class="px-2.5 py-2 rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 hover:text-indigo-600 font-mono text-xs transition" title="Subtract 1 minute">
                -1m
              </button>
            </div>
          </div>
        `;

        window.activeTimers = window.activeTimers || {};
        if (window.activeTimers[node.id]) clearInterval(window.activeTimers[node.id]);
        if (isRunning && rem > 0) {
          window.activeTimers[node.id] = setInterval(() => {
            rem--;
            if (rem < 0) {
              clearInterval(window.activeTimers[node.id]);
              return;
            }
            const m = Math.floor(rem / 60);
            const s = rem % 60;
            const el = document.getElementById(`timer-display-${node.id}`);
            const bar = document.getElementById(`timer-bar-${node.id}`);
            if (el) el.textContent = `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
            if (bar) bar.style.width = `${Math.round(((dur - rem) / (dur || 1)) * 100)}%`;
          }, 1000);
        }
      }
      else if (cid === 'stopwatch_timer') {
        const isRunning = !!p.is_running;
        const elapsed = p.elapsed_seconds || 0;
        const m = Math.floor(elapsed / 60);
        const s = elapsed % 60;
        const timeStr = `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}.0`;
        const laps = p.laps || [];

        container.innerHTML = `
          <div class="space-y-4">
            <div class="flex items-center justify-between text-xs">
              <span class="font-bold text-slate-700 dark:text-slate-300">Stopwatch</span>
              <span class="font-mono text-[10px] text-slate-400">${laps.length} laps</span>
            </div>
            <div class="text-center py-4 bg-slate-50 dark:bg-slate-900/60 rounded-xl border border-slate-200 dark:border-slate-800">
              <div class="text-3xl font-black font-mono tracking-wider text-slate-900 dark:text-white">${timeStr}</div>
            </div>
            <div class="flex justify-center gap-2">
              <button onclick="dispatchComponentAction('${node.id}', '${isRunning ? 'stop' : 'start'}', {})"
                      class="px-4 py-1.5 rounded-lg ${isRunning ? 'bg-rose-600' : 'bg-emerald-600'} text-white font-semibold text-xs">
                ${isRunning ? 'Stop' : 'Start'}
              </button>
              <button onclick="dispatchComponentAction('${node.id}', 'lap', {})"
                      class="px-3 py-1.5 rounded-lg bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300 font-semibold text-xs">
                Lap
              </button>
              <button onclick="dispatchComponentAction('${node.id}', 'reset', {})"
                      class="px-3 py-1.5 rounded-lg bg-slate-100 dark:bg-slate-900 text-slate-600 dark:text-slate-400 font-semibold text-xs">
                Reset
              </button>
            </div>
          </div>
        `;
      }
      else if (cid === 'pomodoro_clock') {
        const mode = p.mode || 'focus';
        const rem = p.remaining_seconds || 1500;
        const m = Math.floor(rem / 60);
        const s = rem % 60;
        const timeStr = `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
        container.innerHTML = `
          <div class="space-y-3">
            <div class="flex rounded-lg bg-slate-100 dark:bg-slate-900 p-1 text-[11px] font-semibold">
              <button class="flex-1 py-1 rounded text-center ${mode === 'focus' ? 'bg-indigo-600 text-white' : 'text-slate-500'}">Focus (25m)</button>
              <button class="flex-1 py-1 rounded text-center ${mode === 'short_break' ? 'bg-indigo-600 text-white' : 'text-slate-500'}">Short Break</button>
              <button class="flex-1 py-1 rounded text-center ${mode === 'long_break' ? 'bg-indigo-600 text-white' : 'text-slate-500'}">Long Break</button>
            </div>
            <div class="text-center py-4 bg-slate-50 dark:bg-slate-900/60 rounded-xl border border-slate-200 dark:border-slate-800">
              <div class="text-4xl font-black font-mono text-indigo-600 dark:text-indigo-400">${timeStr}</div>
              <div class="text-[11px] text-slate-400 mt-1">Session ${p.current_session || 1} of 4</div>
            </div>
            <div class="flex justify-center gap-2">
              <button onclick="dispatchComponentAction('${node.id}', '${p.is_running ? 'pause_timer' : 'start_timer'}', {})"
                      class="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs">
                ${p.is_running ? 'Pause' : 'Start Focus'}
              </button>
              <button onclick="dispatchComponentAction('${node.id}', 'reset_timer', {})"
                      class="px-3 py-2 rounded-lg bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300 font-semibold text-xs">
                Reset
              </button>
            </div>
          </div>
        `;
      }
      else if (cid === 'date_range_picker') {
        const presets = p.preset_options || ['Today', 'Last 7 Days', 'Last 30 Days', 'This Quarter', 'Year to Date'];
        const selected = p.selected_range || 'Last 30 Days';
        container.innerHTML = `
          <div class="space-y-3">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <span class="text-xs font-bold text-slate-700 dark:text-slate-300 flex items-center gap-1.5">
                <span>📅</span>
                <span>${p.label || 'Date Range Filter'}</span>
              </span>
              <span class="text-[10px] font-mono px-2 py-0.5 rounded bg-indigo-100 dark:bg-indigo-950 text-indigo-700 dark:text-indigo-300 font-bold">
                Active: ${selected}
              </span>
            </div>
            <div class="flex flex-wrap gap-1.5">
              ${presets.map(opt => `
                <button onclick="dispatchComponentAction('${node.id}', 'select_range', { range: '${opt}' })"
                        class="px-3 py-1.5 rounded-lg text-xs font-semibold transition ${selected === opt ? 'bg-indigo-600 text-white shadow-sm' : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700'}">
                  ${opt}
                </button>
              `).join('')}
            </div>
            <div class="pt-1 flex items-center gap-2 text-xs">
              <input type="date" id="range-start-${node.id}" value="${p.start_date || '2026-09-17'}"
                     class="bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg px-2.5 py-1 text-slate-700 dark:text-slate-300 focus:outline-none">
              <span class="text-slate-400 font-mono">→</span>
              <input type="date" id="range-end-${node.id}" value="${p.end_date || '2026-10-17'}"
                     class="bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg px-2.5 py-1 text-slate-700 dark:text-slate-300 focus:outline-none">
              <button onclick="const s=document.getElementById('range-start-${node.id}').value; const e=document.getElementById('range-end-${node.id}').value; dispatchComponentAction('${node.id}', 'apply_range', { range: 'Custom', start_date: s, end_date: e });"
                      class="px-3 py-1 rounded-lg bg-slate-900 dark:bg-slate-100 text-white dark:text-slate-900 font-semibold text-xs hover:opacity-90 transition">
                Apply
              </button>
            </div>
          </div>
        `;
      }
      else if (cid === 'sidebar_navigation') {
        const items = p.nav_items || [
          { id: 'dashboard', label: 'Dashboard', icon: '📊', badge: 'Live' },
          { id: 'analytics', label: 'Analytics', icon: '📈' },
          { id: 'customers', label: 'Customers', icon: '👥', badge: '1.4k' },
          { id: 'orders', label: 'Orders', icon: '📦' },
          { id: 'settings', label: 'Settings', icon: '⚙️' }
        ];
        const active = p.active_item || 'dashboard';
        container.innerHTML = `
          <div class="space-y-4">
            <div class="flex items-center gap-2.5 pb-2 border-b border-slate-100 dark:border-slate-800">
              <div class="h-7 w-7 rounded-lg bg-indigo-600 text-white font-bold flex items-center justify-center text-xs">Ω</div>
              <div>
                <div class="font-bold text-xs text-slate-900 dark:text-white">${p.app_name || 'ACRE SaaS Platform'}</div>
                <div class="text-[10px] text-slate-400">${p.user_name || 'Admin Workspace'}</div>
              </div>
            </div>
            <nav class="space-y-1">
              ${items.map(it => `
                <div class="flex items-center justify-between px-3 py-2 rounded-xl text-xs font-semibold cursor-pointer transition ${it.id === active ? 'bg-indigo-600 text-white shadow-sm' : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'}">
                  <div class="flex items-center gap-2">
                    <span>${it.icon || '•'}</span>
                    <span>${it.label}</span>
                  </div>
                  ${it.badge ? `<span class="px-1.5 py-0.2 rounded-full text-[10px] ${it.id === active ? 'bg-indigo-500 text-white' : 'bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-300'}">${it.badge}</span>` : ''}
                </div>
              `).join('')}
            </nav>
          </div>
        `;
      }
      else if (cid === 'top_navbar') {
        const crumbs = p.breadcrumbs || ['Dashboard', 'Overview'];
        container.innerHTML = `
          <div class="flex items-center justify-between text-xs py-1">
            <div class="flex items-center gap-2 text-slate-500 dark:text-slate-400 font-medium">
              ${crumbs.map((c, i) => `<span>${c}</span>${i < crumbs.length - 1 ? '<span class="text-slate-300 dark:text-slate-600">/</span>' : ''}`).join('')}
            </div>
            <div class="flex items-center gap-3">
              <div class="flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 text-[11px] text-slate-500 font-mono">
                <span>🔍 Search</span>
                <span class="px-1 rounded bg-slate-200 dark:bg-slate-700 text-[9px]">⌘K</span>
              </div>
              <div class="h-6 w-6 rounded-full bg-indigo-500 text-white font-bold flex items-center justify-center text-[10px]">A</div>
            </div>
          </div>
        `;
      }
      else if (cid === 'command_palette') {
        const commands = p.commands || [
          { title: 'Create new project', shortcut: '⌘N', category: 'General' },
          { title: 'Search orders and revenue', shortcut: '⌘F', category: 'Navigation' },
          { title: 'Open team permissions', shortcut: '⌘P', category: 'Settings' }
        ];
        container.innerHTML = `
          <div class="space-y-3">
            <div class="relative">
              <input type="text" placeholder="Type a command or search..."
                     class="w-full bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl px-3 py-2 text-xs focus:outline-none focus:border-indigo-500">
            </div>
            <div class="space-y-1">
              ${commands.map(cmd => `
                <div class="flex items-center justify-between px-2.5 py-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800/80 cursor-pointer text-xs transition">
                  <span class="text-slate-700 dark:text-slate-300">${cmd.title}</span>
                  <span class="font-mono text-[10px] px-1.5 py-0.5 rounded bg-slate-200 dark:bg-slate-800 text-slate-500">${cmd.shortcut || '↵'}</span>
                </div>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'code_editor_card') {
        const lang = p.language || 'typescript';
        const code = p.code || 'export interface UserSession {\n  id: string;\n  tenantId: string;\n  role: "admin" | "member";\n  isActive: boolean;\n}';
        const lines = code.split('\n');
        container.innerHTML = `
          <div class="rounded-xl overflow-hidden border border-slate-800 bg-[#0d1117] text-[#c9d1d9] font-mono text-xs shadow-md">
            <div class="flex items-center justify-between px-3 py-2 bg-[#161b22] border-b border-slate-800 text-[11px]">
              <span class="text-slate-400 font-bold">${p.filename || `snippet.${lang}`}</span>
              <span class="px-2 py-0.5 rounded bg-slate-800 text-[10px] text-indigo-400 font-bold uppercase">${lang}</span>
            </div>
            <div class="p-3 overflow-x-auto">
              <pre class="leading-relaxed"><code>${lines.map((l, idx) => `<span class="text-slate-600 select-none mr-3">${String(idx+1).padStart(2, ' ')}</span>${l.replace(/</g, '&lt;').replace(/>/g, '&gt;')}`).join('\n')}</code></pre>
            </div>
          </div>
        `;
      }
      else if (cid === 'file_tree_viewer') {
        const tree = p.tree_data || [
          { name: 'src', type: 'folder', children: ['index.ts', 'scene_graph.ts', 'components/'] },
          { name: 'tests', type: 'folder', children: ['test_scene.py', 'test_grounder.py'] },
          { name: 'package.json', type: 'file' }
        ];
        container.innerHTML = `
          <div class="space-y-1 font-mono text-xs">
            <div class="font-bold text-slate-500 pb-1 border-b border-slate-100 dark:border-slate-800">📂 ${p.root_label || 'Project Root'}</div>
            ${tree.map(nodeItem => `
              <div class="space-y-1 pl-2">
                <div class="flex items-center gap-1.5 text-slate-800 dark:text-slate-200">
                  <span>${nodeItem.type === 'folder' ? '📁' : '📄'}</span>
                  <span class="font-semibold">${nodeItem.name}</span>
                </div>
                ${nodeItem.children ? nodeItem.children.map(ch => `
                  <div class="pl-6 text-slate-500 dark:text-slate-400 text-[11px] flex items-center gap-1">
                    <span>${ch.endsWith('/') ? '📁' : '•'}</span>
                    <span>${ch}</span>
                  </div>
                `).join('') : ''}
              </div>
            `).join('')}
          </div>
        `;
      }
      else if (cid === 'audit_log_viewer') {
        const events = p.events || [
          { timestamp: '14:22:01', user: 'admin@acre.dev', action: 'API_KEY_CREATED', severity: 'info', ip: '192.168.1.1' },
          { timestamp: '13:58:19', user: 'alice@acre.dev', action: 'ROLE_MODIFIED', severity: 'warn', ip: '10.0.0.42' },
          { timestamp: '12:30:45', user: 'system', action: 'SCHEMA_MIGRATED', severity: 'info', ip: 'internal' }
        ];
        container.innerHTML = `
          <div class="space-y-2">
            <div class="flex items-center justify-between text-xs text-slate-500 pb-1 border-b border-slate-100 dark:border-slate-800">
              <span class="font-bold">Security Audit Log</span>
              <span class="font-mono text-[10px]">${events.length} events logged</span>
            </div>
            <div class="space-y-1.5">
              ${events.map(ev => `
                <div class="flex items-center justify-between p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 text-xs">
                  <div class="space-y-0.5">
                    <div class="font-bold font-mono text-[11px] text-slate-800 dark:text-slate-200">${ev.action}</div>
                    <div class="text-[10px] text-slate-400">${ev.user} · ${ev.ip}</div>
                  </div>
                  <div class="text-right space-y-0.5">
                    <span class="px-1.5 py-0.5 rounded text-[9px] font-bold uppercase font-mono ${ev.severity === 'warn' ? 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-400' : 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-400'}">${ev.severity}</span>
                    <div class="text-[10px] font-mono text-slate-400">${ev.timestamp}</div>
                  </div>
                </div>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'permissions_matrix') {
        const roles = p.roles || ['Admin', 'Manager', 'Member', 'Viewer'];
        const perms = p.permissions || ['Read', 'Write', 'Delete', 'Administer'];
        container.innerHTML = `
          <div class="overflow-x-auto">
            <table class="w-full text-left text-xs">
              <thead>
                <tr class="border-b border-slate-200 dark:border-slate-800 text-slate-400 font-mono text-[10px]">
                  <th class="py-1.5 px-2">Role</th>
                  ${perms.map(perm => `<th class="py-1.5 px-2 text-center">${perm}</th>`).join('')}
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100 dark:divide-slate-800/60">
                ${roles.map((r, idx) => `
                  <tr>
                    <td class="py-2 px-2 font-bold text-slate-800 dark:text-slate-200">${r}</td>
                    ${perms.map((_, pIdx) => `
                      <td class="py-2 px-2 text-center">
                        <input type="checkbox" ${(idx === 0 || pIdx < 2) ? 'checked' : ''} class="rounded text-indigo-600 focus:ring-indigo-500">
                      </td>
                    `).join('')}
                  </tr>
                `).join('')}
              </tbody>
            </table>
          </div>
        `;
      }
      else if (cid === 'feature_flag_manager') {
        const flags = p.flags || [
          { key: 'generative_dashboards_v2', name: 'GenUI Multi-Instance', enabled: true, rollout: 100 },
          { key: 'dark_mode_v2', name: 'High Contrast Dark Theme', enabled: true, rollout: 50 },
          { key: 'ai_copilot_assistant', name: 'AI Copilot Assistant', enabled: false, rollout: 0 }
        ];
        container.innerHTML = `
          <div class="space-y-3">
            <div class="flex items-center justify-between text-xs text-slate-500 pb-1 border-b border-slate-100 dark:border-slate-800">
              <span class="font-bold">Feature Flags (${p.environment || 'Production'})</span>
              <span class="font-mono text-[10px] text-emerald-600">● Live</span>
            </div>
            <div class="space-y-2">
              ${flags.map(f => `
                <div class="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 space-y-1.5 text-xs">
                  <div class="flex items-center justify-between">
                    <div>
                      <div class="font-bold text-slate-900 dark:text-white">${f.name}</div>
                      <div class="font-mono text-[10px] text-slate-400">${f.key}</div>
                    </div>
                    <label class="relative inline-flex items-center cursor-pointer">
                      <input type="checkbox" ${f.enabled ? 'checked' : ''} class="sr-only peer">
                      <div class="w-8 h-4 bg-slate-200 peer-focus:outline-none rounded-full peer dark:bg-slate-700 peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-3 after:w-3 after:transition-all peer-checked:bg-indigo-600"></div>
                    </label>
                  </div>
                  <div class="flex items-center gap-2 text-[10px] font-mono text-slate-500">
                    <span>Rollout:</span>
                    <div class="flex-1 bg-slate-200 dark:bg-slate-800 h-1.5 rounded-full overflow-hidden">
                      <div class="bg-indigo-600 h-full" style="width: ${f.rollout || 0}%"></div>
                    </div>
                    <span>${f.rollout || 0}%</span>
                  </div>
                </div>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'api_key_manager') {
        const keys = p.keys || [
          { name: 'Production API Key', prefix: 'pk_live_49f8...', created: '2026-09-01', active: true },
          { name: 'Development Webhook', prefix: 'pk_test_88a2...', created: '2026-10-10', active: true }
        ];
        container.innerHTML = `
          <div class="space-y-3">
            <div class="flex items-center justify-between text-xs pb-1 border-b border-slate-100 dark:border-slate-800">
              <span class="font-bold text-slate-700 dark:text-slate-300">API Access Tokens</span>
              <button class="px-2 py-1 rounded bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-[10px]">+ Generate Key</button>
            </div>
            <div class="space-y-2">
              ${keys.map(k => `
                <div class="flex items-center justify-between p-2.5 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 text-xs">
                  <div>
                    <div class="font-bold text-slate-800 dark:text-slate-200">${k.name}</div>
                    <div class="font-mono text-[11px] text-slate-500">${k.prefix}</div>
                  </div>
                  <div class="flex items-center gap-2">
                    <button class="px-2 py-1 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:text-indigo-600 font-mono text-[10px]">Copy</button>
                    <button class="px-2 py-1 rounded bg-rose-50 dark:bg-rose-950 text-rose-600 text-[10px] font-semibold">Revoke</button>
                  </div>
                </div>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'radar_chart') {
        const categories = p.categories || ['Performance', 'Reliability', 'Security', 'Coverage', 'Usability'];
        const values = p.values || [90, 85, 95, 80, 88];
        const count = categories.length;
        const radius = 65;
        const cx = 100;
        const cy = 100;
        const points = values.map((val, idx) => {
          const angle = (Math.PI * 2 / count) * idx - Math.PI / 2;
          const r = (val / 100) * radius;
          return `${(cx + r * Math.cos(angle)).toFixed(1)},${(cy + r * Math.sin(angle)).toFixed(1)}`;
        }).join(' ');

        container.innerHTML = `
          <div class="space-y-3">
            <div class="flex items-center justify-between text-xs text-slate-500">
              <span class="font-bold">${p.title || 'Multi-Dimensional Assessment'}</span>
              <span class="font-mono text-[10px]">Radar Metric</span>
            </div>
            <div class="flex justify-center">
              <svg viewBox="0 0 200 200" class="w-48 h-48 overflow-visible">
                <circle cx="100" cy="100" r="20" fill="none" stroke="#cbd5e1" stroke-dasharray="2,2" class="dark:stroke-slate-700"/>
                <circle cx="100" cy="100" r="45" fill="none" stroke="#cbd5e1" stroke-dasharray="2,2" class="dark:stroke-slate-700"/>
                <circle cx="100" cy="100" r="65" fill="none" stroke="#94a3b8" class="dark:stroke-slate-600"/>
                <polygon points="${points}" fill="rgba(99, 102, 241, 0.25)" stroke="var(--brand)" stroke-width="2"/>
                ${categories.map((cat, idx) => {
                  const angle = (Math.PI * 2 / count) * idx - Math.PI / 2;
                  const lx = (cx + (radius + 18) * Math.cos(angle)).toFixed(1);
                  const ly = (cy + (radius + 18) * Math.sin(angle)).toFixed(1);
                  return `<text x="${lx}" y="${ly}" text-anchor="middle" font-size="8" fill="#64748b" font-weight="600">${cat}</text>`;
                }).join('')}
              </svg>
            </div>
          </div>
        `;
      }
      else if (cid === 'heatmap_chart') {
        container.innerHTML = `
          <div class="space-y-3">
            <div class="flex items-center justify-between text-xs text-slate-500">
              <span class="font-bold">${p.title || 'Activity Intensity Heatmap'}</span>
              <div class="flex items-center gap-1 text-[9px] font-mono">
                <span>Less</span>
                <span class="h-2 w-2 rounded bg-slate-200 dark:bg-slate-800"></span>
                <span class="h-2 w-2 rounded bg-indigo-300"></span>
                <span class="h-2 w-2 rounded bg-indigo-500"></span>
                <span class="h-2 w-2 rounded bg-indigo-700"></span>
                <span>More</span>
              </div>
            </div>
            <div class="grid grid-cols-7 gap-1.5 pt-1">
              ${Array.from({ length: 28 }).map((_, i) => {
                const intens = (i * 7 + 13) % 4;
                const colors = ['bg-slate-100 dark:bg-slate-800', 'bg-indigo-200 dark:bg-indigo-950', 'bg-indigo-400 dark:bg-indigo-700', 'bg-indigo-600'];
                return `<div class="h-6 rounded ${colors[intens]} flex items-center justify-center text-[9px] font-mono text-white/80" title="Day ${i+1}: ${intens * 25}%">${i+1}</div>`;
              }).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'cohort_table') {
        const cohorts = [
          { name: 'Aug 2026', size: '1,200', ret: ['100%', '84%', '68%', '52%', '45%'] },
          { name: 'Sep 2026', size: '1,450', ret: ['100%', '86%', '71%', '58%'] },
          { name: 'Oct 2026', size: '1,820', ret: ['100%', '89%', '74%'] },
        ];
        container.innerHTML = `
          <div class="overflow-x-auto space-y-2">
            <div class="text-xs font-bold text-slate-700 dark:text-slate-300">${p.title || 'User Retention Cohort Matrix'}</div>
            <table class="w-full text-left text-xs font-mono">
              <thead>
                <tr class="text-[10px] text-slate-400 border-b border-slate-200 dark:border-slate-800">
                  <th class="py-1">Cohort</th>
                  <th class="py-1">Users</th>
                  <th class="py-1 text-center">M0</th>
                  <th class="py-1 text-center">M1</th>
                  <th class="py-1 text-center">M2</th>
                  <th class="py-1 text-center">M3</th>
                  <th class="py-1 text-center">M4</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100 dark:divide-slate-800/60">
                ${cohorts.map(c => `
                  <tr>
                    <td class="py-1.5 font-bold text-slate-800 dark:text-slate-200">${c.name}</td>
                    <td class="py-1.5 text-slate-500">${c.size}</td>
                    ${[0, 1, 2, 3, 4].map(idx => {
                      const val = c.ret[idx];
                      if (!val) return '<td class="py-1.5 text-center text-slate-300">-</td>';
                      const num = parseInt(val);
                      const bg = num >= 80 ? 'bg-indigo-600 text-white' : num >= 60 ? 'bg-indigo-500 text-white' : num >= 45 ? 'bg-indigo-300 text-slate-900' : 'bg-slate-200 text-slate-700';
                      return `<td class="py-1.5 text-center"><span class="px-1.5 py-0.5 rounded text-[10px] ${bg}">${val}</span></td>`;
                    }).join('')}
                  </tr>
                `).join('')}
              </tbody>
            </table>
          </div>
        `;
      }
      else if (cid === 'rating_input') {
        const val = p.value || 4;
        container.innerHTML = `
          <div class="space-y-2 text-center py-2">
            <div class="text-xs font-bold text-slate-700 dark:text-slate-300">${p.label || 'Customer Satisfaction Rating'}</div>
            <div class="flex items-center justify-center gap-1.5 text-2xl cursor-pointer">
              ${[1, 2, 3, 4, 5].map(star => `
                <span onclick="dispatchComponentAction('${node.id}', 'rate', { value: ${star} })"
                      class="${star <= val ? 'text-amber-400 hover:scale-110' : 'text-slate-300 dark:text-slate-700 hover:text-amber-300'} transition">★</span>
              `).join('')}
            </div>
            <div class="text-[11px] font-mono text-slate-400">${val} out of 5 stars</div>
          </div>
        `;
      }
      else if (cid === 'stat_card') {
        container.innerHTML = `
          <div class="space-y-2">
            <div class="flex items-center justify-between text-xs text-slate-500">
              <span>${p.label || 'Stat'}</span>
              <span>${p.icon || '📌'}</span>
            </div>
            <div class="text-2xl font-black text-slate-900 dark:text-white">${p.value || '100%'}</div>
            <div class="text-[11px] text-slate-400">${p.subtext || 'Live metric'}</div>
          </div>
        `;
      }
      else if (cid === 'system_status_widget') {
        const services = p.services || [
          { name: 'Core API Gateway', status: 'operational', uptime: '99.98%' },
          { name: 'Gemma 2 Embeddings', status: 'operational', uptime: '99.99%' },
          { name: 'Database Replication', status: 'operational', uptime: '100%' }
        ];
        container.innerHTML = `
          <div class="space-y-3">
            <div class="flex items-center justify-between text-xs">
              <span class="font-bold text-slate-800 dark:text-slate-200">System Infrastructure</span>
              <span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-400">All Operational</span>
            </div>
            <div class="space-y-1.5">
              ${services.map(s => `
                <div class="flex items-center justify-between p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 text-xs">
                  <div class="flex items-center gap-2">
                    <span class="h-2 w-2 rounded-full bg-emerald-500"></span>
                    <span class="font-semibold text-slate-700 dark:text-slate-300">${s.name}</span>
                  </div>
                  <span class="font-mono text-[10px] text-slate-400">${s.uptime}</span>
                </div>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'timesheet_table') {
        const entries = p.entries || [
          { day: 'Mon', project: 'ACRE GenUI Core', hours: 7.5 },
          { day: 'Tue', project: 'Multi-Instance DAG', hours: 8.0 },
          { day: 'Wed', project: 'Component Registry (100)', hours: 8.5 }
        ];
        const total = entries.reduce((acc, e) => acc + (e.hours || 0), 0);
        container.innerHTML = `
          <div class="space-y-2">
            <div class="flex items-center justify-between text-xs text-slate-500 pb-1 border-b border-slate-100 dark:border-slate-800">
              <span class="font-bold">Weekly Timesheet</span>
              <span class="font-mono font-bold text-indigo-600 dark:text-indigo-400">Total: ${total.toFixed(1)} hrs</span>
            </div>
            <div class="space-y-1">
              ${entries.map(e => `
                <div class="flex items-center justify-between p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 text-xs">
                  <div class="flex items-center gap-2">
                    <span class="font-bold font-mono text-slate-500 w-8">${e.day}</span>
                    <span class="font-semibold text-slate-800 dark:text-slate-200">${e.project}</span>
                  </div>
                  <span class="font-mono font-bold text-slate-900 dark:text-white">${e.hours}h</span>
                </div>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'segmented_control') {
        const options = p.options || ['Weekly', 'Monthly', 'Quarterly', 'Annual'];
        const sel = p.selected || 'Monthly';
        container.innerHTML = `
          <div class="space-y-2">
            <div class="text-xs font-bold text-slate-700 dark:text-slate-300">${p.label || 'Frequency View'}</div>
            <div class="flex rounded-xl bg-slate-100 dark:bg-slate-800/80 p-1 text-xs font-semibold">
              ${options.map(opt => `
                <button onclick="dispatchComponentAction('${node.id}', 'select_segment', { value: '${opt}' })"
                        class="flex-1 py-1.5 rounded-lg text-center transition ${opt === sel ? 'bg-white dark:bg-slate-900 text-indigo-600 dark:text-indigo-400 shadow-sm font-bold' : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'}">
                  ${opt}
                </button>
              `).join('')}
            </div>
          </div>
        `;
      }
      else if (cid === 'color_picker') {
        const swatches = p.presets || ['#4f46e5', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#06b6d4'];
        const curr = p.color || '#4f46e5';
        container.innerHTML = `
          <div class="space-y-2">
            <div class="text-xs font-bold text-slate-700 dark:text-slate-300">${p.label || 'Brand Theme Color'}</div>
            <div class="flex items-center gap-2">
              ${swatches.map(col => `
                <div onclick="dispatchComponentAction('${node.id}', 'change_color', { color: '${col}' })"
                     class="h-7 w-7 rounded-lg cursor-pointer transition hover:scale-110 shadow-sm flex items-center justify-center"
                     style="background-color: ${col}">
                  ${col === curr ? '<span class="text-white text-xs font-bold">✓</span>' : ''}
                </div>
              `).join('')}
            </div>
          </div>
        `;
      }
      else {
        container.innerHTML = `
          <div class="space-y-3 text-xs">
            <p class="text-slate-600 dark:text-slate-300 leading-relaxed">${p.description || p.content || p.title || 'Component properties bound successfully.'}</p>
            <div class="grid grid-cols-2 gap-2 pt-1">
              ${Object.entries(p).filter(([k]) => k !== 'layout' && k !== 'description').map(([k, v]) => `
                <div class="p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
                  <div class="text-[10px] text-slate-400 font-mono uppercase">${k}</div>
                  <div class="font-semibold text-slate-800 dark:text-slate-200 truncate mt-0.5">
                    ${typeof v === 'object' ? (Array.isArray(v) ? `${v.length} items` : 'Object') : String(v)}
                  </div>
                </div>
              `).join('')}
            </div>
          </div>
        `;
      }
    }

    // ═════════════════════════════════════════════════════════════════════
    // COMPONENT LIBRARY SCREEN LOGIC
    // ═════════════════════════════════════════════════════════════════════

    async function loadComponentLibrary() {
      try {
        const res = await fetch('/api/genui/components');
        componentsCatalog = await res.json();
        document.getElementById('component-count').textContent = `${componentsCatalog.length} interactive components`;
        document.querySelectorAll('.fam-pill').forEach(pill => {
          const family = pill.dataset.fam;
          const count = family === 'all' ? componentsCatalog.length : componentsCatalog.filter(c => c.family === family).length;
          const name = family === 'all' ? 'All' : ({information:'Information', visualization:'Charts', forms:'Input', productivity:'Productivity', commerce:'Commerce', workflow:'Workflow'})[family];
          pill.textContent = `${name} · ${count}`;
          pill.setAttribute('aria-pressed', family === activeLibraryFamily ? 'true' : 'false');
        });
        renderLibraryGrid();
      } catch (err) {
        console.error('Failed to load components:', err);
      }
    }

    function setLibraryFamily(fam) {
      activeLibraryFamily = fam;
      document.querySelectorAll('.fam-pill').forEach(p => {
        p.setAttribute('aria-pressed', p.getAttribute('data-fam') === fam ? 'true' : 'false');
        if (p.getAttribute('data-fam') === fam) {
          p.className = 'fam-pill px-3 py-1 rounded-full bg-indigo-600 text-white font-bold';
        } else {
          p.className = 'fam-pill px-3 py-1 rounded-full bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-300 dark:hover:bg-slate-700';
        }
      });
      renderLibraryGrid();
    }

    function filterComponentLibrary() {
      renderLibraryGrid();
    }

    function renderLibraryGrid() {
      const q = (document.getElementById('lib-search')?.value || '').toLowerCase();
      const grid = document.getElementById('library-grid');
      if (!grid) return;
      libraryPreviewObserver?.disconnect();
      window.AcreComponents?.unmountWithin(grid);
      grid.replaceChildren();
      const featured = ['task_list', 'bar_chart', 'accordion_card', 'range_slider', 'countdown_timer', 'tabs_card', 'dropdown_select', 'tag_input', 'reorderable_list', 'sidebar_navigation', 'file_tree', 'expense_breakdown', 'timezone_clock', 'split_pane', 'notification_center', 'text_input'];
      const rank = c => featured.includes(c.id) ? featured.indexOf(c.id) : window.AcreComponents?.describe(c.id).origin === 'bencho-source' ? 20 : 30;
      const filtered = componentsCatalog.filter(c => (activeLibraryFamily === 'all' || c.family === activeLibraryFamily) && [c.id, c.title, c.description, ...Object.keys(c.props || {})].join(' ').toLowerCase().includes(q)).sort((a, b) => rank(a) - rank(b));
      document.getElementById('component-count').textContent = `${filtered.length} of ${componentsCatalog.length} interactive components`;
      if (!filtered.length) {
        const empty = document.createElement('p');
        empty.className = 'acre-empty col-span-full';
        empty.textContent = 'No components found. Try another search.';
        grid.appendChild(empty);
        return;
      }
      const mountPreview = target => {
        const c = componentsCatalog.find(item => item.id === target.dataset.component);
        if (!c || target.dataset.mounted) return;
        target.dataset.mounted = 'true';
        const node = {id: 'preview_' + c.id, component_id: c.id, label: c.title, node_type: 'COMPONENT', properties: structuredClone(c.default_props)};
        if (!window.AcreComponents?.mount(node, target, true)) {
          target.classList.add('acre-diagram');
          mountComponentRenderer(node, target);
        }
      };
      libraryPreviewObserver = new IntersectionObserver(entries => {
        entries.forEach(entry => { if (entry.isIntersecting) { mountPreview(entry.target); libraryPreviewObserver.unobserve(entry.target); } });
      }, {rootMargin: '120px'});
      filtered.forEach(c => {
        const origin = window.AcreComponents?.describe(c.id);
        const card = document.createElement('div');
        card.className = 'library-card';
        card.dataset.componentId = c.id;
        const stage = document.createElement('div');
        stage.className = 'library-stage';
        const preview = document.createElement('div');
        preview.className = 'library-preview';
        preview.dataset.component = c.id;
        preview.setAttribute('aria-label', c.title + ' preview');
        stage.appendChild(preview);
        const footer = document.createElement('div');
        footer.className = 'library-card-footer';
        const info = document.createElement('div');
        const title = document.createElement('h3');
        title.textContent = c.title;
        const subtitle = document.createElement('small');
        subtitle.textContent = origin?.origin === 'bencho-source' ? 'Bencho / ' + origin.title : c.family.charAt(0).toUpperCase() + c.family.slice(1);
        if (origin?.origin === 'bencho-source') { const dot = document.createElement('i'); dot.className = 'source-dot'; subtitle.prepend(dot); subtitle.title = 'Original Bencho markup, CSS and motion with ACRE data bindings'; }
        info.append(title, subtitle);
        const open = document.createElement('button');
        open.type = 'button';
        open.textContent = 'Open ↗';
        open.setAttribute('aria-label', 'Open ' + c.title + ' in workspace');
        open.onclick = () => openLibraryComponent(c.id);
        footer.append(info, open);
        card.append(stage, footer);
        grid.appendChild(card);
        libraryPreviewObserver.observe(preview);
      });
    }

    function openLibraryComponent(componentId) {
      const c = componentsCatalog.find(item => item.id === componentId);
      if (!c) return;
      const id = 'library_' + c.id;
      sceneRevision += 1;
      currentPriorGraph = null;
      currentScene = {graph_id: 'library_scene', title: c.title, nodes: {[id]: {id, component_id: c.id, node_type: 'COMPONENT', label: c.title, properties: structuredClone(c.default_props), layout: {col_span: 6}}}, edges: []};
      switchTab('workspace');
      renderSceneFromGraph(currentScene);
      document.getElementById('execution-status-bar').classList.remove('hidden');
      document.getElementById('stat-components').textContent = '1';
      document.getElementById('stat-dag').textContent = 'Component preview';
      document.getElementById('stat-latency').textContent = '—';
      document.getElementById('conversational-bar').classList.add('hidden');
    }

    // ═════════════════════════════════════════════════════════════════════
    // ═════════════════════════════════════════════════════════════════════
    // SCENARIO GALLERY SCREEN LOGIC
    // ═════════════════════════════════════════════════════════════════════

    async function loadScenarioGallery() {
      try {
        const res = await fetch('/api/genui/scenarios');
        scenariosCatalog = await res.json();
        renderGalleryGrid();
      } catch (err) {
        console.error('Failed to load scenarios:', err);
      }
    }

    function renderGalleryGrid() {
      const grid = document.getElementById('gallery-grid');
      if (!grid) return;

      grid.innerHTML = scenariosCatalog.map(sc => `
        <div class="card-panel rounded-2xl p-5 shadow-sm space-y-3 flex flex-col justify-between">
          <div class="space-y-2">
            <div class="flex items-center justify-between">
              <span class="text-[10px] font-mono font-bold uppercase text-teal-600 dark:text-teal-400 bg-teal-50 dark:bg-teal-950 px-2 py-0.5 rounded border border-teal-200 dark:border-teal-800">${sc.category}</span>
              <span class="text-xs font-mono font-bold uppercase text-slate-400">${sc.language}</span>
            </div>
            <h3 class="text-base font-bold text-slate-900 dark:text-white">${sc.title}</h3>
            <p class="text-xs text-slate-500 dark:text-slate-400">${sc.description}</p>
            <div class="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs italic font-sans text-slate-700 dark:text-slate-300">
              "${sc.prompt}"
            </div>
            <div class="text-[11px] font-mono text-slate-400">
              Expected: <strong class="text-slate-700 dark:text-slate-300">${sc.expected_components.join(', ')}</strong>
            </div>
          </div>

          <button onclick="setPromptAndRun('${sc.prompt.replace(/'/g, "\\'")}')"
                  class="w-full py-2 rounded-xl bg-slate-900 dark:bg-slate-100 hover:opacity-90 text-white dark:text-slate-900 font-semibold text-xs transition">
            Run Scenario
          </button>
        </div>
      `).join('');
    }

    // ═════════════════════════════════════════════════════════════════════
    // DEVELOPER INSPECTOR LOGIC
    // ═════════════════════════════════════════════════════════════════════

    function updateInspector(data) {
      if (!data && !currentScene) return;
      const d = data || { canonical_graph: currentPriorGraph, scene_graph: currentScene, latency_breakdown_ms: {} };

      // Render latency list
      const latList = document.getElementById('latency-breakdown-list');
      if (latList && d.latency_breakdown_ms) {
        latList.innerHTML = Object.entries(d.latency_breakdown_ms).map(([k, v]) => `
          <div class="flex justify-between py-1 border-b border-slate-100 dark:border-slate-800">
            <span class="text-slate-400">${k}:</span>
            <strong class="text-slate-800 dark:text-slate-200">${Number(v).toFixed(3)} ms</strong>
          </div>
        `).join('');
      }

      // Render provenance table
      const provBody = document.getElementById('provenance-tbody');
      if (provBody && d.scene_graph && d.scene_graph.nodes) {
        const rows = [];
        Object.values(d.scene_graph.nodes).forEach(n => {
          if (n.node_type === 'COMPONENT') {
            Object.entries(n.properties || {}).forEach(([pName, pVal]) => {
              const valStr = typeof pVal === 'object' ? JSON.stringify(pVal).slice(0, 25) + '...' : String(pVal);
              rows.push(`
                <tr class="hover:bg-slate-50 dark:hover:bg-slate-900/40">
                  <td class="py-2 px-3 font-semibold text-indigo-600 dark:text-indigo-400">${n.component_id}</td>
                  <td class="py-2 px-3 text-slate-700 dark:text-slate-300">${pName}</td>
                  <td class="py-2 px-3 text-slate-800 dark:text-slate-200">${valStr}</td>
                  <td class="py-2 px-3 text-slate-400">${typeof pVal}</td>
                  <td class="py-2 px-3 text-emerald-600 dark:text-emerald-400">BOUND</td>
                </tr>
              `);
            });
          }
        });
        provBody.innerHTML = rows.join('');
      }

      // Render Canonical SVG Nodes
      const svg = document.getElementById('canonical-svg');
      if (svg && d.canonical_graph && d.canonical_graph.nodes) {
        const nodes = Object.values(d.canonical_graph.nodes);
        const nodeEls = nodes.map((n, idx) => {
          const x = 50 + (idx % 5) * 120;
          const y = 50 + Math.floor(idx / 5) * 70;
          return `
            <g transform="translate(${x}, ${y})">
              <rect width="100" height="35" rx="8" fill="var(--brand)" fill-opacity="0.15" stroke="var(--brand)" stroke-width="1.5"/>
              <text x="50" y="16" font-size="9" fill="var(--brand-text)" text-anchor="middle" font-weight="bold">${n.node_type}</text>
              <text x="50" y="28" font-size="10" fill="#ffffff" text-anchor="middle">${String(n.value).slice(0, 12)}</text>
            </g>
          `;
        });
        svg.innerHTML = nodeEls.join('');
      }

      // Render Diagram Engine AST & DSL if diagram node present
      const diagAstPre = document.getElementById('diagram-ast-pre');
      const diagDslPre = document.getElementById('diagram-dsl-pre');
      if (diagAstPre && diagDslPre && d.scene_graph && d.scene_graph.nodes) {
        const diagNode = Object.values(d.scene_graph.nodes).find(n => n.properties && n.properties.mermaid_code);
        if (diagNode) {
          const p = diagNode.properties;
          diagAstPre.textContent = JSON.stringify(p.diagram_model || {}, null, 2);
          diagDslPre.textContent = p.mermaid_code || '';
        } else {
          diagAstPre.textContent = 'No active diagram component in scene.';
          diagDslPre.textContent = 'No active diagram component in scene.';
        }
      }
    }

    // Open the component collection without starting model inference on page load.
    window.addEventListener('DOMContentLoaded', () => {
      switchTab('library');
    });
  </script>
</body>
</html>
'''
