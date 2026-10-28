"""ACRE Visual Perception & Schema Extraction Adapter.

Provides site-agnostic, neuro-symbolic extraction from visual documents,
web pages, and mobile/desktop UIs with conformal risk calibration.
"""

from src.acre.adapters.visual.contracts import (
    BoundingBox,
    VisualElement,
    UniversalPrimitiveType,
    TargetFieldContract,
    VisualPolicyAction,
    VisualExtractionDecision,
    VisualExtractionReport,
)
from src.acre.adapters.visual.primitives import UniversalTypeParser
from src.acre.adapters.visual.spatial import (
    AnisotropicSpectralState,
    BoxGabrielSpectralEngine,
    BoxGabrielTopology,
    SpatialLayoutEngine,
)
from src.acre.adapters.visual.embeddings import VisualEmbeddingEngine
from src.acre.adapters.visual.extractor import (
    VisualSchemaExtractor,
    REAL_ESTATE_SCHEMA,
)

__all__ = [
    "BoundingBox",
    "VisualElement",
    "UniversalPrimitiveType",
    "TargetFieldContract",
    "VisualPolicyAction",
    "VisualExtractionDecision",
    "VisualExtractionReport",
    "UniversalTypeParser",
    "AnisotropicSpectralState",
    "BoxGabrielSpectralEngine",
    "BoxGabrielTopology",
    "SpatialLayoutEngine",
    "VisualEmbeddingEngine",
    "VisualSchemaExtractor",
    "REAL_ESTATE_SCHEMA",
]
