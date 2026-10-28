"""ACRE Adapters: Clarification (PC-DAG-ActiveSense) - Domain & Governance Contracts.

Defines data contracts and algebraic structures for:
- Conditioned Credal Factor Graphs with Context-Specific Independence (CSI) & Vacuum Simplex Gating
- Conformal Prediction Set Shrinkage (Log-Det Ellipsoid Volume & Discrete Version-Space Cover)
- Dual Knapsack Lagrangian Budget Pacing & Hick-Hyman Cognitive Effort Scaling
- 4-Valued Paraconsistent Belnap-Dunn Bilattice State Transitions, Refusal Handling (N),
  and Credal Convex-Hull Expansion under Sensor Conflict (B)
- Emission Gate Soundness & Maximal Certifiable Residue (MCR) Extraction.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple
import math

from src.acre.core.statuses import EpistemicStatus
from src.acre.adapters.visual.contracts import VisualPolicyAction
from src.acre.adapters.reconciliation.contracts import BelnapAtom


class SensingActionType(str, Enum):
    """Heterogeneous multimodal sensing modalities in PC-DAG-ActiveSense (Section 3.1)."""
    DOM_EXPAND = "DOM_EXPAND"        # ~150 ms latency, 0 human effort; unlocks subgraph V_c and spatial anchors
    IMAGE_CROP = "IMAGE_CROP"        # ~30 ms latency, 0 human effort; localized precision amplifier on anchored field
    HUMAN_CLARIFY = "HUMAN_CLARIFY"  # 5000-30000 ms latency, high cognitive effort scaled by Hick-Hyman law


class FieldDomainKind(str, Enum):
    """Domain geometry of a schema variable X_v (Section 2.1)."""
    DISCRETE = "DISCRETE"        # Finite candidate set Omega_v with modular version-space measure h_v(psi)
    CONTINUOUS = "CONTINUOUS"    # Vector/numerical domain R^{p_v} with Mahalanobis log-det shrinkage g_v(psi)


class EmissionNodeStatus(str, Enum):
    """Formal Emission Gate & Maximal Certifiable Residue (MCR) audit status (Section 4.2 & Phase 5)."""
    CERTIFIED_EMITTED = "CERTIFIED_EMITTED"                      # Passed Emission Gate & ancestor closure (in V_cert)
    BELNAP_CONFLICT_BLOCKED = "BELNAP_CONFLICT_BLOCKED"          # Blocked: unresolved Belnap conflict C_v(psi) > tau_gate
    ABSTAINED_REFUSAL_OR_BUDGET = "ABSTAINED_REFUSAL_OR_BUDGET"  # Blocked: epistemic gap g(x) > 1 - tau_gate or |C_alpha| > 1
    INACTIVE_SUBSCHEMA = "INACTIVE_SUBSCHEMA"                    # Ontologically vacant (X_v = bot) due to parent CSI gate
    ANCESTOR_UNRESOLVED = "ANCESTOR_UNRESOLVED"                  # Blocked: required ancestor u in Anc(v) not in V_cert


@dataclass
class SchemaFieldNode:
    """Represents a node v in the hierarchical extraction DAG G = (V, E) (Section 1.1 & 1.2).

    Attributes:
        field_id: Unique identifier of the schema field.
        candidates: Finite candidate domain Omega_v for discrete fields (or quantized anchors).
        domain_kind: DISCRETE (version-space cover) or CONTINUOUS (Mahalanobis ellipsoid).
        weight: Non-negative importance weight w_v >= 0 in global objective f(dom(psi), Phi).
        parent_ids: Directed parent nodes Pa(X_v) in the DAG (root classification or spatial anchors).
        activation_context: Optional mapping {parent_id: [allowed_values]} defining the logical
            CSI activation formula gamma_v. If a resolved parent falls outside allowed_values,
            X_v degenerates to the ontologically inactive state bot.
        requires_spatial_anchor: Whether observation of X_v requires its parent anchor(s) to be
            resolved above confidence 1 - delta before local sensing yields positive lower gain.
        conformal_quantile: Exogenous split-conformal threshold q_{1-alpha}^v in (0, 1) (Condition V3).
        dimension: Dimension p_v for CONTINUOUS fields.
        prior_precision: Prior precision scalar omega_{v,0} > 0 for CONTINUOUS fields.
    """
    field_id: str
    candidates: List[str]
    domain_kind: FieldDomainKind = FieldDomainKind.DISCRETE
    weight: float = 1.0
    parent_ids: List[str] = field(default_factory=list)
    activation_context: Dict[str, List[str]] = field(default_factory=dict)
    requires_spatial_anchor: bool = True
    conformal_quantile: float = 0.80
    dimension: int = 4
    prior_precision: float = 1.0

    def __post_init__(self) -> None:
        if not self.candidates:
            raise ValueError(f"SchemaFieldNode '{self.field_id}' must have at least one candidate.")
        if self.weight < 0.0:
            raise ValueError(f"SchemaFieldNode '{self.field_id}' weight must be non-negative.")


@dataclass
class MultimodalSensingAction:
    """Represents an action a in A = A_DOM U A_CROP U A_CLARIFY (Section 3.1 & 3.2).

    Attributes:
        action_id: Unique action identifier.
        action_type: DOM_EXPAND, IMAGE_CROP, or HUMAN_CLARIFY.
        target_field_id: Primary schema node v targeted by this action.
        unlocked_field_ids: Additional subgraph nodes V_c unlocked/observed (for DOM_EXPAND).
        latency_ms: System wall-clock/compute latency t(a) in milliseconds.
        base_human_effort: Base cognitive effort h_base (0.0 for DOM_EXPAND and IMAGE_CROP).
        hick_kappa: Hick-Hyman scaling coefficient kappa_Hick for HUMAN_CLARIFY.
        expected_candidate_elimination_rate: Expected fraction of non-true candidates eliminated in discrete C_alpha.
        expected_precision_gain: Expected PSD precision increment Lambda_{v,a} >= 0 for continuous fields.
        render_prob: Lower probability p_render(c | psi) that a DOM container holds target data.
        human_accuracy: Diagonal accuracy in human confusion matrix M_hum(y_hum | y_true, C_alpha).
        initial_refusal_prob: Prior refusal / NMAR probability p_refuse(v, psi).
    """
    action_id: str
    action_type: SensingActionType
    target_field_id: str
    unlocked_field_ids: List[str] = field(default_factory=list)
    latency_ms: float = 30.0
    base_human_effort: float = 0.0
    hick_kappa: float = 1.0
    expected_candidate_elimination_rate: float = 0.75
    expected_precision_gain: float = 8.0
    render_prob: float = 0.92
    human_accuracy: float = 0.96
    initial_refusal_prob: float = 0.05


@dataclass
class CandidateBelnapValuation:
    """Paraconsistent Belnap-Dunn valuation (v^+(x), v^-(x)) in [0, 1]^2 for candidate x in Omega_v (Section 4.1).

    Induces the normalized 4-component partition:
    - p_plus(x)  = v^+(x) * (1 - v^-(x))       (Undisputed support T)
    - p_minus(x) = (1 - v^+(x)) * v^-(x)       (Undisputed refutation F)
    - c(x)       = v^+(x) * v^-(x)             (Belnap conflict mass B)
    - g(x)       = (1 - v^+(x)) * (1 - v^-(x)) (Epistemic gap / Refusal N)
    where p_plus + p_minus + c + g == 1.0.
    """
    v_plus: float = 0.0
    v_minus: float = 0.0

    def __post_init__(self) -> None:
        self.v_plus = max(0.0, min(1.0, float(self.v_plus)))
        self.v_minus = max(0.0, min(1.0, float(self.v_minus)))

    @property
    def p_plus(self) -> float:
        """Pure support T: v^+(1 - v^-)."""
        return self.v_plus * (1.0 - self.v_minus)

    @property
    def p_minus(self) -> float:
        """Pure refutation F: (1 - v^+)v^-."""
        return (1.0 - self.v_plus) * self.v_minus

    @property
    def conflict_mass(self) -> float:
        """Belnap conflict mass B: v^+ * v^-."""
        return self.v_plus * self.v_minus

    @property
    def gap_mass(self) -> float:
        """Epistemic gap / Refusal mass N: (1 - v^+)(1 - v^-)."""
        return (1.0 - self.v_plus) * (1.0 - self.v_minus)

    @property
    def partition_sum(self) -> float:
        return self.p_plus + self.p_minus + self.conflict_mass + self.gap_mass

    def knowledge_join(self, nu_plus: float, nu_minus: float) -> CandidateBelnapValuation:
        """Knowledge pooling operator (+)_k on FOUR (Section 4.1 Eq. 907):
        (v1^+, v1^-) (+)_k (v2^+, v2^-) = (1 - (1 - v1^+)(1 - v2^+), 1 - (1 - v1^-)(1 - v2^-)).
        Note that joining with Refusal N = (0, 0) is an exact identity operation.
        """
        np_c = max(0.0, min(1.0, float(nu_plus)))
        nm_c = max(0.0, min(1.0, float(nu_minus)))
        return CandidateBelnapValuation(
            v_plus=1.0 - (1.0 - self.v_plus) * (1.0 - np_c),
            v_minus=1.0 - (1.0 - self.v_minus) * (1.0 - nm_c),
        )

    def prioritized_revision(self, nu_plus: float, nu_minus: float, authority: float = 0.95) -> CandidateBelnapValuation:
        """Prioritized AGM/Belnap belief revision o_rev for authoritative arbitration (Section 4.2 & Phase 4).
        Collapses conflict B = (1, 1) to T = (1, 0) or F = (0, 1) according to authoritative evidence.
        """
        np_c = max(0.0, min(1.0, float(nu_plus)))
        nm_c = max(0.0, min(1.0, float(nu_minus)))
        auth = max(0.0, min(1.0, float(authority)))
        if np_c > nm_c:
            # Confirmed by arbitrator -> boost v_plus, suppress conflicting v_minus
            return CandidateBelnapValuation(
                v_plus=1.0 - (1.0 - self.v_plus) * (1.0 - np_c),
                v_minus=self.v_minus * (1.0 - auth * np_c),
            )
        if nm_c > np_c:
            # Refuted by arbitrator -> suppress conflicting v_plus, boost v_minus
            return CandidateBelnapValuation(
                v_plus=self.v_plus * (1.0 - auth * nm_c),
                v_minus=1.0 - (1.0 - self.v_minus) * (1.0 - nm_c),
            )
        return self.knowledge_join(np_c, nm_c)

    def to_dict(self) -> Dict[str, float]:
        return {
            "v_plus": round(self.v_plus, 6),
            "v_minus": round(self.v_minus, 6),
            "p_plus": round(self.p_plus, 6),
            "p_minus": round(self.p_minus, 6),
            "conflict_mass": round(self.conflict_mass, 6),
            "gap_mass": round(self.gap_mass, 6),
        }


@dataclass
class SensorObservation:
    """Raw sensory or human observation O_t produced by executing an action a_t^* (Phase 4).

    Attributes:
        field_id: Target schema field v.
        outcome_atom: BelnapAtom (UNKNOWN for Refusal/NMAR N=(0,0), TRUE/FALSE for informative).
        candidate_support: Mapping {candidate_x: (nu_plus, nu_minus)} in [0, 1]^2.
        precision_delta: PSD precision increment Lambda_{v,a} >= 0 for continuous fields.
        is_arbitration: True if this observation comes from an authorized human/oracle arbitrator.
    """
    field_id: str
    outcome_atom: BelnapAtom = BelnapAtom.TRUE
    candidate_support: Dict[str, Tuple[float, float]] = field(default_factory=dict)
    precision_delta: float = 0.0
    is_arbitration: bool = False


@dataclass
class VoIEvaluation:
    """Calibrated Value-of-Information (VoI) evaluation for a candidate action a given state psi (Section 3.3)."""
    action_id: str
    action_type: SensingActionType
    target_field_id: str
    delta_f_lower: float
    effective_cost: float
    latency_ms: float
    hick_human_effort: float
    shadow_price_time: float
    shadow_price_human: float
    voi_ratio: float
    voi_net: float
    is_feasible: bool
    is_unlocked: bool
    gate_reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "action_id": self.action_id,
            "action_type": self.action_type.value,
            "target_field_id": self.target_field_id,
            "delta_f_lower": round(self.delta_f_lower, 6),
            "effective_cost": round(self.effective_cost, 6),
            "latency_ms": round(self.latency_ms, 2),
            "hick_human_effort": round(self.hick_human_effort, 4),
            "shadow_price_time": round(self.shadow_price_time, 6),
            "shadow_price_human": round(self.shadow_price_human, 6),
            "voi_ratio": round(self.voi_ratio, 6),
            "voi_net": round(self.voi_net, 6),
            "is_feasible": self.is_feasible,
            "is_unlocked": self.is_unlocked,
            "gate_reason": self.gate_reason,
        }


@dataclass
class PlanningStepTrace:
    """Audit record of a single adaptive decision round t in PC-DAG-ActiveSense."""
    step_index: int
    selected_action_id: str
    selected_action_type: SensingActionType
    target_field_id: str
    selection_rule: str
    voi_ratio: float
    voi_net: float
    delta_f_lower: float
    effective_cost: float
    time_used_ms: float
    human_effort_used: float
    observation_summary: str
    lazy_evaluations_count: int = 1

    def to_dict(self) -> Dict[str, Any]:
        return {
            "step_index": self.step_index,
            "selected_action_id": self.selected_action_id,
            "selected_action_type": self.selected_action_type.value,
            "target_field_id": self.target_field_id,
            "selection_rule": self.selection_rule,
            "voi_ratio": round(self.voi_ratio, 6),
            "voi_net": round(self.voi_net, 6),
            "delta_f_lower": round(self.delta_f_lower, 6),
            "effective_cost": round(self.effective_cost, 6),
            "time_used_ms": round(self.time_used_ms, 2),
            "human_effort_used": round(self.human_effort_used, 4),
            "observation_summary": self.observation_summary,
            "lazy_evaluations_count": self.lazy_evaluations_count,
        }


@dataclass
class EmissionAuditEntry:
    """Per-node Emission Gate & Maximal Certifiable Residue (MCR) audit entry in L_audit (Phase 5)."""
    field_id: str
    status: EmissionNodeStatus
    belnap_atom: BelnapAtom
    leading_candidate: Optional[str]
    conformal_prediction_set: List[str]
    lower_probability: float
    upper_probability: float
    max_conflict_mass: float
    leading_gap_mass: float
    passed_emission_gate: bool
    in_maximal_certifiable_residue: bool
    conflicting_sources: List[str] = field(default_factory=list)
    reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "field_id": self.field_id,
            "status": self.status.value,
            "belnap_atom": self.belnap_atom.value,
            "leading_candidate": self.leading_candidate,
            "conformal_prediction_set": list(self.conformal_prediction_set),
            "lower_probability": round(self.lower_probability, 6),
            "upper_probability": round(self.upper_probability, 6),
            "max_conflict_mass": round(self.max_conflict_mass, 6),
            "leading_gap_mass": round(self.leading_gap_mass, 6),
            "passed_emission_gate": self.passed_emission_gate,
            "in_maximal_certifiable_residue": self.in_maximal_certifiable_residue,
            "conflicting_sources": list(self.conflicting_sources),
            "reason": self.reason,
        }


@dataclass
class ActiveSensingPlanResult:
    """Complete output of PC-DAG-ActiveSense planning and MCR certification (Section 4.3)."""
    certified_fields: Dict[str, str]
    maximal_certifiable_residue: List[str]
    conformal_sets: Dict[str, List[str]]
    audit_log: Dict[str, EmissionAuditEntry]
    step_traces: List[PlanningStepTrace]
    total_time_used_ms: float
    total_time_budget_ms: float
    total_human_used: float
    total_human_budget: float
    policy_action: VisualPolicyAction
    epistemic_status: EpistemicStatus
    termination_reason: str
    execution_latency_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "certified_fields": dict(self.certified_fields),
            "maximal_certifiable_residue": list(self.maximal_certifiable_residue),
            "conformal_sets": {k: list(v) for k, v in self.conformal_sets.items()},
            "audit_log": {k: v.to_dict() for k, v in self.audit_log.items()},
            "step_traces": [s.to_dict() for s in self.step_traces],
            "budgets": {
                "time_used_ms": round(self.total_time_used_ms, 2),
                "time_budget_ms": round(self.total_time_budget_ms, 2),
                "human_used": round(self.total_human_used, 4),
                "human_budget": round(self.total_human_budget, 4),
            },
            "policy_action": self.policy_action.value,
            "epistemic_status": self.epistemic_status.value,
            "termination_reason": self.termination_reason,
            "execution_latency_ms": round(self.execution_latency_ms, 4),
        }
