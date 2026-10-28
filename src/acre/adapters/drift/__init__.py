"""ACRE Adapters: Drift Package.

Martingale-Driven Adaptive Conformal Risk Control (CRC) under Non-Stationary DOM / Document Drift:
- Log-space Simple Jumper Conformal Test Martingale (CTM) with Ville's inequality alarm.
- 256d Diagonal Mahalanobis & 64d RFF-MMD unsupervised drift estimation.
- Conformal PID Control for lambda_1, lambda_1^clar, and lambda_2.
- O(1) memory and sub-200 microsecond latency execution.
"""

from src.acre.adapters.drift.contracts import (
    AuditFeedback,
    ConformalPIDState,
    DriftDiagnosticState,
    DriftInferenceResult,
    DriftMetrics,
)
from src.acre.adapters.drift.controller import AdaptiveConformalPIDController
from src.acre.adapters.drift.martingale import ConformalTestMartingale
from src.acre.adapters.drift.statistics import UnsupervisedDriftEstimator

__all__ = [
    "AdaptiveConformalPIDController",
    "AuditFeedback",
    "ConformalPIDState",
    "ConformalTestMartingale",
    "DriftDiagnosticState",
    "DriftInferenceResult",
    "DriftMetrics",
    "UnsupervisedDriftEstimator",
]
