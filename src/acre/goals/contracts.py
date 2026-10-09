from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

from src.acre.v2.contracts import Evidence, GoalRequirement, Hypothesis, PlanNode, TraceItem, new_id, utcnow


GOAL_STATUSES = {
    "CREATED", "ACTIVE", "WAITING_FOR_EVENT", "WAITING_FOR_USER",
    "WAITING_FOR_AUTHORIZATION", "PAUSED", "SATISFIED", "BLOCKED",
    "FAILED", "CANCELLED",
}
GOAL_TERMINAL = {"SATISFIED", "FAILED", "CANCELLED"}


@dataclass
class Goal:
    id: str
    workspace_id: str
    objective: str
    kind: str
    execution_mode: str
    semantic_policy: str
    capabilities: List[str]
    capability_mode: str
    capability_groups: List[str]
    capability_policy: Dict[str, Any]
    policies: Dict[str, Any]
    budgets: Dict[str, Any]
    context: Dict[str, Any]
    status: str = "CREATED"
    revision: int = 1
    state: Dict[str, Any] = field(default_factory=dict)
    requirements: List[GoalRequirement] = field(default_factory=list)
    plan: List[PlanNode] = field(default_factory=list)
    evidence: List[Evidence] = field(default_factory=list)
    hypotheses: List[Hypothesis] = field(default_factory=list)
    knowledge_refs: List[str] = field(default_factory=list)
    skill_refs: List[str] = field(default_factory=list)
    child_run_ids: List[str] = field(default_factory=list)
    active_run_id: Optional[str] = None
    budget_ledger: Dict[str, Any] = field(default_factory=lambda: {"child_runs": 0, "events_received": 0, "events_ignored": 0, "verified_child_runs": 0, "failed_child_runs": 0})
    cross_run_progress: Dict[str, Any] = field(default_factory=lambda: {"last_failure_signature": None, "no_progress_run_count": 0})
    trace: List[TraceItem] = field(default_factory=list)
    created_at: str = field(default_factory=utcnow)
    updated_at: str = field(default_factory=utcnow)

    def public(self) -> Dict[str, Any]:
        required = [item for item in self.requirements if not item.optional and item.status != "NOT_APPLICABLE"]
        return {
            "goal_id": self.id, "workspace_id": self.workspace_id,
            "objective": self.objective, "kind": self.kind, "status": self.status,
            "revision": self.revision, "active_run_id": self.active_run_id,
            "metrics": self.budget_ledger,
            "frontier_progress": {"satisfied": sum(item.status == "SATISFIED" for item in required), "total": len(required)},
            "waiting_reason": self.status if self.status.startswith("WAITING_") else None,
            "completion_summary": "All mandatory requirements are satisfied." if self.status == "SATISFIED" else None,
            "created_at": self.created_at, "updated_at": self.updated_at,
            "links": {name: f"/v1/goals/{self.id}/{name}" for name in
                      ("state", "frontier", "plan", "evidence", "hypotheses", "knowledge", "skills", "runs", "trace", "events")},
        }

    def to_dict(self) -> Dict[str, Any]:
        value = asdict(self)
        return value


def new_goal_id() -> str:
    return new_id("goal")
