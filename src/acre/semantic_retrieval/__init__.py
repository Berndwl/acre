"""ACRE Semantic Retrieval Package (Phase 4).

Modules:
- context: SemanticEmbeddingContext, SharedEmbeddingManager, EmbeddingInstrumentationMetrics.
- sparse_lexical: LexicalSparseEngine, BM25SparseRetriever, AdversarialNegationGate.
- lightweight_encoder: LinearSemanticProjector, EncoderBenchmarkRecord.
- hybrid_router: AdaptiveCascadeRetriever, HybridCandidate.
- advanced_extractor: AdvancedSchemaGuidedExtractor.
- session_cache: MultiTurnSemanticSession, ConversationalTurn.
- query_classifier: QueryUnderstandingClassifier, ProcessingTier.
- speculative_renderer: SpeculativeRenderer, SpeculativeRenderDirective.
- adaptive_pipeline_v4: AdaptivePipelineV4, PipelineVariant.
"""

from acre.semantic_retrieval.context import (
    SemanticEmbeddingContext,
    SharedEmbeddingManager,
    EmbeddingInstrumentationMetrics,
)
from acre.semantic_retrieval.sparse_lexical import (
    LexicalSparseEngine,
    BM25SparseRetriever,
    AdversarialNegationGate,
)
from acre.semantic_retrieval.hybrid_router import (
    AdaptiveCascadeRetriever,
    HybridCandidate,
    AdaptiveRetrievalOutcome,
)
from acre.semantic_retrieval.advanced_extractor import (
    AdvancedSchemaGuidedExtractor,
)
from acre.semantic_retrieval.session_cache import (
    MultiTurnSemanticSession,
    ConversationalTurn,
)
from acre.semantic_retrieval.query_classifier import (
    QueryUnderstandingClassifier,
    ProcessingTier,
)
from acre.semantic_retrieval.speculative_renderer import (
    SpeculativeRenderer,
    SpeculativeState,
)
from acre.semantic_retrieval.adaptive_pipeline_v4 import (
    AdaptivePipelineV4,
    PipelineVariant,
    Phase4PipelineResult,
)

__all__ = [
    "SemanticEmbeddingContext",
    "SharedEmbeddingManager",
    "EmbeddingInstrumentationMetrics",
    "LexicalSparseEngine",
    "BM25SparseRetriever",
    "AdversarialNegationGate",
    "AdaptiveCascadeRetriever",
    "HybridCandidate",
    "AdaptiveRetrievalOutcome",
    "AdvancedSchemaGuidedExtractor",
    "MultiTurnSemanticSession",
    "ConversationalTurn",
    "QueryUnderstandingClassifier",
    "ProcessingTier",
    "SpeculativeRenderer",
    "SpeculativeState",
    "AdaptivePipelineV4",
    "PipelineVariant",
    "Phase4PipelineResult",
]
