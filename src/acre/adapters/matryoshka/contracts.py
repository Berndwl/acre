"""ACRE Adapters: Matryoshka - Domain & Governance Contracts.

Defines data contracts for Matryoshka Representation Learning (MRL) Subspace Energy
Spectrum analysis, Geodesic Scale Divergence, Scale-Specific Anisotropy Correction,
and Conformal Risk Control (SCP / CRC / gCRC) over nested spheres S^{127}..S^{767}.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional
import numpy as np

from src.acre.core.statuses import EpistemicStatus
from src.acre.adapters.visual.contracts import VisualPolicyAction


MATRYOSHKA_SCALES = (128, 256, 512, 768)


class MatryoshkaDiagnosticState(str, Enum):
    """Operational diagnostic states from decomposing a single 768d MRL vector."""
    CONFIDENT_ID_MATCH = "CONFIDENT_ID_MATCH"                  # Regime 1: Low U_aleatoric, Low U_epistemic, |C(x)| == 1 -> EXECUTE
    ALEATORIC_AMBIGUITY = "ALEATORIC_AMBIGUITY"                # Regime 2: High U_aleatoric on 128d, Low U_epistemic -> CLARIFY
    MULTIMODAL_FINE_RESOLUTION = "MULTIMODAL_FINE_RESOLUTION"  # Regime 3: High 128d ambiguity resolved on 768d (Delta_geo > 0) -> EXECUTE / CLARIFY
    EPISTEMIC_OOD_ADVERSARIAL = "EPISTEMIC_OOD_ADVERSARIAL"    # Regime 4: High tail energy or unstable geodesic shift, |C(x)| == 0 -> ESCALATE


class WhiteningMode(str, Enum):
    """Scale-specific anisotropy correction modes before spherical L2 re-normalization."""
    NONE = "NONE"
    DAMPED_CENTROID = "DAMPED_CENTROID"
    LOWER_CHOLESKY = "LOWER_CHOLESKY"


@dataclass
class SubspaceEnergySpectrum:
    """Pre-normalization L2 subspace energy distribution across nested MRL shells."""
    total_l2_norm: float
    total_energy: float
    e_1_128: float
    e_129_256: float
    e_257_512: float
    e_513_768: float
    prefix_energy_ratio: float      # rho_{1:128}(x) = ||v_{1:128}||_2^2 / ||v||_2^2
    tail_energy_ratio: float        # tau_{tail}(x) = ||v_{129:768}||_2^2 / ||v||_2^2
    high_freq_band_ratio: float     # ||v_{513:768}||_2^2 / ||v||_2^2 (adversarial leakage band)
    is_ood_or_adversarial: bool
    regime_note: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_l2_norm": round(self.total_l2_norm, 6),
            "total_energy": round(self.total_energy, 6),
            "e_1_128": round(self.e_1_128, 6),
            "e_129_256": round(self.e_129_256, 6),
            "e_257_512": round(self.e_257_512, 6),
            "e_513_768": round(self.e_513_768, 6),
            "prefix_energy_ratio": round(self.prefix_energy_ratio, 6),
            "tail_energy_ratio": round(self.tail_energy_ratio, 6),
            "high_freq_band_ratio": round(self.high_freq_band_ratio, 6),
            "is_ood_or_adversarial": self.is_ood_or_adversarial,
            "regime_note": self.regime_note,
        }


@dataclass
class MatryoshkaInferenceResult:
    """Result of single-pass sub-0.5 ms Matryoshka conformal evaluation."""
    prediction_set: List[int]
    top_candidate_128: int
    top_candidate_768: int
    sim_128_top1: float
    sim_768_top1: float
    u_aleatoric: float
    u_epistemic: float
    energy_tail_ratio: float
    geodesic_divergence_top1: float
    total_l2_norm: float
    non_conformity_scores: np.ndarray
    diagnostic_state: MatryoshkaDiagnosticState
    policy_action: VisualPolicyAction
    epistemic_status: EpistemicStatus
    latency_ms: float = 0.0
    chain_geodesic_divergence: Optional[float] = None
    reciprocal_rank_instability: Optional[float] = None
    explanation: str = ""

    def to_dict(self) -> Dict[str, Any]:
        res: Dict[str, Any] = {
            "prediction_set": list(self.prediction_set),
            "prediction_set_size": len(self.prediction_set),
            "top_candidate_128": int(self.top_candidate_128),
            "top_candidate_768": int(self.top_candidate_768),
            "sim_128_top1": round(self.sim_128_top1, 6),
            "sim_768_top1": round(self.sim_768_top1, 6),
            "u_aleatoric": round(self.u_aleatoric, 6),
            "u_epistemic": round(self.u_epistemic, 6),
            "energy_tail_ratio": round(self.energy_tail_ratio, 6),
            "geodesic_divergence_top1": round(self.geodesic_divergence_top1, 6),
            "total_l2_norm": round(self.total_l2_norm, 6),
            "diagnostic_state": self.diagnostic_state.value,
            "policy_action": self.policy_action.value,
            "epistemic_status": self.epistemic_status.value,
            "latency_ms": round(self.latency_ms, 4),
            "explanation": self.explanation,
        }
        if self.chain_geodesic_divergence is not None:
            res["chain_geodesic_divergence"] = round(self.chain_geodesic_divergence, 6)
        if self.reciprocal_rank_instability is not None:
            res["reciprocal_rank_instability"] = round(self.reciprocal_rank_instability, 6)
        return res


@dataclass
class MatryoshkaCalibrationReport:
    """Calibration audit report for Split Conformal Prediction (SCP), CRC, or gCRC."""
    calibration_mode: str
    alpha: float
    q_hat: float
    empirical_risk: float
    theoretical_upper_bound: float
    average_set_size: float
    singleton_rate: float
    abstention_rate: float
    num_calibration_samples: int
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "calibration_mode": self.calibration_mode,
            "alpha": round(self.alpha, 4),
            "q_hat": round(self.q_hat, 6),
            "empirical_risk": round(self.empirical_risk, 6),
            "theoretical_upper_bound": round(self.theoretical_upper_bound, 6),
            "average_set_size": round(self.average_set_size, 4),
            "singleton_rate": round(self.singleton_rate, 4),
            "abstention_rate": round(self.abstention_rate, 4),
            "num_calibration_samples": self.num_calibration_samples,
            "metadata": self.metadata,
        }
