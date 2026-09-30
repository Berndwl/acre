"""
Unit Test Suite for CR-LDT V7: Learned Structure Discovery + Symbolic Verification.

Validates:
1. Epistemic status semantics and immutability.
2. Logical contradiction detection against active beliefs.
3. Historical counterexample search & falsification.
4. Value of Information (VOI) ranking.
5. Neural proposers (Dedicated, Recurrent, Embedding).
6. Hybrid discovery pipeline and FPR* safety guarantees.
"""

import pytest
import numpy as np
import torch

from src.discovery.types import (
    EpistemicStatus,
    HypothesisType,
    VerificationMode,
    ConfidenceScores,
    HypothesisRecord,
    ConditionalBeliefRecord,
)
from src.discovery.hypothesis_verifier import HypothesisVerifier
from src.discovery.learned_proposer import (
    DedicatedRelationProposer,
    RecurrentGraphProposer,
    StructureProposerEngine,
)
from src.discovery.benchmarks import (
    generate_missing_edge_graph,
    generate_semantic_domains_benchmark,
    generate_counterfactual_benchmark,
)
from src.discovery.hybrid_pipeline import (
    HybridDiscoveryPipeline,
    np_deterministic_vector,
)
from src.models.incremental_belnap_reasoner import (
    IncrementalBelnapReasoner,
    SymbolicRule,
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
)


def test_epistemic_status_properties():
    """Validates epistemic status definitions and confidence container."""
    hyp = HypothesisRecord(
        id="hyp_001",
        hypothesis_type=HypothesisType.CAUSAL_RELATION,
        subject="service_a",
        target="service_b",
        relation_name="IMPLIES",
        confidences=ConfidenceScores(semantic_confidence=0.85, relation_confidence=0.90),
    )
    assert hyp.status == EpistemicStatus.HYPOTHESIZED
    assert hyp.confidences.semantic_confidence == 0.85
    assert hyp.value_of_information == 0.0


def test_logical_contradiction_detection():
    """Hypothesis directly contradicting active facts is marked CONTRADICTED."""
    verifier = HypothesisVerifier()
    hyp = HypothesisRecord(
        id="hyp_contra",
        hypothesis_type=HypothesisType.CAUSAL_RELATION,
        subject="valve_open",
        target="pressure_low",
        relation_name="IMPLIES",
        polarity=True,
    )
    # Active facts: valve_open is TRUE, but pressure_low is FALSE!
    current_evidence = {
        "valve_open": BELIEF_TRUE,
        "pressure_low": BELIEF_FALSE,
    }
    res = verifier.verify_hypothesis(hyp, current_evidence=current_evidence)
    assert res.status == EpistemicStatus.CONTRADICTED
    assert res.verification_mode == VerificationMode.LOGICAL
    assert "Direct contradiction" in res.verification_notes


def test_historical_counterexample_falsification():
    """Hypothesis with counterexamples in historical worlds is REJECTED."""
    verifier = HypothesisVerifier(min_empirical_support=2, max_tolerated_counterexamples=0)

    # Register 3 historical worlds
    verifier.register_historical_world({"pump_on": BELIEF_TRUE, "flow_active": BELIEF_TRUE})
    verifier.register_historical_world({"pump_on": BELIEF_TRUE, "flow_active": BELIEF_TRUE})
    # World 3 is a counterexample: pump is ON, but flow is FALSE (e.g. pipe blockage)
    verifier.register_historical_world({"pump_on": BELIEF_TRUE, "flow_active": BELIEF_FALSE})

    hyp = HypothesisRecord(
        id="hyp_pump_flow",
        hypothesis_type=HypothesisType.CAUSAL_RELATION,
        subject="pump_on",
        target="flow_active",
        relation_name="IMPLIES",
        polarity=True,
    )

    res = verifier.verify_hypothesis(hyp, current_evidence={"pump_on": BELIEF_TRUE})
    assert res.status == EpistemicStatus.REJECTED
    assert res.verification_mode == VerificationMode.COUNTEREXAMPLE
    assert res.confidences.counterexample_count == 1
    assert res.confidences.support_count == 2


def test_empirical_verification_success():
    """Hypothesis with adequate historical support and zero counterexamples is VERIFIED."""
    verifier = HypothesisVerifier(min_empirical_support=2, max_tolerated_counterexamples=0)

    verifier.register_historical_world({"switch_closed": BELIEF_TRUE, "lamp_lit": BELIEF_TRUE})
    verifier.register_historical_world({"switch_closed": BELIEF_TRUE, "lamp_lit": BELIEF_TRUE})

    hyp = HypothesisRecord(
        id="hyp_switch_lamp",
        hypothesis_type=HypothesisType.CAUSAL_RELATION,
        subject="switch_closed",
        target="lamp_lit",
        relation_name="IMPLIES",
        polarity=True,
    )

    res = verifier.verify_hypothesis(hyp, current_evidence={"switch_closed": BELIEF_TRUE})
    assert res.status == EpistemicStatus.VERIFIED
    assert res.verification_mode == VerificationMode.HISTORICAL
    assert res.confidences.support_count == 2
    assert res.confidences.counterexample_count == 0


def test_value_of_information_computation():
    """VOI calculates how many UNKNOWN downstream beliefs would be unlocked."""
    verifier = HypothesisVerifier()

    # Base rule: B -> C
    rules = [
        SymbolicRule("r1", [("node_b", BELIEF_TRUE)], "node_c", BELIEF_TRUE),
        SymbolicRule("r2", [("node_c", BELIEF_TRUE)], "node_d", BELIEF_TRUE),
    ]
    # Evidence: node_a is TRUE. But there is a missing link node_a -> node_b!
    evidence = {"node_a": BELIEF_TRUE}

    # Hypothesis 1: node_a -> node_b (unlocks B, C, D -> VOI = 3)
    hyp_bridge = HypothesisRecord(
        id="hyp_bridge",
        hypothesis_type=HypothesisType.CAUSAL_RELATION,
        subject="node_a",
        target="node_b",
        relation_name="IMPLIES",
        polarity=True,
    )
    # Hypothesis 2: node_a -> node_unrelated (unlocks only unrelated -> VOI = 1)
    hyp_isolated = HypothesisRecord(
        id="hyp_iso",
        hypothesis_type=HypothesisType.CAUSAL_RELATION,
        subject="node_a",
        target="node_unrelated",
        relation_name="IMPLIES",
        polarity=True,
    )

    voi_bridge = verifier.compute_value_of_information(hyp_bridge, rules, evidence)
    voi_iso = verifier.compute_value_of_information(hyp_isolated, rules, evidence)

    assert voi_bridge == 3.0
    assert voi_iso == 1.0

    ranked = verifier.rank_hypotheses_by_voi([hyp_isolated, hyp_bridge], rules, evidence)
    assert ranked[0].id == "hyp_bridge"


def test_dedicated_and_recurrent_proposer_shapes():
    """Validates neural proposers output probabilities in [0, 1]."""
    proposer_d = DedicatedRelationProposer(in_dim=64, hidden_dim=64)
    u = torch.randn(1, 64)
    v = torch.randn(1, 64)
    score_d = proposer_d(u, v)
    assert score_d.shape == (1, 1)
    assert 0.0 <= score_d.item() <= 1.0

    proposer_e = RecurrentGraphProposer(in_dim=64, hidden_dim=64, num_hops=2)
    node_embs = torch.randn(1, 4, 64)
    edge_index = torch.tensor([[[0, 1], [1, 2]]], dtype=torch.long)
    edge_mask = torch.tensor([[True, True]], dtype=torch.bool)
    ctx = proposer_e(node_embs, edge_index, edge_mask)
    assert ctx.shape == (1, 4, 64)


def test_hybrid_pipeline_zero_fpr_guarantee():
    """Hybrid pipeline with symbolic verification guarantees 0% FPR*."""
    pipeline = HybridDiscoveryPipeline()
    # Register historical worlds
    pipeline.verifier.register_historical_world({"entity_00": BELIEF_TRUE, "entity_01": BELIEF_TRUE})
    pipeline.verifier.register_historical_world({"entity_00": BELIEF_TRUE, "entity_01": BELIEF_TRUE})

    spec = generate_missing_edge_graph(total_nodes=5, hide_ratio=0.5, seed=42)

    # In verified_only mode, only verified hypotheses become rules
    res_verified = pipeline.run_cycle(spec, proposer_system="System C (EmbeddingRetrieval)", acceptance_mode="verified_only")
    assert res_verified.false_promotion_rate == 0.0
    assert res_verified.unsupported_deduction_rate == 0.0


def test_conditional_assumption_tracking():
    """Unverified hypotheses produce ConditionalBeliefRecords with explicit assumptions."""
    pipeline = HybridDiscoveryPipeline()
    spec = generate_missing_edge_graph(total_nodes=4, hide_ratio=0.5, seed=42)

    res = pipeline.run_cycle(spec, proposer_system="System D (Dedicated)", acceptance_mode="conditional")
    if res.conditional_beliefs:
        for ent, rec in res.conditional_beliefs.items():
            assert rec.is_conditional is True
            assert len(rec.required_assumptions) > 0
            assert "Derived assuming" in rec.proof_tree
