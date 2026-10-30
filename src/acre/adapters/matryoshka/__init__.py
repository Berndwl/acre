"""ACRE Matryoshka Subspace Energy & Geodesic Conformal Uncertainty Adapter.

Provides zero-overhead decomposition of aleatoric vs. epistemic uncertainty,
Out-of-Distribution (OOD) & adversarial detection via the Subspace Energy Spectrum,
scale-specific damped Centroid & Cholesky whitening, and Split Conformal Prediction (SCP)
and Conformal Risk Control (CRC / gCRC) over nested Matryoshka spheres S^{127}..S^{767}.
"""

from src.acre.adapters.matryoshka.contracts import (
    MATRYOSHKA_SCALES,
    MatryoshkaDiagnosticState,
    WhiteningMode,
    SubspaceEnergySpectrum,
    MatryoshkaInferenceResult,
    MatryoshkaCalibrationReport,
)
from src.acre.adapters.matryoshka.whitening import MatryoshkaWhitener
from src.acre.adapters.matryoshka.injection import InjectionProbe, InjectionVerdict, TransformerInjectionDetector
from src.acre.adapters.matryoshka.estimator import (
    extract_subspace_energy_spectrum,
    MatryoshkaConformalEstimator,
)

__all__ = [
    "MATRYOSHKA_SCALES",
    "MatryoshkaDiagnosticState",
    "WhiteningMode",
    "SubspaceEnergySpectrum",
    "MatryoshkaInferenceResult",
    "MatryoshkaCalibrationReport",
    "MatryoshkaWhitener",
    "extract_subspace_energy_spectrum",
    "MatryoshkaConformalEstimator",
    "InjectionProbe",
    "InjectionVerdict",
    "TransformerInjectionDetector",
]
