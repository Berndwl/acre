"""ACRE Adapters: Reconciliation (Belnap-Dunn Bilattice & Polarized Bilinear Verification) - Contracts.

Defines data contracts and algebraic structures for:
- Rectangular Interlaced Bilattice B = ([0, 1]^2, <=_t, <=_k) and De Morgan Triplets (T, S, ~_s)
- Differentiable T-Norm / T-Conorm Multi-Source Aggregation & Dempster's Conflict Mass E_glut
- Contrastive Negative De-Projection (Gram-Schmidt & Oblique LEACE) for Type I & Type II Distractors
- Hybrid Diagonal + Low-Rank Polarized Bilinear Head (Phi: 74,247 parameters < 150,000 budget)
- Operational 4-valued RAG Controller & HallucinationFirewall routing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple
import math

from src.acre.core.statuses import EpistemicStatus
from src.acre.adapters.visual.contracts import VisualPolicyAction


class BelnapAtom(str, Enum):
    """The four discrete epistemic truth values of the Belnap-Dunn bilattice FOUR."""
    TRUE = "TRUE"            # t = (1, 0): Confirmed support, no refutation
    FALSE = "FALSE"          # f = (0, 1): Confirmed refutation, no support
    CONFLICT = "CONFLICT"    # top = (1, 1): Truth-value glut (both strong support & strong refutation)
    UNKNOWN = "UNKNOWN"      # bot = (0, 0): Truth-value gap (neither support nor refutation)


class RAGControllerAction(str, Enum):
    """Mandatory operational actions for the RAG Controller / HallucinationFirewall (Section 5 Table)."""
    AFFIRMATIVE_GENERATION = "AFFIRMATIVE_GENERATION"  # t (1,0) -> EXECUTE
    CORRECTIVE_REFUTATION = "CORRECTIVE_REFUTATION"    # f (0,1) -> ESCALATE
    CONFLICT_EXPOSURE = "CONFLICT_EXPOSURE"            # top (1,1) -> CLARIFY (expose both positions)
    EPISTEMIC_ABSTENTION = "EPISTEMIC_ABSTENTION"      # bot (0,0) -> CLARIFY / ESCALATE (abstain & re-retrieve)


class TNormFamily(str, Enum):
    """Differentiable T-Norm and T-Conorm families for multi-source bilattice fusion (Section 2.2)."""
    GODEL = "GODEL"                        # T(a,b) = min(a,b), S(a,b) = max(a,b) (12 distributive laws)
    SCHWEIZER_SKLAR = "SCHWEIZER_SKLAR"    # S_{SS,p} = min(1, (sum t_i^p)^{1/p})
    LOGSUMEXP = "LOGSUMEXP"                # S_{LSE,beta} = (1/beta) ln(1 + sum(e^{beta t_i} - 1))
    PRODUCT = "PRODUCT"                    # T(a,b) = a*b, S(a,b) = 1 - (1-a)(1-b) (Dempster-Smets identity)
    LUKASIEWICZ = "LUKASIEWICZ"            # T(a,b) = max(0, a+b-1), S(a,b) = min(1, a+b)
    GATED_LOG_PRODUCT = "GATED_LOG_PRODUCT"  # Relevance-gated & noise-thresholded log-product (N-confounder immune)


class DeprojectionMode(str, Enum):
    """Subspace de-projection geometry for semantic distractor separation (Section 3.2)."""
    EUCLIDEAN_GRAM_SCHMIDT = "EUCLIDEAN_GRAM_SCHMIDT"  # Orthogonal P_D^perp = I_d - Q Q^T
    OBLIQUE_LEACE = "OBLIQUE_LEACE"                    # Covariance-aware oblique P_LEACE^perp = I_d - W^+ Q_hat Q_hat^T W


def apply_tnorm_pair(a: float, b: float, family: TNormFamily = TNormFamily.PRODUCT, p: float = 5.0) -> float:
    """Evaluates triangular norm T(a, b) on [0, 1]^2."""
    a_c = max(0.0, min(1.0, float(a)))
    b_c = max(0.0, min(1.0, float(b)))
    if family == TNormFamily.GODEL:
        return min(a_c, b_c)
    if family == TNormFamily.LUKASIEWICZ:
        return max(0.0, a_c + b_c - 1.0)
    if family == TNormFamily.SCHWEIZER_SKLAR:
        if a_c <= 1e-12 or b_c <= 1e-12:
            return 0.0
        val = (a_c ** (-p)) + (b_c ** (-p)) - 1.0
        return float(val ** (-1.0 / p)) if val > 0.0 else 0.0
    if family == TNormFamily.LOGSUMEXP:
        # De Morgan dual of LogSumExp t-conorm: T(a,b) = 1 - S(1-a, 1-b)
        return max(0.0, 1.0 - apply_tconorm_pair(1.0 - a_c, 1.0 - b_c, family=TNormFamily.LOGSUMEXP, p=p))
    # PRODUCT and GATED_LOG_PRODUCT default to algebraic product
    return a_c * b_c


def apply_tconorm_pair(a: float, b: float, family: TNormFamily = TNormFamily.PRODUCT, p: float = 5.0) -> float:
    """Evaluates triangular conorm S(a, b) = 1 - T(1-a, 1-b) on [0, 1]^2."""
    a_c = max(0.0, min(1.0, float(a)))
    b_c = max(0.0, min(1.0, float(b)))
    if family == TNormFamily.GODEL:
        return max(a_c, b_c)
    if family == TNormFamily.LUKASIEWICZ:
        return min(1.0, a_c + b_c)
    if family == TNormFamily.SCHWEIZER_SKLAR:
        return min(1.0, float(((a_c ** p) + (b_c ** p)) ** (1.0 / p)))
    if family == TNormFamily.LOGSUMEXP:
        beta = max(1e-3, float(p))
        val = (1.0 / beta) * math.log(1.0 + (math.exp(beta * a_c) - 1.0) + (math.exp(beta * b_c) - 1.0))
        return min(1.0, max(0.0, val))
    # PRODUCT and GATED_LOG_PRODUCT default to probabilistic sum
    return a_c + b_c - (a_c * b_c)


@dataclass(frozen=True)
class BelnapProbabilityPartition:
    """Continuous 4-valued Belnap probability partition (p_t, p_f, p_top, p_bot) in Delta^3 (Section 2.3)."""
    p_true: float
    p_false: float
    p_conflict: float
    p_unknown: float

    @property
    def total_mass(self) -> float:
        return self.p_true + self.p_false + self.p_conflict + self.p_unknown

    @property
    def belief_for(self) -> float:
        """Total belief mass supporting the claim: B(u) = p_t + p_top = T_agg."""
        return self.p_true + self.p_conflict

    @property
    def belief_against(self) -> float:
        """Total belief mass refuting the claim: B(~u) = p_f + p_top = F_agg."""
        return self.p_false + self.p_conflict

    def to_dict(self) -> Dict[str, float]:
        return {
            "p_true": round(self.p_true, 6),
            "p_false": round(self.p_false, 6),
            "p_conflict": round(self.p_conflict, 6),
            "p_unknown": round(self.p_unknown, 6),
            "belief_for": round(self.belief_for, 6),
            "belief_against": round(self.belief_against, 6),
        }


@dataclass(frozen=True)
class BelnapCoordinate:
    """Element (t, f) in [0, 1]^2 of the rectangular interlaced bilattice B = ([0, 1]^2, <=_t, <=_k).

    Extreme corners of [0, 1]^2 correspond to FOUR:
    - bot = (0, 0) (Neither / Unknown)
    - t   = (1, 0) (True)
    - f   = (0, 1) (False)
    - top = (1, 1) (Both / Conflict)
    """
    t: float
    f: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "t", max(0.0, min(1.0, float(self.t))))
        object.__setattr__(self, "f", max(0.0, min(1.0, float(self.f))))

    def truth_le(self, other: BelnapCoordinate, tol: float = 1e-9) -> bool:
        """Truth ordering <=_t: (t1, f1) <=_t (t2, f2) <=> t1 <= t2 and f1 >= f2."""
        return (self.t <= other.t + tol) and (self.f + tol >= other.f)

    def knowledge_le(self, other: BelnapCoordinate, tol: float = 1e-9) -> bool:
        """Knowledge ordering <=_k: (t1, f1) <=_k (t2, f2) <=> t1 <= t2 and f1 <= f2."""
        return (self.t <= other.t + tol) and (self.f <= other.f + tol)

    def truth_meet(
        self, other: BelnapCoordinate, family: TNormFamily = TNormFamily.GODEL, p: float = 5.0
    ) -> BelnapCoordinate:
        """Truth conjunction (meet on <=_t): x1 ^ x2 = (T(t1, t2), S(f1, f2))."""
        return BelnapCoordinate(
            t=apply_tnorm_pair(self.t, other.t, family=family, p=p),
            f=apply_tconorm_pair(self.f, other.f, family=family, p=p),
        )

    def truth_join(
        self, other: BelnapCoordinate, family: TNormFamily = TNormFamily.GODEL, p: float = 5.0
    ) -> BelnapCoordinate:
        """Truth disjunction (join on <=_t): x1 v x2 = (S(t1, t2), T(f1, f2))."""
        return BelnapCoordinate(
            t=apply_tconorm_pair(self.t, other.t, family=family, p=p),
            f=apply_tnorm_pair(self.f, other.f, family=family, p=p),
        )

    def knowledge_meet(
        self, other: BelnapCoordinate, family: TNormFamily = TNormFamily.GODEL, p: float = 5.0
    ) -> BelnapCoordinate:
        """Knowledge consensus (meet on <=_k): x1 (x) x2 = (T(t1, t2), T(f1, f2))."""
        return BelnapCoordinate(
            t=apply_tnorm_pair(self.t, other.t, family=family, p=p),
            f=apply_tnorm_pair(self.f, other.f, family=family, p=p),
        )

    def knowledge_join(
        self, other: BelnapCoordinate, family: TNormFamily = TNormFamily.GODEL, p: float = 5.0
    ) -> BelnapCoordinate:
        """Knowledge aggregation / gullibility (join on <=_k): x1 (+) x2 = (S(t1, t2), S(f1, f2))."""
        return BelnapCoordinate(
            t=apply_tconorm_pair(self.t, other.t, family=family, p=p),
            f=apply_tconorm_pair(self.f, other.f, family=family, p=p),
        )

    def epistemic_negation(self) -> BelnapCoordinate:
        """Epistemic negation ~(t, f) = (f, t). Inverts <=_t while preserving <=_k."""
        return BelnapCoordinate(t=self.f, f=self.t)

    def conflation(self) -> BelnapCoordinate:
        """Conflation -(t, f) = (1 - f, 1 - t). Inverts <=_k while preserving <=_t."""
        return BelnapCoordinate(t=1.0 - self.f, f=1.0 - self.t)

    def is_classical_consistent(self, tol: float = 1e-6) -> bool:
        """Checks if (t, f) is a fixed point under conflation: -(t, f) = (t, f) <=> t + f = 1."""
        return abs((self.t + self.f) - 1.0) <= tol

    def four_probabilities(self) -> BelnapProbabilityPartition:
        """Maps (t, f) in [0, 1]^2 to the 4-atom simplex partition (p_t, p_f, p_top, p_bot) in Delta^3."""
        return BelnapProbabilityPartition(
            p_true=self.t * (1.0 - self.f),
            p_false=(1.0 - self.t) * self.f,
            p_conflict=self.t * self.f,
            p_unknown=(1.0 - self.t) * (1.0 - self.f),
        )

    def to_dict(self) -> Dict[str, float]:
        return {"t": round(self.t, 6), "f": round(self.f, 6)}


@dataclass
class SourcePassageEvaluation:
    """Per-source evaluation details for a single passage v_i against claim u."""
    source_index: int
    logit_pos: float
    logit_neg: float
    t_raw: float
    f_raw: float
    g_attr: float
    g_rel: float
    g_combined: float
    t_gated: float
    f_gated: float
    rho_attr: float
    gamma_pol: float
    source_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source_index": self.source_index,
            "source_id": self.source_id,
            "logit_pos": round(self.logit_pos, 6),
            "logit_neg": round(self.logit_neg, 6),
            "t_raw": round(self.t_raw, 6),
            "f_raw": round(self.f_raw, 6),
            "g_attr": round(self.g_attr, 6),
            "g_rel": round(self.g_rel, 6),
            "g_combined": round(self.g_combined, 6),
            "t_gated": round(self.t_gated, 6),
            "f_gated": round(self.f_gated, 6),
            "rho_attr": round(self.rho_attr, 6),
            "gamma_pol": round(self.gamma_pol, 6),
        }


@dataclass
class BelnapVerificationResult:
    """Full result of multi-source polarized Belnap verification and RAG HallucinationFirewall routing."""
    t_agg: float
    f_agg: float
    u_agg: float
    dempster_conflict_glut: float
    coordinate: BelnapCoordinate
    partition: BelnapProbabilityPartition
    belnap_state: BelnapAtom
    rag_action: RAGControllerAction
    policy_action: VisualPolicyAction
    epistemic_status: EpistemicStatus
    prediction_set: List[BelnapAtom]
    non_conformity_score: float
    is_conformal_glut: bool
    num_sources: int
    active_sources: int
    source_evaluations: List[SourcePassageEvaluation]
    latency_ms: float = 0.0
    explanation: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "t_agg": round(self.t_agg, 6),
            "f_agg": round(self.f_agg, 6),
            "u_agg": round(self.u_agg, 6),
            "dempster_conflict_glut": round(self.dempster_conflict_glut, 6),
            "coordinate": self.coordinate.to_dict(),
            "partition": self.partition.to_dict(),
            "belnap_state": self.belnap_state.value,
            "rag_action": self.rag_action.value,
            "policy_action": self.policy_action.value,
            "epistemic_status": self.epistemic_status.value,
            "prediction_set": [atom.value for atom in self.prediction_set],
            "non_conformity_score": round(self.non_conformity_score, 6),
            "is_conformal_glut": self.is_conformal_glut,
            "num_sources": self.num_sources,
            "active_sources": self.active_sources,
            "latency_ms": round(self.latency_ms, 4),
            "explanation": self.explanation,
            "source_evaluations": [s.to_dict() for s in self.source_evaluations],
        }


@dataclass
class LossBreakdown:
    """5-term composite training objective breakdown for the Polarized Bilinear Head Phi (Section 4.3)."""
    l_focal: float
    l_margin: float
    l_ortho: float
    l_cross: float
    l_cal: float
    l_total: float

    def to_dict(self) -> Dict[str, float]:
        return {
            "l_focal": round(self.l_focal, 6),
            "l_margin": round(self.l_margin, 6),
            "l_ortho": round(self.l_ortho, 6),
            "l_cross": round(self.l_cross, 6),
            "l_cal": round(self.l_cal, 6),
            "l_total": round(self.l_total, 6),
        }


@dataclass
class BelnapCalibrationReport:
    """Audit report for 4-state Brier Proper Scoring Rule calibration and Split Conformal quantile q_hat."""
    alpha: float
    q_hat: float
    tau_pos_before: float
    tau_neg_before: float
    eta_0_before: float
    tau_pos_after: float
    tau_neg_after: float
    eta_0_after: float
    brier_score_before: float
    brier_score_after: float
    empirical_coverage: float
    average_set_size: float
    num_calibration_samples: int
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "alpha": round(self.alpha, 4),
            "q_hat": round(self.q_hat, 6),
            "tau_pos_before": round(self.tau_pos_before, 6),
            "tau_neg_before": round(self.tau_neg_before, 6),
            "eta_0_before": round(self.eta_0_before, 6),
            "tau_pos_after": round(self.tau_pos_after, 6),
            "tau_neg_after": round(self.tau_neg_after, 6),
            "eta_0_after": round(self.eta_0_after, 6),
            "brier_score_before": round(self.brier_score_before, 6),
            "brier_score_after": round(self.brier_score_after, 6),
            "empirical_coverage": round(self.empirical_coverage, 4),
            "average_set_size": round(self.average_set_size, 4),
            "num_calibration_samples": self.num_calibration_samples,
            "metadata": self.metadata,
        }
