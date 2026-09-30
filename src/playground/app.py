"""
FastAPI Application for the CR-LDT V4.1 Interactive Playground.
"""

from __future__ import annotations
import os
import sys
from contextlib import asynccontextmanager
from typing import Dict, Any, Optional

from fastapi import FastAPI, Body, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import torch

from src.playground.schemas import (
    CompileRequest,
    CompileResponse,
    ReasonRequest,
    ReasonResponse,
    SolveRequest,
    SolveResponse,
    EXAMPLE_SCENARIOS,
)
from src.playground.service import playground_service


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initializes models once at application startup."""
    playground_service.initialize()
    yield


app = FastAPI(
    title="CR-LDT V4.1 Interactive Playground API",
    description="""
Local API and Playground for **CR-LDT V4.1: Belief-Gated Signed Deduction**.

### Endpoints
- **`POST /compile`**: Natural language $\\to$ Semantic Graph (entities, evidence, signed rules).
- **`POST /reason`**: Semantic Graph $\\to$ CR-LDT V4.1 recurrent deduction (beliefs, iterations, proofs).
- **`POST /solve`**: End-to-end convenience pipeline (Natural language $\\to$ Graph $\\to$ CR-LDT).
- **`GET /`** or **`GET /playground`**: Interactive graphical web dashboard.

### Core Theoretical Principle
> **Representation proposes. Belief proves.** Rules fire **strictly** when explicit lattice beliefs satisfy antecedent conditions.
""",
    version="4.1.0",
    lifespan=lifespan,
)

# Enable CORS for local testing
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["System"])
def health_check() -> Dict[str, Any]:
    """Returns system status, device information, and GPU memory."""
    vram_gb = 0.0
    gpu_name = "CPU"
    if torch.cuda.is_available():
        gpu_name = torch.cuda.get_device_name(0)
        vram_gb = round(torch.cuda.memory_allocated() / (1024**3), 3)

    return {
        "status": "online",
        "model": "CR-LDT V4.1 Belief-Gated Reasoner",
        "initialized": playground_service.initialized,
        "device": playground_service.device,
        "gpu_name": gpu_name,
        "vram_allocated_gb": vram_gb,
    }


@app.post(
    "/compile",
    response_model=CompileResponse,
    tags=["Pipeline"],
    summary="Compile natural language text into a semantic graph",
)
def compile_endpoint(request: CompileRequest = Body(..., openapi_examples=EXAMPLE_SCENARIOS)) -> CompileResponse:
    """
    Extracts entities, evidence with 4-valued states (UNKNOWN, TRUE, FALSE, CONFLICT),
    and directed signed implication rules from raw natural language.
    """
    try:
        return playground_service.compile(request)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Compilation error: {str(e)}")


@app.post(
    "/reason",
    response_model=ReasonResponse,
    tags=["Pipeline"],
    summary="Execute CR-LDT V4.1 recurrent lattice deduction on a semantic graph",
)
def reason_endpoint(request: ReasonRequest) -> ReasonResponse:
    """
    Runs CR-LDT V4.1 belief-gated message passing over a supplied graph.
    Returns explicit 4-valued beliefs, convergence iterations, and backward proof trees.
    """
    try:
        return playground_service.reason(request)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Reasoning error: {str(e)}")


@app.post(
    "/solve",
    response_model=SolveResponse,
    tags=["Pipeline"],
    summary="End-to-end: compile natural language and execute CR-LDT deduction",
)
def solve_endpoint(request: SolveRequest = Body(..., openapi_examples=EXAMPLE_SCENARIOS)) -> SolveResponse:
    """
    Convenience pipeline executing both `/compile` and `/reason`.
    Returns both the extracted semantic graph and the resulting logical deductions.
    """
    try:
        return playground_service.solve(request)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Pipeline error: {str(e)}")


# =========================================================================
# Interactive HTML UI
# =========================================================================

HTML_UI = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>CR-LDT V4.1 Interactive Playground</title>
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <style>
    :root {
      --bg: #0f172a;
      --card: #1e293b;
      --card-border: #334155;
      --text: #f8fafc;
      --text-muted: #94a3b8;
      --primary: #38bdf8;
      --primary-hover: #0284c7;
      --true-color: #22c55e;
      --false-color: #ef4444;
      --conflict-color: #a855f7;
      --unknown-color: #64748b;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
      padding: 16px;
    }
    header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding-bottom: 16px;
      border-bottom: 1px solid var(--card-border);
      margin-bottom: 20px;
    }
    h1 { font-size: 1.4rem; display: flex; align-items: center; gap: 8px; }
    .badge {
      font-size: 0.75rem;
      padding: 3px 8px;
      border-radius: 9999px;
      background: #0369a1;
      color: #e0f2fe;
    }
    .header-links a {
      color: var(--primary);
      text-decoration: none;
      margin-left: 16px;
      font-size: 0.9rem;
    }
    .header-links a:hover { text-decoration: underline; }
    
    .grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      grid-gap: 16px;
    }
    @media (max-width: 900px) {
      .grid { grid-template-columns: 1fr; }
    }
    .card {
      background: var(--card);
      border: 1px solid var(--card-border);
      border-radius: 8px;
      padding: 16px;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .card-title {
      font-size: 1.05rem;
      font-weight: 600;
      color: var(--primary);
      border-bottom: 1px solid var(--card-border);
      padding-bottom: 8px;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    
    /* Presets */
    .presets {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin-bottom: 4px;
    }
    .btn-preset {
      background: #334155;
      color: #cbd5e1;
      border: none;
      padding: 4px 10px;
      border-radius: 4px;
      cursor: pointer;
      font-size: 0.8rem;
    }
    .btn-preset:hover { background: #475569; color: #fff; }
    
    textarea {
      width: 100%;
      height: 160px;
      background: #090d16;
      border: 1px solid var(--card-border);
      color: #f1f5f9;
      padding: 10px;
      border-radius: 6px;
      font-family: monospace;
      font-size: 0.88rem;
      resize: vertical;
    }
    textarea:focus { outline: 1px solid var(--primary); }
    
    .controls {
      display: flex;
      gap: 10px;
      align-items: center;
      flex-wrap: wrap;
    }
    .btn-primary {
      background: var(--primary);
      color: #0f172a;
      font-weight: 600;
      border: none;
      padding: 8px 16px;
      border-radius: 6px;
      cursor: pointer;
    }
    .btn-primary:hover { background: var(--primary-hover); color: #fff; }
    .btn-secondary {
      background: #334155;
      color: #f8fafc;
      border: none;
      padding: 8px 14px;
      border-radius: 6px;
      cursor: pointer;
    }
    .btn-secondary:hover { background: #475569; }
    
    /* Beliefs Grid */
    .belief-cards {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
      gap: 10px;
      max-height: 280px;
      overflow-y: auto;
    }
    .belief-card {
      background: #090d16;
      border: 1px solid var(--card-border);
      padding: 10px;
      border-radius: 6px;
    }
    .b-name { font-weight: 600; font-size: 0.9rem; word-break: break-all; }
    .b-state-badge {
      display: inline-block;
      padding: 2px 6px;
      border-radius: 4px;
      font-weight: 700;
      font-size: 0.75rem;
      margin-top: 4px;
    }
    .state-TRUE { background: var(--true-color); color: #052e16; }
    .state-FALSE { background: var(--false-color); color: #450a0a; }
    .state-CONFLICT { background: var(--conflict-color); color: #2e1065; }
    .state-UNKNOWN { background: var(--unknown-color); color: #0f172a; }
    
    .viab-meter {
      height: 6px;
      background: #334155;
      border-radius: 3px;
      margin-top: 6px;
      overflow: hidden;
    }
    .viab-fill {
      height: 100%;
      background: var(--primary);
    }
    
    /* Lists */
    ul { list-style: none; }
    li.rule-item, li.ev-item {
      background: #090d16;
      border: 1px solid #1e293b;
      padding: 6px 10px;
      border-radius: 4px;
      margin-bottom: 6px;
      font-size: 0.84rem;
    }
    .formula { font-family: monospace; color: #38bdf8; font-weight: 600; }
    .proof-box {
      background: #090d16;
      border: 1px solid #1e293b;
      padding: 10px;
      border-radius: 6px;
      font-family: monospace;
      font-size: 0.8rem;
      white-space: pre-wrap;
      max-height: 260px;
      overflow-y: auto;
      color: #cbd5e1;
    }
    .trace-item {
      border-left: 2px solid var(--primary);
      padding-left: 10px;
      margin-bottom: 12px;
    }
    .trace-title { font-weight: bold; color: var(--primary); font-size: 0.85rem; }
    .fired-rule { color: var(--true-color); font-size: 0.8rem; }
    .blocked-rule { color: #f59e0b; font-size: 0.8rem; }
    .tabs { display: flex; gap: 8px; border-bottom: 1px solid #334155; padding-bottom: 6px; }
    .tab-btn { background: none; border: none; color: #94a3b8; cursor: pointer; font-size: 0.85rem; padding: 2px 6px; }
    .tab-btn.active { color: var(--primary); font-weight: bold; border-bottom: 2px solid var(--primary); }
  </style>
</head>
<body>

  <header>
    <div>
      <h1>CR-LDT V4.1 Playground <span class="badge">Belief-Gated Deduction</span></h1>
      <p style="font-size: 0.85rem; color: var(--text-muted);">
        Interactive reasoning lab: Test natural language scenarios with frozen Qwen + CR-LDT V4.1
      </p>
    </div>
    <div class="header-links">
      <a href="/docs" target="_blank">Swagger UI (/docs)</a>
      <a href="/health" target="_blank">Health Check</a>
    </div>
  </header>

  <div class="grid">
    <!-- PANEL 1: INPUT -->
    <div class="card">
      <div class="card-title">
        <span>1. Natural Language Scenario</span>
      </div>
      <div>
        <label style="font-size: 0.8rem; color: var(--text-muted); display: block; margin-bottom: 4px;">Preset Examples:</label>
        <div class="presets">
          <button class="btn-preset" onclick="loadPreset('pos_chain')">1. Positive Chain</button>
          <button class="btn-preset" onclick="loadPreset('unknown_blocked')">2. UNKNOWN (Blocked)</button>
          <button class="btn-preset" onclick="loadPreset('signed_reasoning')">3. Signed (~A -> ~B)</button>
          <button class="btn-preset" onclick="loadPreset('conflict')">4. Conflict</button>
          <button class="btn-preset" onclick="loadPreset('depth_8')">5. Depth 8 Chain</button>
        </div>
      </div>
      <textarea id="inputText" placeholder="Enter scenario sentences here..."></textarea>
      <div class="controls">
        <button class="btn-primary" onclick="solveAll()">⚡ Solve (End-to-End)</button>
        <button class="btn-secondary" onclick="compileOnly()">Compile Graph</button>
        <label style="font-size: 0.85rem; margin-left: auto;">
          <input type="checkbox" id="includeTrace" checked> Include Trace
        </label>
      </div>
    </div>

    <!-- PANEL 2: SEMANTIC GRAPH -->
    <div class="card">
      <div class="card-title">
        <span>2. Extracted Semantic Graph</span>
        <span id="graphStats" style="font-size: 0.8rem; color: var(--text-muted);">0 Entities | 0 Rules</span>
      </div>
      <div style="max-height: 250px; overflow-y: auto;">
        <div style="font-size: 0.85rem; font-weight: bold; margin-bottom: 4px; color: #cbd5e1;">Initial Evidence:</div>
        <ul id="evidenceList"><li style="color: var(--text-muted); font-size: 0.8rem;">No evidence parsed yet.</li></ul>
        <div style="font-size: 0.85rem; font-weight: bold; margin-top: 10px; margin-bottom: 4px; color: #cbd5e1;">Signed Rules:</div>
        <ul id="rulesList"><li style="color: var(--text-muted); font-size: 0.8rem;">No rules parsed yet.</li></ul>
      </div>
    </div>

    <!-- PANEL 3: BELIEFS -->
    <div class="card">
      <div class="card-title">
        <span>3. Derived Beliefs & Viability</span>
        <span id="convergenceBadge" class="badge" style="background: #334155;">Awaiting execution</span>
      </div>
      <div class="belief-cards" id="beliefCards">
        <p style="color: var(--text-muted); font-size: 0.85rem;">Click 'Solve' to run CR-LDT deduction.</p>
      </div>
    </div>

    <!-- PANEL 4: PROOF & TRACE -->
    <div class="card">
      <div class="card-title">
        <span>4. Proof DAG & Step-by-Step Trace</span>
        <div class="tabs">
          <button class="tab-btn active" id="tabProofBtn" onclick="switchTab('proof')">Proof Chains</button>
          <button class="tab-btn" id="tabTraceBtn" onclick="switchTab('trace')">Debug Trace</button>
        </div>
      </div>
      <div id="proofTabContent">
        <div class="proof-box" id="proofBox">Proof explanations will appear here after solving.</div>
      </div>
      <div id="traceTabContent" style="display: none; max-height: 260px; overflow-y: auto;">
        <div id="traceList" style="font-size: 0.8rem; color: var(--text-muted);">Step-by-step debug traces will appear here.</div>
      </div>
    </div>
  </div>

  <script>
    const PRESETS = {
      pos_chain: [
        "A is active.",
        "If A is active, B is active.",
        "If B is active, C is active."
      ].join("\\n"),
      unknown_blocked: [
        "The pump is not running.",
        "If the pump is running, coolant circulates."
      ].join("\\n"),
      signed_reasoning: [
        "The coolant pump is not running.",
        "If the coolant pump is not running, coolant does not circulate.",
        "If coolant does not circulate, reactor temperature rises."
      ].join("\\n"),
      conflict: [
        "Sensor A reports the valve is open.",
        "Sensor B reports the valve is closed."
      ].join("\\n"),
      depth_8: [
        "Stage 1 is operational.",
        "If Stage 1 is operational, Stage 2 is operational.",
        "If Stage 2 is operational, Stage 3 is operational.",
        "If Stage 3 is operational, Stage 4 is operational.",
        "If Stage 4 is operational, Stage 5 is operational.",
        "If Stage 5 is operational, Stage 6 is operational.",
        "If Stage 6 is operational, Stage 7 is operational.",
        "If Stage 7 is operational, Stage 8 is operational."
      ].join("\\n")
    };

    function loadPreset(key) {
      document.getElementById("inputText").value = PRESETS[key] || "";
    }

    function switchTab(tab) {
      document.getElementById("tabProofBtn").className = "tab-btn " + (tab === "proof" ? "active" : "");
      document.getElementById("tabTraceBtn").className = "tab-btn " + (tab === "trace" ? "active" : "");
      document.getElementById("proofTabContent").style.display = (tab === "proof" ? "block" : "none");
      document.getElementById("traceTabContent").style.display = (tab === "trace" ? "block" : "none");
    }

    async function compileOnly() {
      const text = document.getElementById("inputText").value.trim();
      if (!text) return;
      try {
        const resp = await fetch("/compile", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text: text })
        });
        const data = await resp.json();
        renderGraph(data);
      } catch (err) {
        alert("Compile error: " + err);
      }
    }

    async function solveAll() {
      const text = document.getElementById("inputText").value.trim();
      if (!text) return;
      const includeTrace = document.getElementById("includeTrace").checked;
      try {
        const resp = await fetch("/solve", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text: text, includeTrace: includeTrace, steps: 16 })
        });
        const data = await resp.json();
        renderGraph(data.graph);
        renderBeliefs(data);
        renderProofs(data.proofs);
        if (data.trace) renderTrace(data.trace);
      } catch (err) {
        alert("Solve error: " + err);
      }
    }

    function renderGraph(g) {
      document.getElementById("graphStats").innerText = `${g.entities.length} Entities | ${g.rules.length} Rules`;
      
      const evList = document.getElementById("evidenceList");
      evList.innerHTML = "";
      if (g.evidence.length === 0) {
        evList.innerHTML = '<li style="color: var(--text-muted); font-size: 0.8rem;">No initial evidence provided.</li>';
      } else {
        g.evidence.forEach(ev => {
          evList.innerHTML += `
            <li class="ev-item">
              <strong>${ev.entity}</strong>: 
              <span class="b-state-badge state-${ev.state}">${ev.state}</span>
              <span style="color: var(--text-muted); font-size: 0.75rem;">(${ev.source || "direct"})</span>
            </li>`;
        });
      }

      const rList = document.getElementById("rulesList");
      rList.innerHTML = "";
      if (g.rules.length === 0) {
        rList.innerHTML = '<li style="color: var(--text-muted); font-size: 0.8rem;">No implication rules extracted.</li>';
      } else {
        g.rules.forEach(r => {
          rList.innerHTML += `
            <li class="rule-item">
              <span class="formula">${r.formula}</span>
              <span style="font-size: 0.72rem; color: #94a3b8; margin-left: 6px;">[Rule Type ${r.rule_type}]</span>
            </li>`;
        });
      }
    }

    function renderBeliefs(data) {
      const badge = document.getElementById("convergenceBadge");
      badge.innerText = `Converged in ${data.iterations} iters (${data.fixedPointReached ? "Fixed Point" : "Max Steps"})`;
      badge.style.background = "#059669";

      const container = document.getElementById("beliefCards");
      container.innerHTML = "";
      data.beliefs.forEach(b => {
        const pct = Math.round(b.viability * 100);
        container.innerHTML += `
          <div class="belief-card">
            <div class="b-name">${b.entity}</div>
            <div style="display: flex; justify-content: space-between; align-items: center;">
              <span class="b-state-badge state-${b.state}">${b.state}</span>
              <span style="font-size: 0.75rem; color: #94a3b8;">viab: ${b.viability.toFixed(2)}</span>
            </div>
            <div class="viab-meter">
              <div class="viab-fill" style="width: ${pct}%;"></div>
            </div>
          </div>`;
      });
    }

    function renderProofs(proofs) {
      const box = document.getElementById("proofBox");
      if (!proofs || proofs.length === 0) {
        box.innerText = "No proofs generated.";
        return;
      }
      box.innerText = proofs.map(p => p.explanation).join("\\n\\n----------------------------------------\\n\\n");
    }

    function renderTrace(trace) {
      const list = document.getElementById("traceList");
      list.innerHTML = "";
      if (!trace || trace.length === 0) {
        list.innerHTML = "No trace captured.";
        return;
      }
      trace.forEach(iter => {
        let firedHtml = "";
        iter.rulesFired.forEach(rf => {
          firedHtml += `<div class="fired-rule">✓ FIRED: ${rf.formula} (ant: ${rf.antecedentBelief}, gate=1.0) &rarr; ${rf.consequentProduced}</div>`;
        });
        let blockedHtml = "";
        iter.rulesBlocked.forEach(rb => {
          blockedHtml += `<div class="blocked-rule">✗ BLOCKED: ${rb.formula} (req: ${rb.requiredBelief}, actual: ${rb.actualBelief}, gate=0.0)</div>`;
        });

        list.innerHTML += `
          <div class="trace-item">
            <div class="trace-title">Iteration T=${iter.iteration}</div>
            ${firedHtml || '<div style="font-size: 0.75rem; color: #64748b;">No rules fired.</div>'}
            ${blockedHtml}
          </div>`;
      });
    }

    // Load first preset by default
    loadPreset('signed_reasoning');
  </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse, tags=["Dashboard"], include_in_schema=False)
@app.get("/playground", response_class=HTMLResponse, tags=["Dashboard"], include_in_schema=False)
def serve_playground_dashboard():
    """Serves the interactive HTML graphical playground dashboard."""
    return HTMLResponse(content=HTML_UI)
