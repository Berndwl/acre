"""Advanced ACRE & UI Intelligence Research Modules (Experiments 10-17).

Provides modular, independent experimental frameworks for:
- Exp 10: Parallel & Hierarchical Decision Models
- Exp 11: Learned Screen Ranking
- Exp 12: UI Graph Neural Networks (GNN)
- Exp 13: UI World Models & Counterfactual Evaluation
- Exp 14: ACRE Search & Repair
- Exp 15: Advanced Feedback Learning & Contextual Bandits
- Exp 16: Global Ablations & Architecture Benchmark
- Exp 17: Adaptive Compute & Progressive Rendering
"""

from __future__ import annotations

try:
    from acre.advanced_ui.scene_graph import (
        SceneEdge,
        SceneGraph,
        SceneNode,
        build_scene_graph_from_cards,
    )
    from acre.advanced_ui.decision_models import (
        AdvancedDecisionSystem,
        HierarchicalDecisionResult,
        SlotCandidate,
        SEMANTIC_ROLES,
        ROLE_TO_FAMILIES,
        FAMILY_TO_COMPONENTS,
    )
    from acre.advanced_ui.screen_ranker import (
        AcreAssistedRanker,
        ConstraintSolverRanker,
        DenseSimilarityRanker,
        PairwisePreferenceRanker,
        QualityRegressionRanker,
        RuleBasedRanker,
        ScreenScore,
    )
    from acre.advanced_ui.ui_gnn import (
        GraphConvolutionLayer,
        UiGnnRanker,
        UiSceneGraphGnn,
        build_normalized_adjacency,
        extract_node_features,
    )
    from acre.advanced_ui.world_model import (
        CounterfactualEvaluator,
        DeterministicUiSimulator,
        LearnedOutcomePredictor,
        MultiStepUiPlanner,
        TransitionOutcome,
        UIAction,
        UIState,
    )
    from acre.advanced_ui.search_repair import (
        RepairAction,
        RepairResult,
        SceneGraphRepairEngine,
        SceneGraphRepairOperators,
        apply_action,
    )
    from acre.advanced_ui.feedback_bandits import (
        EpsilonGreedyBandit,
        FeedbackPolicyAuditor,
        InteractionFeedback,
        LinUcbBandit,
        ThompsonSamplingBandit,
        calculate_disaggregated_reward,
    )
    from acre.advanced_ui.adaptive_compute import (
        AdaptiveComputeEngine,
        AdaptiveRenderResult,
        RenderingEvent,
        RenderingStrategy,
    )
except ImportError:
    from src.acre.advanced_ui.scene_graph import (
        SceneEdge,
        SceneGraph,
        SceneNode,
        build_scene_graph_from_cards,
    )
    from src.acre.advanced_ui.decision_models import (
        AdvancedDecisionSystem,
        HierarchicalDecisionResult,
        SlotCandidate,
        SEMANTIC_ROLES,
        ROLE_TO_FAMILIES,
        FAMILY_TO_COMPONENTS,
    )
    from src.acre.advanced_ui.screen_ranker import (
        AcreAssistedRanker,
        ConstraintSolverRanker,
        DenseSimilarityRanker,
        PairwisePreferenceRanker,
        QualityRegressionRanker,
        RuleBasedRanker,
        ScreenScore,
    )
    from src.acre.advanced_ui.ui_gnn import (
        GraphConvolutionLayer,
        UiGnnRanker,
        UiSceneGraphGnn,
        build_normalized_adjacency,
        extract_node_features,
    )
    from src.acre.advanced_ui.world_model import (
        CounterfactualEvaluator,
        DeterministicUiSimulator,
        LearnedOutcomePredictor,
        MultiStepUiPlanner,
        TransitionOutcome,
        UIAction,
        UIState,
    )
    from src.acre.advanced_ui.search_repair import (
        RepairAction,
        RepairResult,
        SceneGraphRepairEngine,
        SceneGraphRepairOperators,
        apply_action,
    )
    from src.acre.advanced_ui.feedback_bandits import (
        EpsilonGreedyBandit,
        FeedbackPolicyAuditor,
        InteractionFeedback,
        LinUcbBandit,
        ThompsonSamplingBandit,
        calculate_disaggregated_reward,
    )
    from src.acre.advanced_ui.adaptive_compute import (
        AdaptiveComputeEngine,
        AdaptiveRenderResult,
        RenderingEvent,
        RenderingStrategy,
    )

__all__ = [
    "SceneEdge",
    "SceneGraph",
    "SceneNode",
    "build_scene_graph_from_cards",
    "AdvancedDecisionSystem",
    "HierarchicalDecisionResult",
    "SlotCandidate",
    "SEMANTIC_ROLES",
    "ROLE_TO_FAMILIES",
    "FAMILY_TO_COMPONENTS",
    "RuleBasedRanker",
    "ConstraintSolverRanker",
    "DenseSimilarityRanker",
    "QualityRegressionRanker",
    "PairwisePreferenceRanker",
    "AcreAssistedRanker",
    "ScreenScore",
    "GraphConvolutionLayer",
    "UiGnnRanker",
    "UiSceneGraphGnn",
    "build_normalized_adjacency",
    "extract_node_features",
    "DeterministicUiSimulator",
    "LearnedOutcomePredictor",
    "CounterfactualEvaluator",
    "MultiStepUiPlanner",
    "TransitionOutcome",
    "UIAction",
    "UIState",
    "RepairAction",
    "RepairResult",
    "SceneGraphRepairEngine",
    "SceneGraphRepairOperators",
    "apply_action",
    "EpsilonGreedyBandit",
    "LinUcbBandit",
    "ThompsonSamplingBandit",
    "FeedbackPolicyAuditor",
    "InteractionFeedback",
    "calculate_disaggregated_reward",
    "RenderingStrategy",
    "RenderingEvent",
    "AdaptiveRenderResult",
    "AdaptiveComputeEngine",
]
