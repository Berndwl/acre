"""
ACRE Core: Generic Epistemic Primitives.
Shared representations for observations, hypotheses, beliefs, actions, evidence, and provenance.
"""

from __future__ import annotations
import time
from typing import Dict, List, Any, Optional, Set
from dataclasses import dataclass, field

from src.acre.core.statuses import EpistemicStatus, ProposalPriority, ProvenanceType, FailureClass


@dataclass
class ProvenanceRecord:
    """Detailed origin trace for a belief or hypothesis."""
    origin_type: ProvenanceType
    source_entity: str                      # Agent, sensor, or subsystem that produced it
    timestamp: float = field(default_factory=time.time)
    hop_count: int = 0                      # 0 for direct, 1+ for hearsay/relayed
    parent_records: List[str] = field(default_factory=list) # IDs of parent records
    reliability: str = "HIGH"               # HIGH, MEDIUM, LOW
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "origin_type": self.origin_type.value if hasattr(self.origin_type, "value") else str(self.origin_type),
            "source_entity": self.source_entity,
            "timestamp": self.timestamp,
            "hop_count": self.hop_count,
            "parent_records": self.parent_records,
            "reliability": self.reliability,
            "notes": self.notes,
        }


@dataclass
class Observation:
    """An empirical data point directly observed or received."""
    id: str
    variable: str                           # State variable or proposition observed
    value: Any                              # Observed state (bool, int, str)
    timestamp: float = field(default_factory=time.time)
    source: str = "environment"
    cost: int = 1
    provenance: Optional[ProvenanceRecord] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "variable": self.variable,
            "value": self.value,
            "timestamp": self.timestamp,
            "source": self.source,
            "cost": self.cost,
            "provenance": self.provenance.to_dict() if self.provenance else None,
        }


@dataclass
class Hypothesis:
    """Candidate explanation or structural relation that may explain observations."""
    id: str
    description: str
    subject: str                            # Antecedent / Source entity
    target: str                             # Consequent / Target entity
    relation_type: str = "activates"        # activates, inhibits, transitions, implies, causes
    status: EpistemicStatus = EpistemicStatus.HYPOTHESIZED
    proposal_priority: ProposalPriority = ProposalPriority.MEDIUM
    raw_score: float = 0.50                 # Model heuristic score (strictly decoupled from truth)
    empirical_support: int = 0              # Supporting observation counts
    empirical_counterexamples: int = 0      # Contradicting observation counts
    interventional_support: int = 0         # Supporting active intervention counts
    interventional_counterexamples: int = 0 # Contradicting active intervention counts
    rationale: str = ""
    provenance: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "description": self.description,
            "subject": self.subject,
            "target": self.target,
            "relation_type": self.relation_type,
            "status": self.status.value,
            "proposal_priority": self.proposal_priority.value,
            "raw_score": round(self.raw_score, 3),
            "empirical_support": self.empirical_support,
            "empirical_counterexamples": self.empirical_counterexamples,
            "interventional_support": self.interventional_support,
            "interventional_counterexamples": self.interventional_counterexamples,
            "rationale": self.rationale,
            "provenance": self.provenance,
            "metadata": self.metadata,
        }


@dataclass
class Belief:
    """Current epistemic status of an entity or proposition in 4-valued Belnap logic."""
    entity: str
    state: str = "UNKNOWN"                  # UNKNOWN, TRUE, FALSE, CONFLICT
    provenance: List[ProvenanceRecord] = field(default_factory=list)
    last_updated: float = field(default_factory=time.time)
    support_count: int = 0
    contradiction_count: int = 0
    inferred_by_rules: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "entity": self.entity,
            "state": self.state,
            "provenance": [p.to_dict() for p in self.provenance],
            "last_updated": self.last_updated,
            "support_count": self.support_count,
            "contradiction_count": self.contradiction_count,
            "inferred_by_rules": self.inferred_by_rules,
        }


@dataclass
class ActionCandidate:
    """Generic structured representation of a causal action candidate.
    
    Preserves operation-level epistemic identity so multiple operations on the
    same physical target remain independently representable, testable, and scoreable.
    """
    action_type: str
    target: str
    operation_id: str = "default"
    proposed_inputs: Dict[str, Any] = field(default_factory=dict)
    expected_effect: Dict[str, Any] = field(default_factory=dict)
    expected_effects: List[Dict[str, Any]] = field(default_factory=list)
    known_preconditions: Dict[str, Any] = field(default_factory=dict)
    parameters: Dict[str, Any] = field(default_factory=dict)
    cost: int = 1
    expected_voi: float = 0.0
    goal_relevance: float = 0.0
    decision_reason: str = ""
    rationale: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def candidate_id(self) -> str:
        """Stable epistemic identity string distinguishing operations on the same target."""
        if self.operation_id and self.operation_id != "default":
            return f"{self.action_type}:{self.target}:{self.operation_id}"
        return f"{self.action_type}:{self.target}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "action_type": self.action_type,
            "target": self.target,
            "operation_id": self.operation_id,
            "proposed_inputs": self.proposed_inputs,
            "expected_effect": self.expected_effect,
            "known_preconditions": self.known_preconditions,
            "parameters": self.parameters,
            "cost": self.cost,
            "expected_voi": round(self.expected_voi, 3),
            "goal_relevance": round(self.goal_relevance, 3),
            "decision_reason": self.decision_reason,
            "rationale": self.rationale,
            "metadata": self.metadata,
        }


@dataclass
class Action:
    """Something capable of producing new information in the world."""
    id: str
    action_type: str                        # observe, set_input, toggle, execute_transition, ask_npc, inspect_log, reset
    target: str                             # Target variable, component, or NPC
    parameters: Dict[str, Any] = field(default_factory=dict)
    cost: int = 1                           # Resource cost / risk
    expected_voi: float = 0.0               # Expected Value of Information
    entropy_reduction: float = 0.0          # Estimated reduction in hypothesis entropy
    rationale: str = ""
    distinguishes_hypotheses: List[str] = field(default_factory=list)
    operation_id: str = "default"
    proposed_inputs: Dict[str, Any] = field(default_factory=dict)
    expected_effect: Dict[str, Any] = field(default_factory=dict)
    known_preconditions: Dict[str, Any] = field(default_factory=dict)

    @property
    def candidate_id(self) -> str:
        """Stable epistemic identity string distinguishing operations on the same target."""
        op = self.parameters.get("recipe_id") or self.parameters.get("operation_id") or self.operation_id
        if op and op != "default":
            return f"{self.action_type}:{self.target}:{op}"
        return f"{self.action_type}:{self.target}"

    def to_dict(self) -> Dict[str, Any]:
        d = {
            "id": self.id,
            "action_type": self.action_type,
            "target": self.target,
            "parameters": self.parameters,
            "cost": self.cost,
            "expected_voi": round(self.expected_voi, 3),
            "entropy_reduction": round(self.entropy_reduction, 3),
            "rationale": self.rationale,
            "distinguishes_hypotheses": self.distinguishes_hypotheses,
        }
        if self.operation_id != "default":
            d["operation_id"] = self.operation_id
        if self.proposed_inputs:
            d["proposed_inputs"] = self.proposed_inputs
        if self.expected_effect:
            d["expected_effect"] = self.expected_effect
        if self.known_preconditions:
            d["known_preconditions"] = self.known_preconditions
        return d



@dataclass
class BranchOutcome:
    """Simplified counterfactual branch outcome for VOI visualization."""
    branch_name: str                        # e.g. "Outcome Y1 = 1"
    probability: float
    hypotheses_supported: List[str]
    hypotheses_rejected: List[str]
    resulting_uncertainty: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "branch_name": self.branch_name,
            "probability": round(self.probability, 2),
            "hypotheses_supported": self.hypotheses_supported,
            "hypotheses_rejected": self.hypotheses_rejected,
            "resulting_uncertainty": round(self.resulting_uncertainty, 3),
        }
