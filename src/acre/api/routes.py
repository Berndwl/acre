"""
ACRE REST API Routes: FastAPI endpoints for ACRE Lab.
Provides full programmatic control over generic epistemic sessions and the three demo environments.
"""

from __future__ import annotations
import uuid
from typing import Dict, List, Any, Optional
from fastapi import APIRouter, HTTPException, Query, Body
from pydantic import BaseModel, Field

from src.acre.core.session import AcreSession
from src.acre.core.types import Action
from src.acre.environments.unknown_machine.adapter import UnknownMachineAdapter
from src.acre.environments.unknown_machine.baselines import run_unknown_machine_competition
from src.acre.environments.software_explorer.adapter import SoftwareExplorerAdapter
from src.acre.environments.npc_world.adapter import NPCWorldAdapter

router = APIRouter(prefix="/api", tags=["ACRE Core & Environments"])

# In-memory session store
ACTIVE_SESSIONS: Dict[str, AcreSession] = {}


# --- Request Models ---
class CreateSessionRequest(BaseModel):
    environment_type: str = Field(..., description="unknown_machine, software, or npc_world")
    preset: Optional[str] = None
    seed: int = 42
    budget: int = 20
    character: Optional[str] = "Alice"


class ExecuteActionRequest(BaseModel):
    action_id: str
    action_type: str
    target: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    cost: int = 1


# --- Generic Session Endpoints ---
@router.post("/sessions")
def create_session(req: CreateSessionRequest) -> Dict[str, Any]:
    """Creates a new active ACRE discovery session."""
    session_id = f"acre_{uuid.uuid4().hex[:8]}"

    if req.environment_type == "unknown_machine":
        preset = req.preset or "Hidden Inhibitor"
        adapter = UnknownMachineAdapter(preset_name=preset, seed=req.seed)
    elif req.environment_type == "software":
        preset = req.preset or "Authentication"
        adapter = SoftwareExplorerAdapter(preset_name=preset, seed=req.seed)
    elif req.environment_type == "npc_world":
        preset = req.preset or "Missing Package"
        adapter = NPCWorldAdapter(preset_name=preset, active_npc=req.character or "Alice", seed=req.seed)
    else:
        raise HTTPException(status_code=400, detail=f"Unknown environment type: {req.environment_type}")

    session = AcreSession(
        session_id=session_id,
        environment=adapter,
        budget_limit=req.budget,
        seed=req.seed,
    )
    ACTIVE_SESSIONS[session_id] = session

    return {
        "session_id": session_id,
        "environment": req.environment_type,
        "preset": req.preset,
        "budget": req.budget,
        "seed": req.seed,
        "initial_state": session.get_state(),
    }


def _get_session(session_id: str) -> AcreSession:
    if session_id not in ACTIVE_SESSIONS:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found.")
    return ACTIVE_SESSIONS[session_id]


@router.get("/sessions/{session_id}")
def get_session(session_id: str) -> Dict[str, Any]:
    """Retrieves current session state and overview."""
    session = _get_session(session_id)
    return session.get_state()


@router.post("/sessions/{session_id}/step")
def step_session(session_id: str) -> Dict[str, Any]:
    """Executes one autonomous discovery step using the top VOI action."""
    session = _get_session(session_id)
    res = session.step()
    return {
        "execution_result": res,
        "session_state": session.get_state(),
    }


@router.post("/sessions/{session_id}/action")
def execute_session_action(session_id: str, req: ExecuteActionRequest) -> Dict[str, Any]:
    """Executes a user-specified or recommended action in the session."""
    session = _get_session(session_id)
    act = Action(
        id=req.action_id,
        action_type=req.action_type,
        target=req.target,
        parameters=req.parameters,
        cost=req.cost,
    )
    res = session.execute_action(act)
    return {
        "execution_result": res,
        "session_state": session.get_state(),
    }


@router.get("/sessions/{session_id}/state")
def get_session_state(session_id: str) -> Dict[str, Any]:
    """Returns the full machine-readable session state."""
    session = _get_session(session_id)
    return session.get_state()


@router.get("/sessions/{session_id}/beliefs")
def get_session_beliefs(session_id: str) -> Dict[str, Any]:
    """Returns the current 4-valued Belnap epistemic state."""
    session = _get_session(session_id)
    return {"beliefs": {k: b.to_dict() for k, b in session.beliefs.items()}}


@router.get("/sessions/{session_id}/hypotheses")
def get_session_hypotheses(session_id: str) -> Dict[str, Any]:
    """Returns the ranked hypothesis ledger."""
    session = _get_session(session_id)
    return {"hypotheses": [h.to_dict() for h in session.hypotheses_ledger.values()]}


@router.get("/sessions/{session_id}/actions")
def get_session_actions(session_id: str) -> Dict[str, Any]:
    """Returns all available actions ranked by expected VOI."""
    session = _get_session(session_id)
    ranked, branches = session.evaluate_actions()
    return {
        "available_actions": [a.to_dict() for a in ranked],
        "branches": {k: [b.to_dict() for b in v] for k, v in branches.items()},
    }


@router.get("/sessions/{session_id}/recommendation")
def get_session_recommendation(session_id: str) -> Dict[str, Any]:
    """Returns top VOI action and Section 49 structured explanation."""
    session = _get_session(session_id)
    rec = session.next_best_action()
    exp = session.explain()
    return {
        "recommended_action": rec.to_dict() if rec else None,
        "explanation": exp.to_dict(),
    }


@router.get("/sessions/{session_id}/history")
def get_session_history(session_id: str) -> Dict[str, Any]:
    """Returns the chronological timeline of snapshots for replay."""
    session = _get_session(session_id)
    return {
        "timeline_snapshots": session.timeline_snapshots,
        "action_history": session.action_history,
    }


@router.post("/sessions/{session_id}/reset")
def reset_session(session_id: str) -> Dict[str, Any]:
    """Resets session to step 0."""
    session = _get_session(session_id)
    session.budget_spent = 0
    session.step_count = 0
    session.is_finished = False
    session.observations_ledger.clear()
    session.hypotheses_ledger.clear()
    session.action_history.clear()
    session.timeline_snapshots.clear()
    session.accepted_rules.clear()
    session.reasoner.reset()
    session._initialize()
    return session.get_state()


@router.get("/sessions/{session_id}/metrics")
def get_session_metrics(session_id: str) -> Dict[str, Any]:
    """Returns quantitative metrics for this session."""
    session = _get_session(session_id)
    return session.get_metrics()


# --- Environment Specific Endpoints ---

@router.post("/environments/unknown-machine")
def create_unknown_machine(
    preset: str = Query("Hidden Inhibitor"),
    seed: int = Query(42),
    budget: int = Query(20),
) -> Dict[str, Any]:
    """Instantly creates a dedicated Unknown Machine session."""
    req = CreateSessionRequest(
        environment_type="unknown_machine",
        preset=preset,
        seed=seed,
        budget=budget,
    )
    return create_session(req)


@router.post("/environments/unknown-machine/{session_id}/reveal")
def reveal_unknown_machine(session_id: str) -> Dict[str, Any]:
    """
    Reveal Mode: Compares discovered structure against hidden ground truth.
    Also scores predictions on unseen input configurations.
    """
    session = _get_session(session_id)
    if not isinstance(session.environment, UnknownMachineAdapter):
        raise HTTPException(status_code=400, detail="Session is not an Unknown Machine session.")

    adapter: UnknownMachineAdapter = session.environment
    discovered_rules_dicts = [
        {"consequent": r.consequent_entity, "antecedents": r.antecedents, "name": r.name}
        for r in session.accepted_rules
    ]
    comparison = adapter.compare_discovered_vs_true(discovered_rules_dicts)
    unseen_eval = adapter.evaluate_unseen_predictions(discovered_rules_dicts)

    return {
        "session_id": session_id,
        "comparison": comparison,
        "unseen_evaluation": unseen_eval,
    }


@router.post("/environments/unknown-machine/competition")
def competition_unknown_machine(
    preset: str = Query("Hidden Inhibitor"),
    budget: int = Query(15),
    seed: int = Query(42),
) -> Dict[str, Any]:
    """Runs competition mode: Human/ACRE vs Random vs Greedy vs Oracle."""
    return run_unknown_machine_competition(preset_name=preset, budget=budget, seed=seed)


@router.post("/environments/software")
def create_software_explorer(
    preset: str = Query("Authentication"),
    differential_mode: bool = Query(False),
    seed: int = Query(42),
    budget: int = Query(20),
) -> Dict[str, Any]:
    """Instantly creates a Software Explorer session."""
    req = CreateSessionRequest(
        environment_type="software",
        preset=preset,
        seed=seed,
        budget=budget,
    )
    return create_session(req)


@router.post("/environments/npc-world")
def create_npc_world(
    preset: str = Query("Missing Package"),
    character: str = Query("Alice"),
    seed: int = Query(42),
    budget: int = Query(20),
) -> Dict[str, Any]:
    """Instantly creates an Epistemic NPC World session."""
    req = CreateSessionRequest(
        environment_type="npc_world",
        preset=preset,
        seed=seed,
        budget=budget,
        character=character,
    )
    return create_session(req)


@router.post("/environments/npc-world/{session_id}/select-character")
def select_npc_character(session_id: str, character_name: str = Query(...)) -> Dict[str, Any]:
    """Switches the perspective to another NPC in the same session."""
    session = _get_session(session_id)
    if not isinstance(session.environment, NPCWorldAdapter):
        raise HTTPException(status_code=400, detail="Session is not an NPC World session.")
    session.environment.select_active_npc(character_name)
    # Refresh session observations with new active character's view
    session.observations_ledger = list(session.environment.initial_observations())
    session.update_beliefs()
    return session.get_state()


@router.get("/dashboard/overview")
def get_dashboard_overview() -> Dict[str, Any]:
    """Returns cross-demo summary metrics across all 3 environments."""
    um_sessions = [s for s in ACTIVE_SESSIONS.values() if s.environment.domain == "Unknown_Circuit_Mechanics"]
    sw_sessions = [s for s in ACTIVE_SESSIONS.values() if s.environment.domain == "Software_State_Machine"]
    npc_sessions = [s for s in ACTIVE_SESSIONS.values() if s.environment.domain == "Multi_Agent_Epistemics"]

    def avg(lst):
        return round(sum(lst) / max(1, len(lst)), 3)

    return {
        "total_active_sessions": len(ACTIVE_SESSIONS),
        "environments": {
            "unknown_machine": {
                "active_sessions": len(um_sessions),
                "avg_info_gain_per_cost": avg([s.cumulative_info_gain / max(1, s.budget_spent) for s in um_sessions]),
                "avg_rules_discovered": avg([len(s.accepted_rules) for s in um_sessions]),
            },
            "software_explorer": {
                "active_sessions": len(sw_sessions),
                "avg_info_gain_per_cost": avg([s.cumulative_info_gain / max(1, s.budget_spent) for s in sw_sessions]),
                "avg_rules_discovered": avg([len(s.accepted_rules) for s in sw_sessions]),
            },
            "npc_world": {
                "active_sessions": len(npc_sessions),
                "avg_conflicts_detected": avg([s.conflicts_detected_count for s in npc_sessions]),
                "avg_actions_taken": avg([s.step_count for s in npc_sessions]),
            },
        },
    }
