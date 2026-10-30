"""ACRE Paraconsistent Four-Valued Belnap-Dunn & Polarized Bilinear Reconciliation Adapter.

Implements Deep Research Direction #20 & Phase 1.1 (#3 HallucinationFirewall API):
- Rectangular Interlaced Bilattice B = ([0, 1]^2, <=_t, <=_k) and De Morgan Triplets (T, S, ~_s)
- Hybrid Diagonal + Low-Rank Polarized Bilinear Head (Phi: 74,247 parameters < 150,000 budget)
- Differentiable Multi-Source T-Norm / T-Conorm Aggregation & Dempster's Conflict Mass E_glut
- Relevance-Gated Log-Product Aggregation (immune to the N-source confounder effect)
- Zero-Shot Contrastive Negative De-Projection (Gram-Schmidt & Oblique LEACE) for Type I & Type II Distractors
- Optional fine-tuned cross-encoder per-source judge (CrossEncoderBelnapJudge) feeding the same aggregation
- Proper Scoring Rule (4-state Brier) Calibration & Split Conformal Prediction quantile q_hat
- 4-Valued Operational RAG Controller routing (AFFIRMATIVE_GENERATION, CORRECTIVE_REFUTATION,
  CONFLICT_EXPOSURE, EPISTEMIC_ABSTENTION) integrated with EpistemicReasoner.
"""

from src.acre.adapters.reconciliation.contracts import (
    BelnapAtom,
    RAGControllerAction,
    TNormFamily,
    DeprojectionMode,
    apply_tnorm_pair,
    apply_tconorm_pair,
    BelnapProbabilityPartition,
    BelnapCoordinate,
    SourcePassageEvaluation,
    BelnapVerificationResult,
    LossBreakdown,
    BelnapCalibrationReport,
)
from src.acre.adapters.reconciliation.deprojection import ContrastiveSubspaceDeprojector
from src.acre.adapters.reconciliation.judge import CrossEncoderBelnapJudge
from src.acre.adapters.reconciliation.projector import PolarizedBelnapProjector

__all__ = [
    "BelnapAtom",
    "RAGControllerAction",
    "TNormFamily",
    "DeprojectionMode",
    "apply_tnorm_pair",
    "apply_tconorm_pair",
    "BelnapProbabilityPartition",
    "BelnapCoordinate",
    "SourcePassageEvaluation",
    "BelnapVerificationResult",
    "LossBreakdown",
    "BelnapCalibrationReport",
    "ContrastiveSubspaceDeprojector",
    "PolarizedBelnapProjector",
    "CrossEncoderBelnapJudge",
]
