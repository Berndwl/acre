"""
ACRE Live Benchmark Arena: REST API Endpoints.
Provides session creation, single-step execution, reset with knowledge preservation,
deterministic replay, human challenge actions, and developer mode queries.
"""

from __future__ import annotations
import uuid
from typing import Dict, List, Any, Optional
from fastapi import APIRouter, HTTPException, Query, Body
from pydantic import BaseModel, Field

from src.acre.arena.session import ArenaSession

router = APIRouter(prefix="/api/arena", tags=["ACRE Live Arena"])

ARENA_SESSIONS: Dict[str, ArenaSession] = {}


class CreateArenaSessionRequest(BaseModel):
    env_type: str = Field("procedural", description="procedural, mastermind, battleship, minesweeper, hidden_constraint")
    agent_type: str = Field("qwen_acre_skills", description="qwen_acre_skills, qwen_only, acre_only, qwen_acre_fresh, qwen_acre_persistent, oracle, random, qwen_simple_memory")
    compare_agent_type: Optional[str] = Field(None, description="Optional agent for side-by-side comparison")
    seed: int = Field(42, description="Random seed for environment")
    episode: int = Field(1, description="Starting episode number")
    persistent_memory: bool = Field(False, description="Whether memory persists across episode resets")
    world_change_at_ep: Optional[int] = Field(31, description="Episode at which world shifts (for procedural world)")
    preset: Optional[str] = Field(None, description="Preset configuration name")


class ResetSessionRequest(BaseModel):
    keep_knowledge: bool = Field(False, description="If True, keeps PersistentWorldModel and SkillStore intact")


class HumanActionRequest(BaseModel):
    action_type: str = Field(..., description="Action primitive, e.g. gather, move_to, guess, probe")
    target: str = Field("none", description="Target location, cell, or entity")
    parameters: Dict[str, Any] = Field(default_factory=dict)
    cost: int = Field(1)


@router.post("/sessions")
def create_session(req: CreateArenaSessionRequest) -> Dict[str, Any]:
    """Creates a new interactive Arena session."""
    session_id = f"arena_{uuid.uuid4().hex[:8]}"
    session = ArenaSession(
        session_id=session_id,
        env_type=req.env_type,
        agent_type=req.agent_type,
        compare_agent_type=req.compare_agent_type,
        seed=req.seed,
        episode=req.episode,
        persistent_memory=req.persistent_memory,
        world_change_at_ep=req.world_change_at_ep,
        preset=req.preset,
    )
    ARENA_SESSIONS[session_id] = session
    return session.get_state()


@router.get("/sessions/{session_id}")
def get_session_state(
    session_id: str,
    developer_mode: bool = Query(False),
    reveal_oracle: bool = Query(False),
) -> Dict[str, Any]:
    """Returns the current state of an Arena session."""
    session = ARENA_SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Arena session not found")
    return session.get_state(developer_mode=developer_mode, reveal_oracle=reveal_oracle)


@router.post("/sessions/{session_id}/step")
def step_session(session_id: str) -> Dict[str, Any]:
    """Advances the session by exactly one agent step."""
    session = ARENA_SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Arena session not found")
    return session.step()


@router.post("/sessions/{session_id}/reset")
def reset_session(session_id: str, req: ResetSessionRequest = Body(...)) -> Dict[str, Any]:
    """Resets the environment. If keep_knowledge is True, retains PersistentWorldModel & SkillStore."""
    session = ARENA_SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Arena session not found")
    session.reset_episode(keep_knowledge=req.keep_knowledge)
    return session.get_state()


@router.post("/sessions/{session_id}/replay")
def replay_session(session_id: str) -> Dict[str, Any]:
    """Restarts the session for deterministic replay of the recorded run."""
    session = ARENA_SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Arena session not found")
    session.replay()
    return session.get_state()


@router.post("/sessions/{session_id}/human_action")
def execute_human_action(session_id: str, req: HumanActionRequest) -> Dict[str, Any]:
    """Allows a human user to intervene and execute an action directly."""
    session = ARENA_SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Arena session not found")
    return session.execute_human_action(req.dict())


@router.get("/presets")
def list_presets() -> List[Dict[str, Any]]:
    """Lists available curated arena demonstration presets."""
    return [
        {
            "id": "discover_mechanic",
            "name": "Discover a Mechanic",
            "env_type": "procedural",
            "agent_type": "qwen_acre_skills",
            "seed": 42,
            "description": "Short procedural-world scenario demonstrating novel object discovery and hypothesis verification.",
        },
        {
            "id": "learn_skill",
            "name": "Learn a Reusable Skill",
            "env_type": "procedural",
            "agent_type": "qwen_acre_skills",
            "seed": 42,
            "description": "Repeated opportunities to promote a procedure from CANDIDATE to REUSABLE.",
        },
        {
            "id": "zero_qwen_replay",
            "name": "Zero-Qwen Replay",
            "env_type": "procedural",
            "agent_type": "qwen_acre_skills",
            "persistent_memory": True,
            "seed": 42,
            "description": "Runs in a familiar world where previously validated skills solve the task with 0 LLM calls.",
        },
        {
            "id": "world_changed",
            "name": "World Changed (Self-Healing)",
            "env_type": "procedural",
            "agent_type": "qwen_acre_skills",
            "seed": 42,
            "episode": 31,
            "world_change_at_ep": 31,
            "description": "Demonstrates unexpected recipe failure, MODEL_MISMATCH detection, skill invalidation, and Qwen self-healing.",
        },
        {
            "id": "risk_vs_info",
            "name": "Risk vs Information (Minesweeper)",
            "env_type": "minesweeper",
            "agent_type": "qwen_acre_skills",
            "seed": 42,
            "description": "Demonstrates risk-adjusted VOI avoiding high-risk tiles with high explosion probability.",
        },
        {
            "id": "information_gain",
            "name": "Information Gain (Mastermind)",
            "env_type": "mastermind",
            "agent_type": "qwen_acre_skills",
            "seed": 42,
            "description": "Demonstrates exponential candidate elimination (1,296 -> 217 -> 31 -> 4).",
        },
        {
            "id": "agent_comparison",
            "name": "Agent Comparison (Qwen-Only vs ACRE)",
            "env_type": "procedural",
            "agent_type": "qwen_acre_skills",
            "compare_agent_type": "qwen_only",
            "seed": 42,
            "description": "Side-by-side execution on identical seed showing decision divergence and LLM call reduction.",
        },
    ]
