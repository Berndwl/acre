"""ACRE Closed-Form Null-Space Memory Adapter.

Provides zero-forgetting, gradient-free online adaptation of bilinear decision heads
over frozen foundation-model embeddings (e.g., 256d EmbeddingGemma 2) with
statistical poisoning gating and Conformal Risk Control (CRC) invariance.
"""

from src.acre.adapters.memory.contracts import (
    GatingRegime,
    MemoryPolicyAction,
    CalibrationAnchor,
    CorrectionSample,
    GatingDiagnostics,
    ConformalThresholdStatus,
    MemoryUpdateReport,
)
from src.acre.adapters.memory.gating import PoisoningGate
from src.acre.adapters.memory.nullspace import NullSpaceMemoryAdapter

__all__ = [
    "GatingRegime",
    "MemoryPolicyAction",
    "CalibrationAnchor",
    "CorrectionSample",
    "GatingDiagnostics",
    "ConformalThresholdStatus",
    "MemoryUpdateReport",
    "PoisoningGate",
    "NullSpaceMemoryAdapter",
]
