"""Retrieval-First Generative UI Package for ACRE."""

from src.acre.retrieval_ui.arbitrator import AcreUiArbitrator, ArbitrationDecision
from src.acre.retrieval_ui.components import ALL_COMPONENTS, ATOMIC_COMPONENTS, COMPOSITE_PATTERNS, ComponentSpec
from src.acre.retrieval_ui.composer import ComposedCard, ComposedLayout, DeterministicComposer
from src.acre.retrieval_ui.decomposer import DecompositionResult, IntentSpan, MultiIntentDecomposer
from src.acre.retrieval_ui.engine import RetrievalUiEngine
from src.acre.retrieval_ui.feedback import FeedbackMemoryStore
from src.acre.retrieval_ui.retriever import ComponentRetriever, RetrievalResult, RetrievedCandidate

__all__ = [
    "AcreUiArbitrator",
    "ArbitrationDecision",
    "ALL_COMPONENTS",
    "ATOMIC_COMPONENTS",
    "COMPOSITE_PATTERNS",
    "ComponentSpec",
    "ComposedCard",
    "ComposedLayout",
    "DeterministicComposer",
    "DecompositionResult",
    "IntentSpan",
    "MultiIntentDecomposer",
    "RetrievalUiEngine",
    "FeedbackMemoryStore",
    "ComponentRetriever",
    "RetrievalResult",
    "RetrievedCandidate",
]
