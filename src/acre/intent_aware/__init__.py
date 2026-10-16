"""ACRE Intent-Aware Generative UI Architecture (Phase 2).

Provides an end-to-end framework for:
- Intent and exact entity extraction with temporal resolution
- Schema-guided retrieval and deterministic prop binding with provenance
- Multi-intent decomposition and typed scene graph composition
- ACRE search, repair, and margin arbitration
- UI World Model multi-step simulation and counterfactual evaluation
- Conversational feedback correction and non-destructive re-binding
- Adaptive pipeline routing (Fast, Intermediate, Complex, Fallback)
"""

from acre.intent_aware.arbitration_repair import (
    ArbitrationDecision,
    IntentAwareArbitrator,
    RepairResult,
)
from acre.intent_aware.binder import (
    BoundPropsResult,
    IntentPropsBinder,
)
from acre.intent_aware.catalog_contracts import (
    INTENT_AWARE_COMPONENT_CATALOG,
    ComponentPropContract,
    ComponentSchema,
    RetrievalStrategy,
    SchemaGuidedRetriever,
)
from acre.intent_aware.composition import (
    ComposedScreenResult,
    MultiIntentComposer,
)
from acre.intent_aware.dataset import (
    ADVERSARIAL_ROBUSTNESS_SUITE,
    MANDATORY_E2E_SUITE,
    MULTI_INTENT_SCALING_SUITE,
    BenchmarkTestCase,
    get_full_evaluation_dataset,
)
from acre.intent_aware.extractors import (
    BaseExtractor,
    ConstrainedLlmExtractor,
    EmbeddingSlotMatcher,
    HybridAdaptiveExtractor,
    RuleBasedExtractor,
    SchemaGuidedExtractor,
    SequenceLabelingExtractor,
)
from acre.intent_aware.feedback_correction import (
    CorrectionRecord,
    FeedbackCorrectionEngine,
)
from acre.intent_aware.pipeline import (
    AdaptiveIntentPipeline,
    PipelineResult,
    PipelineRoute,
    RoutePolicy,
)
from acre.intent_aware.schemas import (
    ActionMode,
    BoundProp,
    EntityValue,
    IntentCategory,
    IntentExtractionResult,
)
from acre.intent_aware.temporal import (
    TemporalResolutionResult,
    TemporalResolver,
)
from acre.intent_aware.world_model import (
    ActionType,
    CounterfactualCandidate,
    TransitionOutcome,
    UIAction,
    UIWorkflowState,
    UIWorldModel,
    WorkflowStep,
)

__all__ = [
    # Schemas
    "ActionMode",
    "IntentCategory",
    "EntityValue",
    "ComponentPropContract",
    "ComponentSchema",
    "BoundProp",
    "IntentExtractionResult",
    # Temporal
    "TemporalResolutionResult",
    "TemporalResolver",
    # Catalog & Retrieval
    "INTENT_AWARE_COMPONENT_CATALOG",
    "RetrievalStrategy",
    "SchemaGuidedRetriever",
    # Extractors
    "BaseExtractor",
    "RuleBasedExtractor",
    "EmbeddingSlotMatcher",
    "SchemaGuidedExtractor",
    "SequenceLabelingExtractor",
    "ConstrainedLlmExtractor",
    "HybridAdaptiveExtractor",
    # Binder
    "BoundPropsResult",
    "IntentPropsBinder",
    # Composition
    "ComposedScreenResult",
    "MultiIntentComposer",
    # Arbitration & Repair
    "ArbitrationDecision",
    "RepairResult",
    "IntentAwareArbitrator",
    # Feedback
    "CorrectionRecord",
    "FeedbackCorrectionEngine",
    # World Model
    "WorkflowStep",
    "ActionType",
    "UIWorkflowState",
    "UIAction",
    "TransitionOutcome",
    "CounterfactualCandidate",
    "UIWorldModel",
    # Pipeline
    "PipelineRoute",
    "RoutePolicy",
    "PipelineResult",
    "AdaptiveIntentPipeline",
    # Dataset
    "BenchmarkTestCase",
    "MANDATORY_E2E_SUITE",
    "MULTI_INTENT_SCALING_SUITE",
    "ADVERSARIAL_ROBUSTNESS_SUITE",
    "get_full_evaluation_dataset",
]
