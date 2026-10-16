"""Automated Unit and Integration Tests for Advanced ACRE & UI Intelligence (Experiments 10-17)."""

import math
import pytest
import torch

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
    RenderingStrategy,
)
from acre.retrieval_ui.composer import ComposedCard


class MockEmbeddingsProvider:
    """Fast deterministic mock for embeddings without loading full neural weights during unit tests."""
    def __init__(self, dim: int = 64) -> None:
        self.dim = dim

    def embed(self, texts, role="DOCUMENT"):
        return [[((hash(t) + i * 17) % 100) / 100.0 for i in range(self.dim)] for t in texts]

    def embed_queries(self, texts):
        return self.embed(texts, "QUERY")

    def embed_documents(self, texts):
        return self.embed(texts, "DOCUMENT")


def test_scene_graph_construction_and_validation():
    sg = SceneGraph(graph_id="sg_test", title="Test Screen")
    root = SceneNode(id="root", node_type="CONTAINER", label="Root Container")
    c1 = SceneNode(id="n1", node_type="COMPONENT", label="Metrics", component_id="metric_card", data={"val": 42})
    c2 = SceneNode(id="n2", node_type="COMPONENT", label="Chart", component_id="bar_chart", data={"series": [1, 2]})
    
    sg.add_node(root)
    sg.add_node(c1)
    sg.add_node(c2)
    sg.add_edge("root", "n1", "PARENT_OF")
    sg.add_edge("root", "n2", "PARENT_OF")
    sg.add_edge("n1", "n2", "DATA_FLOW_TO")

    valid, errs = sg.validate_integrity()
    assert valid is True
    assert len(errs) == 0
    assert len(sg.get_components()) == 2
    assert len(sg.get_data_flow_edges()) == 1

    summary = sg.to_summary_text()
    assert "metric_card" in summary
    assert "bar_chart" in summary

    clone = sg.clone("sg_test_copy")
    assert clone.graph_id == "sg_test_copy"
    assert len(clone.nodes) == 3


def test_decision_models_exp10():
    mock_provider = MockEmbeddingsProvider(dim=64)
    system = AdvancedDecisionSystem(embeddings_provider=mock_provider, dimensions=64)

    # 1. Slot batching
    batch_res = system.benchmark_slot_batching("Split 50 euro with Bob", batch_sizes=(1, 2, 4))
    assert 1 in batch_res
    assert 2 in batch_res
    assert 4 in batch_res
    assert batch_res[4]["batched_latency_ms"] >= 0

    # 2. Multi-head prediction
    mh_res = system.multi_head_prediction("Quick calculation 15% tip")
    assert "intent" in mh_res
    assert "urgency" in mh_res
    assert "mode" in mh_res
    assert mh_res["shared_forward_passes"] == 1

    # 3. Hierarchical decision
    hier_res = system.hierarchical_decision("Set an alarm for 7 AM tomorrow")
    assert isinstance(hier_res, HierarchicalDecisionResult)
    assert hier_res.role in ["TRANSACTION", "PRODUCTIVITY", "COMMUNICATION", "UTILITY"]
    assert hier_res.forward_passes == 1

    # 4. Retrieve and rerank
    rr_res = system.retrieve_and_rerank("Convert 100 USD to EUR", top_k=3)
    assert len(rr_res["retrieved_top_k"]) == 3
    assert rr_res["winner"] in rr_res["retrieved_top_k"]


def test_screen_rankers_exp11():
    card1 = ComposedCard(component_id="metric_card", title="Revenue", card_data={"value": 100}, source_text="query", confidence=0.9)
    card2 = ComposedCard(component_id="bar_chart", title="Sales by Region", card_data={"data": [10, 20]}, source_text="query", confidence=0.8)
    sg1 = build_scene_graph_from_cards([card1, card2], title="Candidate A")
    sg2 = build_scene_graph_from_cards([card1], title="Candidate B")

    # 1. Rule-based
    r_ranker = RuleBasedRanker()
    s1 = r_ranker.score(sg1)
    assert s1.valid is True
    assert 0.0 <= s1.total_score <= 1.0

    # 2. Constraint solver
    c_ranker = ConstraintSolverRanker()
    s_c = c_ranker.score(sg1)
    assert s_c.valid is True

    # 3. Dense similarity
    mock_provider = MockEmbeddingsProvider(dim=64)
    d_ranker = DenseSimilarityRanker(embeddings_provider=mock_provider, dimensions=64)
    s_d = d_ranker.score(sg1, "Show company revenue")
    assert s_d.valid is True

    # 4. Quality regression
    q_ranker = QualityRegressionRanker()
    s_q = q_ranker.score(sg1)
    assert 0.0 <= s_q.total_score <= 1.0

    # 5. Pairwise preference
    p_ranker = PairwisePreferenceRanker()
    ranked = p_ranker.rank_candidates([sg1, sg2], "Show revenue")
    assert len(ranked) == 2
    assert ranked[0][1] >= ranked[1][1]

    # 6. ACRE-assisted
    a_ranker = AcreAssistedRanker()
    s_a = a_ranker.score(sg1)
    assert s_a.valid is True


def test_ui_gnn_exp12():
    card = ComposedCard(component_id="metric_card", title="KPI", card_data={"val": 10}, source_text="query", confidence=0.9)
    sg = build_scene_graph_from_cards([card], title="GNN Test Screen")

    gnn_model = UiSceneGraphGnn(node_in_dim=16, hidden_dim=32)
    ranker = UiGnnRanker(model=gnn_model)

    score = ranker.score(sg)
    assert 0.0 <= score <= 1.0

    # Utility audit against rule-based
    baselines = {"rule_based": RuleBasedRanker()}
    audit = ranker.audit_utility([sg, sg], baselines)
    assert "gnn_avg_latency_ms" in audit
    assert "rule_avg_latency_ms" in audit
    assert audit["recommended"] is False


def test_world_model_exp13():
    card = ComposedCard(component_id="note", title="Scratchpad", card_data={"text": "Hello"}, source_text="query", confidence=0.9)
    sg = build_scene_graph_from_cards([card], title="Start Screen")
    
    state = UIState(
        state_id="state_0",
        active_screen=sg,
        pending_goals=["note_saved"],
    )
    
    # 1. Deterministic Simulator
    sim = DeterministicUiSimulator()
    action = UIAction(action_type="CLICK_BUTTON", target_node_id="btn_save", payload={"goal": "note_saved"})
    outcome = sim.step(state, action)
    assert outcome.task_completed is True
    assert outcome.reward == 1.0

    # 2. Learned Outcome Predictor
    predictor = LearnedOutcomePredictor()
    pred = predictor.predict_outcome(state, sg)
    assert 0.0 <= pred["p_task_completed"] <= 1.0
    assert 0.0 <= pred["p_user_correction"] <= 1.0

    # 3. Counterfactual Evaluator
    evaluator = CounterfactualEvaluator(predictor=predictor)
    winner, summary = evaluator.evaluate_candidates(state, [sg, sg.clone("cand_b")])
    assert winner is not None
    assert summary["evaluated_branches"] == 2

    # 4. Multi-Step UI Planner
    planner = MultiStepUiPlanner(simulator=sim)
    trajectory = planner.plan_workflow(state, ["Overview", "Detail", "Action"])
    assert len(trajectory) >= 1


def test_search_and_repair_exp14():
    card1 = ComposedCard(component_id="expense", title="Lunch", card_data={}, source_text="query", confidence=0.9)
    card2 = ComposedCard(component_id="expense", title="Lunch Duplicate", card_data={}, source_text="query", confidence=0.8)
    sg = build_scene_graph_from_cards([card1, card2], title="Broken Financial Screen")

    engine = SceneGraphRepairEngine()

    # Strategy 1: Regeneration
    res_regen = engine.repair_via_regeneration(sg)
    assert res_regen.success is True

    # Strategy 2: Rule-Based Repair
    res_rule = engine.repair_via_rules(sg)
    assert res_rule.success is True
    assert res_rule.steps_taken >= 1

    # Strategy 3: Retrieval-Based Repair
    res_retrieval = engine.repair_via_retrieval(sg)
    assert res_retrieval.success is True

    # Strategy 5: ACRE Guided Search
    res_acre = engine.repair_via_acre_search(sg)
    assert res_acre.success is True


def test_feedback_bandits_exp15():
    arms = ["comp_metric", "comp_chart", "comp_table"]

    # 1. Epsilon-Greedy
    eps_bandit = EpsilonGreedyBandit(arms=arms, epsilon=0.2)
    arm1 = eps_bandit.select_arm()
    assert arm1 in arms
    eps_bandit.update(arm1, 1.0)
    assert eps_bandit.counts[arm1] == 1

    # 2. LinUCB
    lin_bandit = LinUcbBandit(arms=arms, dim=4, alpha=1.0)
    arm2, score = lin_bandit.select_arm([1.0, 0.5, 0.0, 0.2])
    assert arm2 in arms
    lin_bandit.update(arm2, [1.0, 0.5, 0.0, 0.2], 1.5)

    # 3. Thompson Sampling
    ts_bandit = ThompsonSamplingBandit(arms=arms, dim=4)
    arm3 = ts_bandit.select_arm([0.5, 0.5, 0.5, 0.5])
    assert arm3 in arms
    ts_bandit.update(arm3, [0.5, 0.5, 0.5, 0.5], 0.8)

    # 4. Offline Policy Evaluator & Drift
    auditor = FeedbackPolicyAuditor()
    fb = InteractionFeedback(
        query="test query",
        chosen_arm="comp_metric",
        reward=1.0,
        context_vector=[1.0, 0.0, 0.0, 0.0],
        task_completed=True,
        user_corrected=False,
        is_valid=True,
        complexity=1.0,
    )
    auditor.log_interaction(fb)
    dr_eval = auditor.evaluate_offline_policy(lambda ctx: "comp_metric")
    assert dr_eval["sample_size"] == 1
    assert dr_eval["dr_value"] > 0

    reward = calculate_disaggregated_reward(task_completed=True, user_corrected=False, is_valid=True, complexity=1.0)
    assert reward > 0


def test_adaptive_compute_exp17():
    engine = AdaptiveComputeEngine()
    slots = [{"component_id": "metric_card"}, {"component_id": "bar_chart"}]

    # Monolithic
    res_mono = engine.render_monolithic("Query 1", slots)
    assert res_mono.strategy == RenderingStrategy.MONOLITHIC
    assert res_mono.ttfm_ms == res_mono.ttc_ms
    assert res_mono.layout_shifts == 0

    # Fast-Path Deferred
    res_fast = engine.render_fast_path_deferred("Query 1", slots)
    assert res_fast.strategy == RenderingStrategy.FAST_PATH_DEFERRED
    assert res_fast.ttfm_ms < res_fast.ttc_ms
    assert res_fast.layout_shifts >= 1

    # Progressive Stream
    res_prog = engine.render_progressive_stream("Query 1", slots)
    assert res_prog.strategy == RenderingStrategy.PROGRESSIVE_STREAM
    assert res_prog.ttfm_ms < res_prog.ttc_ms

    # ACRE Escalation Only
    res_acre = engine.render_acre_escalation_only("Query 1", slots, confidence_margins=[0.05, 0.25])
    assert res_acre.strategy == RenderingStrategy.ACRE_ESCALATION_ONLY

    # Speculative Gated
    res_spec = engine.render_speculative_gated("Query 1", slots)
    assert res_spec.strategy == RenderingStrategy.SPECULATIVE_GATED
    assert res_spec.layout_shifts == 0

    # Full comparative benchmark
    summary = engine.run_comparative_benchmark([
        ("Query A", slots, False, [0.30, 0.25]),
        ("Query B", slots, True, [0.04, 0.20]),
    ])
    assert "monolithic" in summary
    assert "fast_path_deferred" in summary
    assert "progressive_stream" in summary
    assert "acre_escalation_only" in summary
    assert "speculative_gated" in summary
