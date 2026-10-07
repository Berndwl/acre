"""
FastAPI Application for CR-LDT V4.1 Playground & CR-LDT V5 Local AI Hub World Model.
"""

from __future__ import annotations
import os
import sys
from contextlib import asynccontextmanager
from typing import Dict, Any, Optional, List

from fastapi import FastAPI, Body, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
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
from src.world.types import (
    AddEventRequest,
    SetTimeRequest,
    EventDeltaRecord,
    ScenarioRunResponse,
    SourceType,
    BeliefState,
    ActionType,
    PolicyDecision,
)
from src.world.engine import WorldEngine
from src.world.scenarios import (
    run_scenario,
    step_scenario,
    SCENARIOS,
)

# Global world engine instance
world_engine = WorldEngine(service=playground_service)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initializes models once at application startup."""
    playground_service.initialize()
    yield


app = FastAPI(
    title="CR-LDT V4.1 & V5 Interactive Playground & World Model API",
    description="""
Local API and Graphical Dashboard for:
1. **CR-LDT V4.1: Belief-Gated Signed Deduction** (Static text $\\to$ Semantic Graph $\\to$ Lattice Deduction).
2. **CR-LDT V5: Persistent World Model & Local AI Hub PoC** (Incremental events, time, retraction vs contradiction, action candidates, and 'WHY NOW?' provenance).

### Core Theoretical Principle
> **Representation proposes. Belief proves.** Rules fire strictly when explicit lattice beliefs satisfy antecedent polarities.
""",
    version="5.0.0",
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def public_validation_error(_request: Request, exc: RequestValidationError):
    """Return a stable validation envelope without echoing untrusted input."""
    first = exc.errors()[0] if exc.errors() else {}
    location = ".".join(str(item) for item in first.get("loc", []) if item != "body")
    message = first.get("msg", "Request validation failed")
    if location:
        message = f"{location}: {message}"
    return JSONResponse(status_code=422, content={"error": {"code": "INVALID_REQUEST", "message": message}})


@app.exception_handler(HTTPException)
async def stable_acre_http_error(_request: Request, exc: HTTPException):
    if isinstance(exc.detail, dict) and "error" in exc.detail:
        return JSONResponse(status_code=exc.status_code, content=exc.detail)
    return JSONResponse(status_code=exc.status_code, content={"error":{"code":"INVALID_REQUEST","message":str(exc.detail)}})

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
        "model": "CR-LDT V4.1 / V5 Local AI Hub",
        "initialized": playground_service.initialized,
        "device": playground_service.device,
        "gpu_name": gpu_name,
        "vram_allocated_gb": vram_gb,
        "world_clock": world_engine.clock,
        "world_entities": len(world_engine.entities),
        "world_events": len(world_engine.events),
    }


# =========================================================================
# CR-LDT V4.1 Static Pipeline Endpoints
# =========================================================================

@app.post(
    "/compile",
    response_model=CompileResponse,
    tags=["V4.1 Static Reasoning"],
    summary="Compile natural language text into a semantic graph",
)
def compile_endpoint(request: CompileRequest = Body(..., openapi_examples=EXAMPLE_SCENARIOS)) -> CompileResponse:
    try:
        return playground_service.compile(request)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Compilation error: {str(e)}")


@app.post(
    "/reason",
    response_model=ReasonResponse,
    tags=["V4.1 Static Reasoning"],
    summary="Execute CR-LDT V4.1 recurrent lattice deduction on a semantic graph",
)
def reason_endpoint(request: ReasonRequest) -> ReasonResponse:
    try:
        return playground_service.reason(request)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Reasoning error: {str(e)}")


@app.post(
    "/solve",
    response_model=SolveResponse,
    tags=["V4.1 Static Reasoning"],
    summary="End-to-end: compile natural language and execute CR-LDT deduction",
)
def solve_endpoint(request: SolveRequest = Body(..., openapi_examples=EXAMPLE_SCENARIOS)) -> SolveResponse:
    try:
        return playground_service.solve(request)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Pipeline error: {str(e)}")


# =========================================================================
# CR-LDT V5 Persistent World Model Endpoints
# =========================================================================

@app.post(
    "/world/events",
    response_model=EventDeltaRecord,
    tags=["V5 World Model"],
    summary="Incrementally append an observation or rule to the world model",
)
def add_world_event_endpoint(req: AddEventRequest) -> EventDeltaRecord:
    try:
        return world_engine.add_event(
            text=req.text,
            source=req.source,
            timestamp=req.timestamp,
            is_rule=req.is_rule or False,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"World event error: {str(e)}")


@app.get(
    "/world",
    tags=["V5 World Model"],
    summary="Retrieve full persistent world model state",
)
def get_world_endpoint() -> Dict[str, Any]:
    return world_engine.get_world()


@app.get(
    "/world/beliefs",
    tags=["V5 World Model"],
    summary="Retrieve all current world beliefs with proofs",
)
def get_world_beliefs_endpoint() -> Dict[str, Dict[str, Any]]:
    return world_engine.get_beliefs()


@app.get(
    "/world/events",
    tags=["V5 World Model"],
    summary="Retrieve full event timeline and deltas",
)
def get_world_events_endpoint() -> List[Dict[str, Any]]:
    return world_engine.get_events()


@app.get(
    "/world/actions",
    tags=["V5 World Model"],
    summary="Retrieve all proposed action candidates and policy decisions",
)
def get_world_actions_endpoint() -> List[Dict[str, Any]]:
    return world_engine.get_actions()


@app.post(
    "/world/time",
    tags=["V5 World Model"],
    summary="Update the simulated world clock",
)
def set_world_time_endpoint(req: SetTimeRequest) -> Dict[str, str]:
    world_engine.set_time(req.time)
    return {"status": "ok", "clock": world_engine.clock}


@app.post(
    "/world/reset",
    tags=["V5 World Model"],
    summary="Reset persistent world state",
)
@app.delete(
    "/world",
    tags=["V5 World Model"],
    summary="Reset persistent world state (DELETE)",
)
def reset_world_endpoint() -> Dict[str, Any]:
    world_engine.reset()
    return {"status": "reset", "clock": world_engine.clock}


@app.get(
    "/world/scenarios",
    tags=["V5 World Model"],
    summary="List all benchmark scenarios A through H",
)
def list_scenarios_endpoint() -> List[Dict[str, Any]]:
    res = []
    for s_id, s in sorted(SCENARIOS.items()):
        res.append({
            "id": s.id,
            "name": s.name,
            "description": s.description,
            "total_events": len(s.events),
            "expected_actions": [a.value for a in s.expected_actions],
            "if_else_solvable": s.is_if_else_trivially_solvable,
            "crl_dt_added_value": s.crl_dt_added_value,
        })
    return res


@app.post(
    "/world/scenarios/{name}/run",
    response_model=ScenarioRunResponse,
    tags=["V5 World Model"],
    summary="Execute an entire benchmark scenario A through H from clean start",
)
def run_scenario_endpoint(name: str) -> ScenarioRunResponse:
    try:
        return run_scenario(world_engine, name)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Scenario run error: {str(e)}")


@app.post(
    "/world/scenarios/{name}/step",
    response_model=EventDeltaRecord,
    tags=["V5 World Model"],
    summary="Advance a benchmark scenario by a single event",
)
def step_scenario_endpoint(name: str, step: int = Query(0, description="Step index (0-based)")) -> EventDeltaRecord:
    try:
        return step_scenario(world_engine, name, step)
    except (ValueError, IndexError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Scenario step error: {str(e)}")


# =========================================================================
# Interactive HTML Graphical UI (V4.1 & V5 Local AI Hub)
# =========================================================================

HTML_UI = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>CR-LDT Playground & Local AI Hub World Model</title>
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
      --surface-color: #0284c7;
      --ask-color: #f59e0b;
      --block-color: #dc2626;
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
      padding-bottom: 12px;
      border-bottom: 1px solid var(--card-border);
      margin-bottom: 16px;
    }
    h1 { font-size: 1.3rem; display: flex; align-items: center; gap: 8px; }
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
      margin-left: 14px;
      font-size: 0.85rem;
    }
    .header-links a:hover { text-decoration: underline; }

    /* Navigation Tabs */
    .tab-bar {
      display: flex;
      gap: 8px;
      margin-bottom: 16px;
    }
    .tab-btn {
      padding: 8px 16px;
      border: 1px solid var(--card-border);
      background: var(--card);
      color: var(--text-muted);
      border-radius: 6px;
      cursor: pointer;
      font-weight: 500;
      font-size: 0.9rem;
      transition: all 0.2s ease;
    }
    .tab-btn:hover { background: #334155; color: var(--text); }
    .tab-btn.active {
      background: var(--primary);
      color: #0f172a;
      border-color: var(--primary);
      font-weight: 600;
    }

    .grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      grid-gap: 16px;
    }
    .grid-3 {
      display: grid;
      grid-template-columns: 1.1fr 1fr 1.1fr;
      grid-gap: 16px;
    }
    @media (max-width: 1024px) {
      .grid, .grid-3 { grid-template-columns: 1fr; }
    }
    .card {
      background: var(--card);
      border: 1px solid var(--card-border);
      border-radius: 8px;
      padding: 14px;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .card-title {
      font-size: 0.95rem;
      font-weight: 600;
      color: var(--primary);
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 1px solid rgba(255,255,255,0.06);
      padding-bottom: 6px;
    }
    textarea, input, select {
      width: 100%;
      background: #090d16;
      border: 1px solid var(--card-border);
      color: var(--text);
      padding: 8px 10px;
      border-radius: 6px;
      font-family: inherit;
      font-size: 0.85rem;
    }
    textarea { resize: vertical; min-height: 90px; }
    .btn-row {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
    }
    button.btn-primary {
      background: var(--primary);
      color: #0f172a;
      border: none;
      padding: 7px 14px;
      border-radius: 6px;
      font-weight: 600;
      font-size: 0.85rem;
      cursor: pointer;
    }
    button.btn-primary:hover { background: var(--primary-hover); }
    button.btn-secondary {
      background: #334155;
      color: var(--text);
      border: none;
      padding: 7px 14px;
      border-radius: 6px;
      font-size: 0.85rem;
      cursor: pointer;
    }
    button.btn-secondary:hover { background: #475569; }

    /* State & Policy Badges */
    .b-state-badge {
      font-size: 0.72rem;
      font-weight: 700;
      padding: 2px 7px;
      border-radius: 4px;
      text-transform: uppercase;
      letter-spacing: 0.03em;
    }
    .state-TRUE { background: rgba(34, 197, 94, 0.2); color: var(--true-color); border: 1px solid var(--true-color); }
    .state-FALSE { background: rgba(239, 68, 68, 0.2); color: var(--false-color); border: 1px solid var(--false-color); }
    .state-CONFLICT { background: rgba(168, 85, 247, 0.25); color: var(--conflict-color); border: 1px solid var(--conflict-color); }
    .state-UNKNOWN { background: rgba(100, 116, 139, 0.2); color: var(--unknown-color); border: 1px solid var(--unknown-color); }

    .policy-SURFACE { background: rgba(2, 132, 199, 0.2); color: #38bdf8; border: 1px solid #0284c7; }
    .policy-ASK { background: rgba(245, 158, 11, 0.2); color: #fbbf24; border: 1px solid #f59e0b; }
    .policy-BLOCK { background: rgba(220, 38, 38, 0.2); color: #f87171; border: 1px solid #dc2626; }

    .source-badge {
      font-size: 0.7rem;
      padding: 2px 6px;
      border-radius: 4px;
      background: #1e293b;
      border: 1px solid #475569;
      color: #94a3b8;
      font-weight: 600;
    }

    /* Lists and Cards */
    .timeline-item {
      background: #090d16;
      border: 1px solid var(--card-border);
      border-radius: 6px;
      padding: 8px 10px;
      margin-bottom: 8px;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }
    .timeline-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 0.75rem;
      color: var(--text-muted);
    }
    .timeline-text { font-size: 0.85rem; color: #f1f5f9; }

    .belief-card {
      background: #090d16;
      border: 1px solid var(--card-border);
      border-radius: 6px;
      padding: 8px 10px;
      margin-bottom: 8px;
    }
    .b-name { font-weight: 600; font-size: 0.85rem; margin-bottom: 2px; }
    .b-proof { font-size: 0.72rem; color: var(--text-muted); margin-top: 4px; }

    .action-card {
      background: #090d16;
      border: 1px solid var(--card-border);
      border-radius: 6px;
      padding: 10px;
      margin-bottom: 10px;
    }
    .why-now-box {
      background: rgba(56, 189, 248, 0.08);
      border-left: 3px solid var(--primary);
      padding: 6px 8px;
      font-size: 0.75rem;
      color: #bae6fd;
      margin-top: 6px;
      border-radius: 0 4px 4px 0;
    }

    pre.code-view {
      background: #090d16;
      padding: 10px;
      border-radius: 6px;
      font-family: monospace;
      font-size: 0.75rem;
      color: #e2e8f0;
      white-space: pre-wrap;
      max-height: 220px;
      overflow-y: auto;
    }
  </style>
</head>
<body>

  <header>
    <h1>
      CR-LDT V4.1 Playground & Local AI Hub
      <span class="badge">V4.1 & V5 PoC</span>
    </h1>
    <div class="header-links">
      <a href="/docs" target="_blank">Swagger API</a>
      <a href="/health" target="_blank">Health & VRAM</a>
    </div>
  </header>

  <!-- View Switcher Tabs -->
  <div class="tab-bar">
    <button id="tabBtnV5" class="tab-btn active" onclick="switchView('v5')">V5: Local AI Hub World Timeline</button>
    <button id="tabBtnV4" class="tab-btn" onclick="switchView('v4')">V4.1: Static Natural Language Deduction</button>
  </div>

  <!-- ================================================================= -->
  <!-- V5 LOCAL AI HUB TIMELINE VIEW                                     -->
  <!-- ================================================================= -->
  <div id="viewV5">
    <div class="card" style="margin-bottom: 16px;">
      <div class="card-title">
        <span>Local AI Hub Playback & Controls</span>
        <span id="worldClockDisplay" class="source-badge">Clock: 2026-10-01T09:00:00</span>
      </div>
      <div style="display: flex; gap: 12px; align-items: center; flex-wrap: wrap;">
        <div style="flex: 2; min-width: 260px;">
          <label style="font-size: 0.75rem; color: var(--text-muted); display: block; margin-bottom: 3px;">Select Benchmark Scenario</label>
          <select id="scenarioSelect" onchange="onScenarioSelectChange()">
            <option value="A">Scenario A: Waste Collection Reminder (Calendar + Pref + System)</option>
            <option value="B">Scenario B: Appointment Conflict (Calendar Wed vs Email Thu)</option>
            <option value="C">Scenario C: Device Safety & Contradiction (Smart Lock Battery)</option>
            <option value="D">Scenario D: Local AI Hub Technical Incident (Subsystem Precision)</option>
            <option value="E">Scenario E: Calendar + Todo + Preference (Appt Prep)</option>
            <option value="F">Scenario F: Missing Information (Package + UNKNOWN Absence)</option>
            <option value="G">Scenario G: Conflicting Sensor Sources (Sensor A vs B)</option>
            <option value="H">Scenario H: Irrelevant Information (Distractor Robustness)</option>
          </select>
        </div>
        <div style="display: flex; gap: 8px; align-items: flex-end; padding-top: 14px;">
          <button class="btn-primary" onclick="runSelectedScenario()">▶ Run Full Scenario</button>
          <button class="btn-secondary" onclick="stepSelectedScenario()">⏭ Step Next Event</button>
          <button class="btn-secondary" onclick="resetWorld()">↺ Reset World</button>
        </div>
      </div>
      <div id="scenarioDescription" style="font-size: 0.8rem; color: var(--text-muted); margin-top: 4px;">
        Loading scenario details...
      </div>
    </div>

    <!-- 3-Column Emergent World Model -->
    <div class="grid-3">
      <!-- Col 1: Incremental Timeline -->
      <div class="card">
        <div class="card-title">
          <span>1. Arriving Event Timeline</span>
          <span id="eventCountBadge" class="source-badge">0 events</span>
        </div>
        <div id="timelineContainer" style="max-height: 520px; overflow-y: auto;">
          <div style="color: var(--text-muted); font-size: 0.8rem;">No events received yet. Click Run Scenario or Step Next Event.</div>
        </div>
      </div>

      <!-- Col 2: Active World Beliefs -->
      <div class="card">
        <div class="card-title">
          <span>2. Persistent World Beliefs</span>
          <span id="beliefCountBadge" class="source-badge">0 beliefs</span>
        </div>
        <div id="beliefsContainer" style="max-height: 520px; overflow-y: auto;">
          <div style="color: var(--text-muted); font-size: 0.8rem;">World model is empty.</div>
        </div>
      </div>

      <!-- Col 3: Action Candidates & WHY NOW? -->
      <div class="card">
        <div class="card-title">
          <span>3. Proactive Action Candidates</span>
          <span id="actionCountBadge" class="source-badge">0 actions</span>
        </div>
        <div id="actionsContainer" style="max-height: 520px; overflow-y: auto;">
          <div style="color: var(--text-muted); font-size: 0.8rem;">No actions triggered. Conditions have not yet been satisfied.</div>
        </div>
      </div>
    </div>
  </div>

  <!-- ================================================================= -->
  <!-- V4.1 STATIC DEDUCTION VIEW                                        -->
  <!-- ================================================================= -->
  <div id="viewV4" style="display: none;">
    <div class="grid">
      <div class="card">
        <div class="card-title">
          <span>Natural Language Input Statements</span>
          <span class="source-badge">Compiler V4</span>
        </div>
        <textarea id="v4Text" rows="6" placeholder="Enter natural language premises or rules..."></textarea>
        <div class="btn-row">
          <button class="btn-primary" onclick="solveV4()">Run End-to-End Solve</button>
          <button class="btn-secondary" onclick="loadV4Preset('signed')">Load Signed Preset</button>
          <button class="btn-secondary" onclick="loadV4Preset('conflict')">Load Conflict Preset</button>
        </div>
      </div>

      <div class="card">
        <div class="card-title">
          <span>CR-LDT V4.1 Derived Beliefs</span>
          <span id="v4ConvergenceBadge" class="b-state-badge state-UNKNOWN">Awaiting Execution</span>
        </div>
        <div id="v4BeliefCards" style="max-height: 240px; overflow-y: auto;">
          <div style="color: var(--text-muted); font-size: 0.8rem;">Run solve to inspect beliefs.</div>
        </div>
      </div>
    </div>

    <div class="card" style="margin-top: 16px;">
      <div class="card-title">Backward Proof Trees & Provenance</div>
      <pre id="v4ProofBox" class="code-view">Awaiting execution...</pre>
    </div>
  </div>

  <script>
    let currentStepIndex = 0;
    let scenariosData = {};

    function switchView(tab) {
      if (tab === 'v5') {
        document.getElementById('viewV5').style.display = 'block';
        document.getElementById('viewV4').style.display = 'none';
        document.getElementById('tabBtnV5').classList.add('active');
        document.getElementById('tabBtnV4').classList.remove('active');
      } else {
        document.getElementById('viewV5').style.display = 'none';
        document.getElementById('viewV4').style.display = 'block';
        document.getElementById('tabBtnV5').classList.remove('active');
        document.getElementById('tabBtnV4').classList.add('active');
      }
    }

    async function loadScenariosMetadata() {
      try {
        const resp = await fetch('/world/scenarios');
        const list = await resp.json();
        list.forEach(s => { scenariosData[s.id] = s; });
        onScenarioSelectChange();
      } catch (err) {
        console.error("Failed loading scenarios:", err);
      }
    }

    function onScenarioSelectChange() {
      const sId = document.getElementById('scenarioSelect').value;
      const s = scenariosData[sId];
      if (s) {
        document.getElementById('scenarioDescription').innerHTML =
          `<strong>${s.name}</strong> (${s.total_events} events): ${s.description}<br>` +
          `<span style="color: var(--primary);">Value: ${s.crl_dt_added_value}</span>`;
      }
      currentStepIndex = 0;
    }

    async function runSelectedScenario() {
      const sId = document.getElementById('scenarioSelect').value;
      try {
        const resp = await fetch(`/world/scenarios/${sId}/run`, { method: 'POST' });
        const data = await resp.json();
        renderWorldState(data);
      } catch (err) {
        alert("Run error: " + err);
      }
    }

    async function stepSelectedScenario() {
      const sId = document.getElementById('scenarioSelect').value;
      try {
        const resp = await fetch(`/world/scenarios/${sId}/step?step=${currentStepIndex}`, { method: 'POST' });
        if (!resp.ok) {
          const err = await resp.json();
          alert("Step completed or error: " + (err.detail || resp.statusText));
          return;
        }
        currentStepIndex++;
        // Fetch full updated world snapshot
        const wResp = await fetch('/world');
        const wData = await wResp.json();
        renderWorldSnapshot(wData);
      } catch (err) {
        alert("Step error: " + err);
      }
    }

    async function resetWorld() {
      currentStepIndex = 0;
      await fetch('/world/reset', { method: 'POST' });
      const wResp = await fetch('/world');
      const wData = await wResp.json();
      renderWorldSnapshot(wData);
    }

    function renderWorldState(scenarioResp) {
      document.getElementById('worldClockDisplay').innerText = `Clock: ${scenarioResp.clock}`;
      document.getElementById('eventCountBadge').innerText = `${scenarioResp.total_events} events`;
      
      // Render Timeline
      const tContainer = document.getElementById('timelineContainer');
      tContainer.innerHTML = '';
      scenarioResp.timeline.forEach(delta => {
        let deltaBadges = '';
        if (delta.new_beliefs.length > 0) {
          deltaBadges += `<span class="badge" style="background: #065f46;">+${delta.new_beliefs.length} beliefs</span> `;
        }
        if (delta.changed_beliefs.length > 0) {
          deltaBadges += `<span class="badge" style="background: #92400e;">${delta.changed_beliefs.length} changed</span> `;
        }
        if (delta.new_action_candidates.length > 0) {
          deltaBadges += `<span class="badge" style="background: #1e40af;">+${delta.new_action_candidates.length} ACTION</span> `;
        }

        tContainer.innerHTML += `
          <div class="timeline-item">
            <div class="timeline-header">
              <span><strong>#${delta.event_id}</strong> &bull; ${delta.timestamp}</span>
              <span class="source-badge">${delta.source}</span>
            </div>
            <div class="timeline-text">${delta.text}</div>
            <div style="margin-top: 4px;">${deltaBadges}</div>
          </div>`;
      });

      // Render Beliefs
      renderBeliefsDict(scenarioResp.final_beliefs);

      // Render Actions
      renderActionsList(scenarioResp.action_candidates);
    }

    function renderWorldSnapshot(w) {
      document.getElementById('worldClockDisplay').innerText = `Clock: ${w.clock}`;
      document.getElementById('eventCountBadge').innerText = `${w.total_events} events`;

      // Render Events
      const tContainer = document.getElementById('timelineContainer');
      tContainer.innerHTML = '';
      if (w.observations.length === 0) {
        tContainer.innerHTML = '<div style="color: var(--text-muted); font-size: 0.8rem;">World model is empty.</div>';
      } else {
        w.observations.forEach(o => {
          tContainer.innerHTML += `
            <div class="timeline-item">
              <div class="timeline-header">
                <span><strong>#${o.id}</strong> &bull; ${o.timestamp}</span>
                <span class="source-badge">${o.source}</span>
              </div>
              <div class="timeline-text">${o.text}</div>
              <div style="margin-top: 4px;">
                <span class="b-state-badge state-${o.state}">${o.entity} = ${o.state}</span>
                ${o.is_active ? '' : '<span class="badge" style="background: #475569;">SUPERSEDED</span>'}
              </div>
            </div>`;
        });
      }

      // Render Beliefs
      renderBeliefsDict(w.beliefs);

      // Render Actions
      renderActionsList(w.action_candidates);
    }

    function renderBeliefsDict(beliefsObj) {
      const bContainer = document.getElementById('beliefsContainer');
      bContainer.innerHTML = '';
      const keys = Object.keys(beliefsObj);
      document.getElementById('beliefCountBadge').innerText = `${keys.length} beliefs`;

      if (keys.length === 0) {
        bContainer.innerHTML = '<div style="color: var(--text-muted); font-size: 0.8rem;">No beliefs recorded.</div>';
        return;
      }

      keys.forEach(k => {
        const item = beliefsObj[k];
        const state = typeof item === 'string' ? item : item.state;
        const proof = typeof item === 'object' && item.proof_summary ? item.proof_summary : '';

        bContainer.innerHTML += `
          <div class="belief-card">
            <div style="display: flex; justify-content: space-between; align-items: center;">
              <span class="b-name">${k}</span>
              <span class="b-state-badge state-${state}">${state}</span>
            </div>
            ${proof ? `<div class="b-proof">${proof}</div>` : ''}
          </div>`;
      });
    }

    function renderActionsList(actions) {
      const aContainer = document.getElementById('actionsContainer');
      aContainer.innerHTML = '';
      document.getElementById('actionCountBadge').innerText = `${actions.length} actions`;

      if (!actions || actions.length === 0) {
        aContainer.innerHTML = '<div style="color: var(--text-muted); font-size: 0.8rem;">No proactive actions triggered.</div>';
        return;
      }

      actions.forEach(a => {
        aContainer.innerHTML += `
          <div class="action-card">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px;">
              <strong style="color: var(--primary); font-size: 0.85rem;">${a.action_type}: ${a.subject}</strong>
              <span class="b-state-badge policy-${a.decision}">${a.decision}</span>
            </div>
            <div style="font-size: 0.78rem; color: #cbd5e1;">${a.reason}</div>
            <div class="why-now-box">
              <strong>WHY NOW?</strong> ${a.why_now}
            </div>
            <div style="font-size: 0.7rem; color: var(--text-muted); margin-top: 4px;">
              Proof: ${a.proof_summary}
            </div>
          </div>`;
      });
    }

    async function solveV4() {
      const text = document.getElementById('v4Text').value;
      try {
        const resp = await fetch("/solve", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text: text, steps: 8 })
        });
        const data = await resp.json();
        
        const badge = document.getElementById("v4ConvergenceBadge");
        badge.innerText = `Converged (${data.iterations} iters)`;
        badge.className = "b-state-badge state-TRUE";

        const container = document.getElementById("v4BeliefCards");
        container.innerHTML = "";
        data.beliefs.forEach(b => {
          container.innerHTML += `
            <div class="belief-card">
              <div style="display: flex; justify-content: space-between;">
                <span class="b-name">${b.entity}</span>
                <span class="b-state-badge state-${b.state}">${b.state}</span>
              </div>
            </div>`;
        });

        document.getElementById("v4ProofBox").innerText =
          data.proofs.map(p => p.explanation).join("\\n\\n------------------------\\n\\n");
      } catch (err) {
        alert("Solve error: " + err);
      }
    }

    function loadV4Preset(type) {
      if (type === 'signed') {
        document.getElementById('v4Text').value =
          "The coolant pump is not running.\\nIf the coolant pump is not running, coolant does not circulate.\\nIf coolant does not circulate, reactor temperature rises.";
      } else {
        document.getElementById('v4Text').value =
          "Sensor A reports coolant pump is running.\\nSensor B reports coolant pump is not running.";
      }
    }

    // Initialize on page load
    loadScenariosMetadata();
  </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse, tags=["Dashboard"], include_in_schema=False)
@app.get("/playground", response_class=HTMLResponse, tags=["Dashboard"], include_in_schema=False)
def serve_playground_dashboard():
    """Serves the interactive graphical playground dashboard."""
    return HTMLResponse(content=HTML_UI)


# Mount ACRE Core & Lab Endpoints
from src.acre.api.routes import router as acre_router
from src.acre.ui.dashboard import ACRE_HTML_UI, ACRE_LEARNING_HTML_UI

app.include_router(acre_router)

# Developer-facing ACRE product API. It is intentionally mounted separately
# from the DRIG/research routes and delegates all decisions to one service.
from src.acre.api.public_decision_routes import router as public_decision_router
from src.acre.ui.public_api_playground import PUBLIC_API_PLAYGROUND_HTML

app.include_router(public_decision_router)

# ACRE Adaptive Intelligence Lab: local discovery, retrieval and learning.
from src.acre.api.adaptive_lab_routes import router as adaptive_lab_router

app.include_router(adaptive_lab_router)

# Read-only surface for preserved browser/computer-use experiments.
from src.acre.api.browser_lab_routes import router as browser_lab_router

app.include_router(browser_lab_router)

# Provider-neutral capability decomposition and control allocation.
from src.acre.api.capability_routes import router as capability_router

app.include_router(capability_router)

# Coherent high-level run lifecycle, BYO/managed execution, trace and SSE.
# Mounted before the legacy low-level action routes so the v0.1 platform
# owns the canonical /v1/actions surface while preserving the legacy module.
from src.acre.api.developer_platform_routes import router as developer_platform_router

app.include_router(developer_platform_router)

# Explicit execution lifecycle: prepare, execute, observe, verify and repair.
from src.acre.api.verified_action_routes import router as verified_action_router, lab_router as verified_action_lab_router

app.include_router(verified_action_router)
app.include_router(verified_action_lab_router)

# Repository-controlled native Windows runtime. This surface never delegates
# desktop operation to the Codex/ChatGPT Computer Use product.
from src.acre.api.native_computer_routes import router as native_computer_router, lab_router as native_computer_lab_router

app.include_router(native_computer_router)
app.include_router(native_computer_lab_router)


@app.get("/acre/api-playground", response_class=HTMLResponse, tags=["ACRE Public Decision API"], include_in_schema=False)
def serve_public_api_playground():
    return HTMLResponse(PUBLIC_API_PLAYGROUND_HTML)

# Separate API Use-Case Lab: ten domain adapters plus an interactive dashboard.
from src.acre.api.use_case_routes import router as use_case_lab_router

app.include_router(use_case_lab_router)

# Mount the separate ACRE Systems Lab research surface.
from src.acre.api.systems_lab_routes import router as systems_lab_router

app.include_router(systems_lab_router)

# Mount the separate external benchmark/research lab.
from src.acre.api.external_research_routes import router as external_research_router

app.include_router(external_research_router)

# Mount the separate ACRE Discovery & Perception research track.
from src.acre.api.discovery_lab_routes import router as discovery_lab_router

app.include_router(discovery_lab_router)


@app.get("/acre", response_class=HTMLResponse, tags=["ACRE Lab"], include_in_schema=False)
@app.get("/acre-lab", response_class=HTMLResponse, tags=["ACRE Lab"], include_in_schema=False)
def serve_acre_lab_dashboard():
    """Serves the ACRE Lab active epistemic discovery research dashboard."""
    return HTMLResponse(content=ACRE_HTML_UI)


@app.get("/acre/learning", response_class=HTMLResponse, tags=["ACRE Lab"], include_in_schema=False)
def serve_acre_learning_dashboard():
    """Serves the ACRE Pre-Minecraft Learning and Skill Acquisition Hub."""
    return HTMLResponse(content=ACRE_LEARNING_HTML_UI)


# Mount ACRE Live Benchmark Arena Endpoints & UI
from src.acre.arena.routes import router as arena_router
from src.acre.ui.dashboard import ACRE_ARENA_HTML_UI

app.include_router(arena_router)


@app.get("/acre/arena", response_class=HTMLResponse, tags=["ACRE Arena"], include_in_schema=False)
def serve_acre_arena_dashboard():
    """Serves the interactive ACRE Live Benchmark Arena dashboard."""
    return HTMLResponse(content=ACRE_ARENA_HTML_UI)


# Mount ACRE-RW Real-World Software Investigator UI
from src.acre.ui.investigator_dashboard import ACRE_INVESTIGATOR_HTML_UI

@app.get("/acre/investigator", response_class=HTMLResponse, tags=["ACRE-RW Real-World"], include_in_schema=False)
def serve_acre_investigator_dashboard():
    """Serves the interactive ACRE-RW Real-World Software Investigator dashboard."""
    return HTMLResponse(content=ACRE_INVESTIGATOR_HTML_UI)


# Mount ACRE-RW v0.2 External Validation Dashboard UI
from src.acre.ui.validation_dashboard import ACRE_VALIDATION_HTML_UI

@app.get("/acre/validation", response_class=HTMLResponse, tags=["ACRE-RW External Validation"], include_in_schema=False)
def serve_acre_validation_dashboard():
    """Serves the interactive ACRE-RW v0.2 External Validation and Generalization dashboard."""
    return HTMLResponse(content=ACRE_VALIDATION_HTML_UI)


# Mount ACRE-RW v0.3 Adaptive Routing & Pareto Dashboard UI
from src.acre.ui.adaptive_dashboard import ACRE_ADAPTIVE_HTML_UI

@app.get("/acre/adaptive", response_class=HTMLResponse, tags=["ACRE-RW Adaptive Routing"], include_in_schema=False)
@app.get("/acre/routing", response_class=HTMLResponse, tags=["ACRE-RW Adaptive Routing"], include_in_schema=False)
def serve_acre_adaptive_dashboard():
    """Serves the interactive ACRE-RW v0.3 Adaptive Investigation Routing & Pareto Frontier dashboard."""
    return HTMLResponse(content=ACRE_ADAPTIVE_HTML_UI)


# Mount ACRE Benchmark Lab Generic Environment Framework & Portal
from src.acre.benchmarks.api.routes import router as benchmark_router
from src.acre.benchmarks.ui.portal import ACRE_BENCHMARK_LAB_HTML_UI
from src.acre.benchmarks.ui.parity_dashboard import ACRE_PARITY_HTML_UI
from src.acre.benchmarks.ui.mineflayer_dashboard import ACRE_MINEFLAYER_HTML_UI

app.include_router(benchmark_router)

@app.get("/acre/benchmarks/mineflayer", response_class=HTMLResponse, tags=["ACRE Benchmark Lab"], include_in_schema=False)
def serve_acre_mineflayer_dashboard():
    """Serves the interactive ACRE-MF v0.1 Mineflayer Cross-Domain Scientific Benchmark dashboard."""
    return HTMLResponse(content=ACRE_MINEFLAYER_HTML_UI)

@app.get("/acre/benchmarks/parity", response_class=HTMLResponse, tags=["ACRE Benchmark Lab"], include_in_schema=False)
def serve_acre_parity_dashboard():
    """Serves the interactive ACRE Benchmark Parity, Certification & Metric Consistency dashboard."""
    return HTMLResponse(content=ACRE_PARITY_HTML_UI)

@app.get("/acre/benchmarks", response_class=HTMLResponse, tags=["ACRE Benchmark Lab"], include_in_schema=False)
@app.get("/acre/benchmarks/{benchmark_id}", response_class=HTMLResponse, tags=["ACRE Benchmark Lab"], include_in_schema=False)
@app.get("/acre/benchmark-lab", response_class=HTMLResponse, tags=["ACRE Benchmark Lab"], include_in_schema=False)
def serve_acre_benchmark_lab_portal(benchmark_id: Optional[str] = None):
    """Serves the interactive ACRE Benchmark Lab cross-domain evaluation portal."""
    return HTMLResponse(content=ACRE_BENCHMARK_LAB_HTML_UI)
