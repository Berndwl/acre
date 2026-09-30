"""
Unit Test Suite for CR-LDT V8: Causal Structure Discovery, Falsification & Active Learning.

Validates:
1. Formal causal epistemic types, verification levels, and evidence ledger.
2. System G (Statistical Causal Baseline): confounding, colliders, and interventional effects.
3. Causal benchmark generators and identifiability tagging.
4. Symbolic VOI engine, branch simulation, and question selection.
5. Active learning loop under verification budgets.
6. Recurrence deep dive and depth scaling.
"""

import pytest
import numpy as np
import torch

from src.causal_discovery.types import (
    EpistemicStatus,
    HypothesisType,
    VerificationLevel,
    IdentifiabilityStatus,
    EvidenceLedger,
    CausalHypothesisRecord,
    DisaggregatedFPR,
)
from src.causal_discovery.statistical_baseline import StatisticalCausalBaseline
from src.causal_discovery.causal_benchmarks import (
    generate_correlation_vs_causation_cases,
    generate_confounding_cases,
    generate_collider_cases,
    generate_chain_vs_fork_vs_collider_cases,
    generate_counterfactual_scm_benchmark,
    generate_anti_shortcut_dataset,
    generate_realistic_microworlds,
)
from src.causal_discovery.causal_voi import (
    SymbolicVOIEngine,
    ActiveLearningCausalLoop,
)
from src.causal_discovery.causal_recurrence import RecurrenceStudyRunner
from src.models.incremental_belnap_reasoner import (
    SymbolicRule,
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
)


def test_v8_epistemic_types_and_ledger():
    """Validates epistemic status definitions and evidence ledger schema."""
    ledger = EvidenceLedger(
        observational_support=1000,
        observational_counterexamples=0,
        interventional_support=50,
        interventional_counterexamples=0,
        confounders_considered=["rain"],
        model_confidence=0.92,
        identifiability_status=IdentifiabilityStatus.IDENTIFIABLE,
        verification_level=VerificationLevel.CAUSALLY_SUPPORTED,
    )

    hyp = CausalHypothesisRecord(
        id="hyp_causal_01",
        hypothesis_type=HypothesisType.CAUSAL_HYPOTHESIS,
        subject="valve_open",
        target="pressure_drop",
        status=EpistemicStatus.EMPIRICALLY_SUPPORTED,
        ledger=ledger,
    )

    assert hyp.status == EpistemicStatus.EMPIRICALLY_SUPPORTED
    assert hyp.ledger.verification_level == VerificationLevel.CAUSALLY_SUPPORTED
    assert hyp.ledger.observational_support == 1000
    assert hyp.ledger.interventional_support == 50


def test_system_g_confounding_detection():
    """System G detects that correlation between umbrellas and wet_roads is confounded by rain."""
    spec = generate_correlation_vs_causation_cases(n_samples=600, seed=42)
    stat = StatisticalCausalBaseline()

    is_conf, conf_name, raw_mi, cmi = stat.test_confounding(
        spec.observational_samples, "umbrellas", "wet_roads", ["rain"]
    )

    assert is_conf is True
    assert conf_name == "rain"
    assert raw_mi > 0.05  # Strong correlation unconditionally
    assert cmi < raw_mi * 0.25 # Vanishes conditional on rain!


def test_system_g_collider_detection():
    """System G detects collider structure A -> C <- B (independent unconditionally, dependent given C)."""
    spec = generate_collider_cases(n_samples=800, seed=42)
    stat = StatisticalCausalBaseline()

    is_col, raw_mi, cmi = stat.test_collider(
        spec.observational_samples, "talent_a", "luck_b", "celebrity_c"
    )

    assert is_col is True
    assert raw_mi < 0.02  # Independent unconditionally
    assert cmi > raw_mi   # Dependent given collider C


def test_system_g_interventional_direction():
    """System G uses do(X) vs do(Y) to isolate true causal direction."""
    spec = generate_correlation_vs_causation_cases(n_samples=300, seed=42)
    stat = StatisticalCausalBaseline()

    eff_u_w, eff_w_u, direction = stat.evaluate_interventions(
        spec.interventional_samples, "umbrellas", "wet_roads"
    )

    # Neither causes the other under intervention!
    assert direction == "NONE"
    assert abs(eff_u_w) < 0.10
    assert abs(eff_w_u) < 0.10


def test_chain_fork_collider_identifiability():
    """Verifies that Chain and Fork are tagged UNIDENTIFIABLE from observational data alone."""
    matched = generate_chain_vs_fork_vs_collider_cases(seed=42)

    assert matched["chain"].identifiability == IdentifiabilityStatus.UNIDENTIFIABLE
    assert matched["fork"].identifiability == IdentifiabilityStatus.UNIDENTIFIABLE
    assert matched["collider"].identifiability == IdentifiabilityStatus.IDENTIFIABLE


def test_branch_simulation_and_voi():
    """Branch simulation computes impact_true, impact_false, and deterministic VOI."""
    engine = SymbolicVOIEngine()

    # Known rule: B -> C -> D
    rules = [
        SymbolicRule("r1", [("node_b", BELIEF_TRUE)], "node_c", BELIEF_TRUE),
        SymbolicRule("r2", [("node_c", BELIEF_TRUE)], "node_d", BELIEF_TRUE),
    ]
    evidence = {"node_a": BELIEF_TRUE}

    # Hypothesis: node_a -> node_b (unlocks B, C, D)
    hyp = CausalHypothesisRecord(
        id="hyp_bridge",
        hypothesis_type=HypothesisType.CAUSAL_HYPOTHESIS,
        subject="node_a",
        target="node_b",
        polarity=True,
        ledger=EvidenceLedger(model_confidence=0.80),
    )

    res = engine.simulate_branch(hyp, rules, evidence, [hyp])

    assert res.impact_if_true == 3 # node_b, node_c, node_d
    assert res.deterministic_voi == 3.0
    assert res.expected_voi > 0.0


def test_active_learning_loop():
    """Active learning loop successfully reduces graph uncertainty within query budget."""
    voi_engine = SymbolicVOIEngine()
    loop = ActiveLearningCausalLoop(voi_engine=voi_engine)

    # 4 hypotheses bridging nodes
    hyps = [
        CausalHypothesisRecord(id="h1", hypothesis_type=HypothesisType.CAUSAL_HYPOTHESIS, subject="a", target="b", ledger=EvidenceLedger(model_confidence=0.7)),
        CausalHypothesisRecord(id="h2", hypothesis_type=HypothesisType.CAUSAL_HYPOTHESIS, subject="b", target="c", ledger=EvidenceLedger(model_confidence=0.8)),
        CausalHypothesisRecord(id="h3", hypothesis_type=HypothesisType.CAUSAL_HYPOTHESIS, subject="c", target="d", ledger=EvidenceLedger(model_confidence=0.9)),
    ]
    ground_truth = {("a", "b"), ("b", "c"), ("c", "d")}
    initial_rules = []
    initial_evidence = {"a": BELIEF_TRUE}
    targets = ["b", "c", "d"]

    res = loop.run_budget_experiment(
        candidate_hypotheses=hyps,
        ground_truth_edges=ground_truth,
        initial_rules=initial_rules,
        initial_evidence=initial_evidence,
        target_entities=targets,
        budget=3,
        strategy="highest_voi",
    )

    assert res["queries_used"] == 3
    assert res["final_resolved"] == 3
    assert res["uncertainty_trajectory"][-1] == 0


def test_recurrence_depth_study():
    """Recurrence runner generates matched task data and evaluates depth scaling."""
    runner = RecurrenceStudyRunner(device="cpu")
    pw_data = runner.generate_task_data(task_type="pairwise", num_graphs=5)
    assert len(pw_data) == 5
    assert "node_embs" in pw_data[0]

    scaling = runner.evaluate_depth_scaling(pw_data, depths=[1, 2])
    assert len(scaling) == 2
    assert "accuracy" in scaling[0]
