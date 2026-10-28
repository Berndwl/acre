"""ACRE Adapters: Drift - Domain & Governance Contracts.

Defines data contracts for Martingale-Driven Adaptive Conformal Risk Control (CRC),
Unsupervised 256d Mahalanobis & 64d RFF-MMD Drift Estimation, Conformal PID Control,
and Tripartite Decision Governance under Non-Stationary DOM / Document Shifts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional
import numpy as np

from src.acre.adapters.visual.contracts import VisualPolicyAction
from src.acre.core.statuses import EpistemicStatus


class DriftDiagnosticState(str, Enum):
    """Operational diagnostic states under non-stationary covariate & concept drift."""
    IN_DISTRIBUTION = "IN_DISTRIBUTION"                   # Clean baseline, negligible drift, low martingale score
    BENIGN_COVARIATE_DRIFT = "BENIGN_COVARIATE_DRIFT"     # Moderate input shift, PID prospective scorecasting active
    ABRUPT_TEMPLATE_SHIFT = "ABRUPT_TEMPLATE_SHIFT"       # Changepoint detected via X-CTM, Ville alarm triggered
    UNVERIFIED_UNCERTAINTY = "UNVERIFIED_UNCERTAINTY"     # Low confidence or failed secondary clarification


@dataclass
class DriftMetrics:
    """Unsupervised real-time drift statistics evaluated in sub-40 microseconds."""
    d_mahalanobis: float              # Diagonal regularized Mahalanobis distance in 256d
    delta_mahalanobis: float          # Normalized Mahalanobis excursion: max(0, d_mahal - 16) / 16
    d_mmd: float                      # 64d Random Fourier Features (RFF) MMD distance to phi_ref
    u_drift: float                    # Bounded prospective drift score: min(u_max, kappa_mmd * d_mmd + kappa_m * delta_m)
    p_conformal_x: float              # Randomized conformal p-value evaluated against calibration histogram
    log_martingale_s: float           # Log-capital ln S_t^X of the Simple Jumper Test Martingale
    martingale_alarm: bool            # True if ln S_t^X >= ln(1 / delta_x) (Ville changepoint threshold)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "d_mahalanobis": round(float(self.d_mahalanobis), 4),
            "delta_mahalanobis": round(float(self.delta_mahalanobis), 4),
            "d_mmd": round(float(self.d_mmd), 6),
            "u_drift": round(float(self.u_drift), 4),
            "p_conformal_x": round(float(self.p_conformal_x), 6),
            "log_martingale_s": round(float(self.log_martingale_s), 4),
            "martingale_alarm": bool(self.martingale_alarm),
        }


@dataclass
class ConformalPIDState:
    """Running internal state of the Conformal PID & ACRE threshold controller."""
    lambda_1: float                   # Effective direct EXECUTE threshold
    lambda_1_clar: float              # Effective CLARIFY -> EXECUTE threshold (invariance: >= lambda_1)
    lambda_2: float                   # Cost-optimized CLARIFY vs ESCALATE threshold
    e_1: float                        # Cumulative error integral for direct execution
    e_clar: float                     # Cumulative error integral for secondary clarification
    t_eff: int                        # Number of documents processed in online lifetime
    is_clamped_on_alarm: bool = False # True if threshold is hard-clamped to 1.0 due to Ville alarm

    def to_dict(self) -> Dict[str, Any]:
        return {
            "lambda_1": round(float(self.lambda_1), 4),
            "lambda_1_clar": round(float(self.lambda_1_clar), 4),
            "lambda_2": round(float(self.lambda_2), 4),
            "e_1": round(float(self.e_1), 4),
            "e_clar": round(float(self.e_clar), 4),
            "t_eff": int(self.t_eff),
            "is_clamped_on_alarm": bool(self.is_clamped_on_alarm),
        }


@dataclass
class AuditFeedback:
    """Intermittent or delayed ground-truth feedback for online Conformal PI updates."""
    document_id: str
    action_taken: VisualPolicyAction
    predicted_label: Any
    ground_truth_label: Any
    was_clarified: bool = False
    secondary_predicted_label: Optional[Any] = None
    audit_propensity: float = 1.0     # Selection propensity pi(a_t) in (0, 1] for Horvitz-Thompson IPW
    delay_steps: int = 0              # Observation delay tau in number of processed documents

    @property
    def is_direct_correct(self) -> bool:
        return self.predicted_label == self.ground_truth_label

    @property
    def is_clarified_correct(self) -> bool:
        if self.secondary_predicted_label is not None:
            return self.secondary_predicted_label == self.ground_truth_label
        return self.is_direct_correct

    def to_dict(self) -> Dict[str, Any]:
        return {
            "document_id": self.document_id,
            "action_taken": self.action_taken.value,
            "predicted_label": self.predicted_label,
            "ground_truth_label": self.ground_truth_label,
            "was_clarified": self.was_clarified,
            "audit_propensity": round(float(self.audit_propensity), 4),
            "delay_steps": int(self.delay_steps),
        }


@dataclass
class DriftInferenceResult:
    """Outcome of single-pass O(1) online drift evaluation and ACRE decision routing."""
    document_id: str
    policy_action: VisualPolicyAction
    epistemic_status: EpistemicStatus
    accepted_prediction: Optional[Any]
    primary_confidence: float
    secondary_confidence: Optional[float]
    diagnostic_state: DriftDiagnosticState
    drift_metrics: DriftMetrics
    pid_state: ConformalPIDState
    latency_us: float = 0.0           # Microseconds spent on drift update and routing
    latency_ms: float = 0.0           # Milliseconds spent on drift update and routing
    explanation: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "document_id": self.document_id,
            "policy_action": self.policy_action.value,
            "epistemic_status": self.epistemic_status.value,
            "accepted_prediction": self.accepted_prediction,
            "primary_confidence": round(float(self.primary_confidence), 4),
            "secondary_confidence": round(float(self.secondary_confidence), 4) if self.secondary_confidence is not None else None,
            "diagnostic_state": self.diagnostic_state.value,
            "drift_metrics": self.drift_metrics.to_dict(),
            "pid_state": self.pid_state.to_dict(),
            "latency_us": round(float(self.latency_us), 2),
            "latency_ms": round(float(self.latency_ms), 4),
            "explanation": self.explanation,
        }
