"""ACRE Adapters: Memory - Domain & Governance Contracts.

Defines data contracts for Null-Space Projected Closed-Form Memory Adaptation,
4-regime Poisoning & Outlier Gating, and Conformal Risk Control preservation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional
import numpy as np

from src.acre.core.statuses import EpistemicStatus, ProvenanceType


class GatingRegime(str, Enum):
    """Diagnostic gating regimes for human corrections before rank-1/K adaptation."""
    LEGITIMATE_DOMAIN_SHIFT = "LEGITIMATE_DOMAIN_SHIFT"      # Regime 1: Low leverage, high surprise -> Accept & expand basis
    LABEL_NOISE_POISONING = "LABEL_NOISE_POISONING"          # Regime 2: High leverage, high surprise -> Reject (Quarantine)
    REDUNDANT_CONFIRMATION = "REDUNDANT_CONFIRMATION"        # Regime 3: High leverage, low surprise -> Skip (No-Op)
    CORRUPT_OOD_INPUT = "CORRUPT_OOD_INPUT"                  # Regime 4: Extreme Mahalanobis OOD -> Reject


class MemoryPolicyAction(str, Enum):
    """ACRE Governance Policy Actions for memory updates."""
    ACCEPT_UPDATE = "ACCEPT_UPDATE"
    SKIP_NO_OP = "SKIP_NO_OP"
    QUARANTINE_POISON = "QUARANTINE_POISON"
    REJECT_OOD = "REJECT_OOD"


@dataclass
class CalibrationAnchor:
    """Represents a verified calibration anchor (u_i, v_i, y_i) in D_cal."""
    anchor_id: str
    u_vec: np.ndarray
    v_vec: np.ndarray
    target_score: float = 1.0
    label: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CorrectionSample:
    """Represents a human correction (u_new, v_target, y_target) in D_new."""
    correction_id: str
    u_new: np.ndarray
    v_target: np.ndarray
    y_target: float = 1.0
    label: Optional[str] = None
    provenance: ProvenanceType = ProvenanceType.TESTIMONY
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GatingDiagnostics:
    """Closed-form statistical diagnostics computed prior to memory update."""
    correction_id: str
    residual_error: float
    subspace_leverage: float
    nullspace_norm_sq: float
    in_subspace_mahalanobis_sq: float
    total_mahalanobis_sq: float
    conformal_p_value: float
    bilinear_cooks_distance: float
    regime: GatingRegime
    policy_action: MemoryPolicyAction
    epistemic_status: EpistemicStatus
    explanation: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "correction_id": self.correction_id,
            "residual_error": round(self.residual_error, 6),
            "subspace_leverage": round(self.subspace_leverage, 6),
            "nullspace_norm_sq": round(self.nullspace_norm_sq, 6),
            "in_subspace_mahalanobis_sq": round(self.in_subspace_mahalanobis_sq, 4),
            "total_mahalanobis_sq": round(self.total_mahalanobis_sq, 4),
            "conformal_p_value": round(self.conformal_p_value, 4),
            "bilinear_cooks_distance": round(self.bilinear_cooks_distance, 4),
            "regime": self.regime.value,
            "policy_action": self.policy_action.value,
            "epistemic_status": self.epistemic_status.value,
            "explanation": self.explanation,
        }


@dataclass
class ConformalThresholdStatus:
    """Conformal Risk Control (CRC) calibration preservation and Lipschitz compensation."""
    base_lambda: float
    effective_lambda: float
    lipschitz_compensation: float
    operator_norm_delta_w: float
    test_leverage: float
    is_exact_invariant: bool

    def to_dict(self) -> Dict[str, Any]:
        return {
            "base_lambda": round(self.base_lambda, 6),
            "effective_lambda": round(self.effective_lambda, 6),
            "lipschitz_compensation": round(self.lipschitz_compensation, 6),
            "operator_norm_delta_w": round(self.operator_norm_delta_w, 6),
            "test_leverage": round(self.test_leverage, 6),
            "is_exact_invariant": self.is_exact_invariant,
        }


@dataclass
class MemoryUpdateReport:
    """Audit report of a closed-form Rank-1 or Rank-K memory adaptation cycle."""
    projection_mode: str
    total_submitted: int
    accepted_count: int
    skipped_count: int
    quarantined_count: int
    rejected_ood_count: int
    basis_rank_before: int
    basis_rank_after: int
    delta_w_frobenius_norm: float
    delta_w_operator_norm: float
    max_calibration_drift: float
    execution_time_us: float
    diagnostics: List[GatingDiagnostics]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "projection_mode": self.projection_mode,
            "summary": {
                "total_submitted": self.total_submitted,
                "accepted": self.accepted_count,
                "skipped": self.skipped_count,
                "quarantined": self.quarantined_count,
                "rejected_ood": self.rejected_ood_count,
            },
            "subspace": {
                "basis_rank_before": self.basis_rank_before,
                "basis_rank_after": self.basis_rank_after,
            },
            "numerics": {
                "delta_w_frobenius_norm": float(self.delta_w_frobenius_norm),
                "delta_w_operator_norm": float(self.delta_w_operator_norm),
                "max_calibration_drift": float(self.max_calibration_drift),
                "execution_time_us": round(self.execution_time_us, 2),
            },
            "diagnostics": [d.to_dict() for d in self.diagnostics],
        }
