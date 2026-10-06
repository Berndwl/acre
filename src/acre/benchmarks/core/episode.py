"""
ACRE Benchmark Lab: Generic Benchmark Episode & Epistemic Inspector Models.
Records complete timeline events, epistemic state snapshots, metrics, and provenance.
"""

from __future__ import annotations
import uuid
import time
from enum import Enum
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field


class TimelineEventType(str, Enum):
    OBSERVATION = "OBSERVATION"
    HYPOTHESIS = "HYPOTHESIS"
    PREDICTION = "PREDICTION"
    ACTION = "ACTION"
    RESULT = "RESULT"
    BELIEF_UPDATE = "BELIEF_UPDATE"
    MODEL_MISMATCH = "MODEL_MISMATCH"
    UNKNOWN_UNKNOWN = "UNKNOWN_UNKNOWN"
    SKILL = "SKILL"
    ROUTING = "ROUTING"
    GOAL = "GOAL"


@dataclass
class TimelineEvent:
    """Inspectable event logged during an episode."""
    id: str = field(default_factory=lambda: f"evt_{uuid.uuid4().hex[:8]}")
    step: int = 0
    event_type: TimelineEventType = TimelineEventType.OBSERVATION
    title: str = ""
    description: str = ""
    payload: Dict[str, Any] = field(default_factory=dict)
    provenance: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "step": self.step,
            "event_type": self.event_type.value,
            "title": self.title,
            "description": self.description,
            "payload": self.payload,
            "provenance": self.provenance,
            "timestamp": self.timestamp,
        }


@dataclass
class EpistemicSnapshot:
    """Standardized snapshot of ACRE's internal epistemic state at a given step."""
    step: int = 0
    goal: str = ""
    what_i_know: List[str] = field(default_factory=list)
    what_i_suspect: List[str] = field(default_factory=list)
    what_i_do_not_know: List[str] = field(default_factory=list)
    conflicts: List[str] = field(default_factory=list)
    predictions: List[Dict[str, Any]] = field(default_factory=list)
    next_action: str = ""
    why_this_action: str = ""
    route: str = "BALANCED"  # FAST, MEDIUM, SLOW
    skills_used: List[str] = field(default_factory=list)
    model_mismatches: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "step": self.step,
            "goal": self.goal,
            "what_i_know": self.what_i_know,
            "what_i_suspect": self.what_i_suspect,
            "what_i_do_not_know": self.what_i_do_not_know,
            "conflicts": self.conflicts,
            "predictions": self.predictions,
            "next_action": self.next_action,
            "why_this_action": self.why_this_action,
            "route": self.route,
            "skills_used": self.skills_used,
            "model_mismatches": self.model_mismatches,
        }


@dataclass
class BenchmarkEpisode:
    """Canonical trace of an entire benchmark execution run."""
    episode_id: str = field(default_factory=lambda: f"ep_{uuid.uuid4().hex[:8]}")
    benchmark_id: str = ""
    environment_name: str = ""
    seed: int = 42
    mode: str = "SEMANTIC"
    agent_name: str = "Adaptive ACRE"
    goal: str = ""
    total_steps: int = 0
    success: bool = False
    score: float = 0.0
    timeline: List[TimelineEvent] = field(default_factory=list)
    epistemic_snapshots: List[EpistemicSnapshot] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    termination_reason: str = "GOAL_REACHED"
    failure_reason: Optional[str] = None
    decomposed_score: Optional[Dict[str, Any]] = None
    ground_truth_revealed: bool = False
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "episode_id": self.episode_id,
            "benchmark_id": self.benchmark_id,
            "environment_name": self.environment_name,
            "seed": self.seed,
            "mode": self.mode,
            "agent_name": self.agent_name,
            "goal": self.goal,
            "total_steps": self.total_steps,
            "success": self.success,
            "score": round(self.score, 4),
            "timeline_length": len(self.timeline),
            "epistemic_snapshots_count": len(self.epistemic_snapshots),
            "metrics": self.metrics,
            "termination_reason": self.termination_reason,
            "failure_reason": self.failure_reason,
            "decomposed_score": self.decomposed_score,
            "ground_truth_revealed": self.ground_truth_revealed,
            "created_at": self.created_at,
        }
