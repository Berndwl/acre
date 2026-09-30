"""
Unit and Integration Tests for CR-LDT V6 Reasoners and Probes.
"""

import os
import pytest
import torch
import numpy as np

from src.models.incremental_belnap_reasoner import (
    IncrementalBelnapReasoner,
    SymbolicRule,
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
    belnap_join,
    belnap_meet,
)
from src.evaluation.v6_graph_generators import (
    generate_chain_graph,
    generate_conjunction_graph,
    generate_conflict_graph,
    generate_diamond_graph,
)
from src.playground.service import playground_service


def test_belnap_lattice_operators():
    # Join (information order)
    assert belnap_join(BELIEF_UNKNOWN, BELIEF_TRUE) == BELIEF_TRUE
    assert belnap_join(BELIEF_TRUE, BELIEF_TRUE) == BELIEF_TRUE
    assert belnap_join(BELIEF_TRUE, BELIEF_FALSE) == BELIEF_CONFLICT
    assert belnap_join(BELIEF_TRUE, BELIEF_CONFLICT) == BELIEF_CONFLICT

    # Meet (truth order)
    assert belnap_meet(BELIEF_TRUE, BELIEF_TRUE) == BELIEF_TRUE
    assert belnap_meet(BELIEF_TRUE, BELIEF_FALSE) == BELIEF_FALSE
    assert belnap_meet(BELIEF_UNKNOWN, BELIEF_TRUE) == BELIEF_UNKNOWN
    assert belnap_meet(BELIEF_CONFLICT, BELIEF_TRUE) == BELIEF_CONFLICT


def test_incremental_belnap_reasoner_chain():
    reasoner = IncrementalBelnapReasoner()
    reasoner.add_rule(SymbolicRule("r1", [("A", BELIEF_TRUE)], "B", BELIEF_TRUE))
    reasoner.add_rule(SymbolicRule("r2", [("B", BELIEF_TRUE)], "C", BELIEF_TRUE))

    reasoner.assert_evidence("A", BELIEF_TRUE)
    res = reasoner.forward_chain()
    assert res["beliefs"]["A"] == "TRUE"
    assert res["beliefs"]["B"] == "TRUE"
    assert res["beliefs"]["C"] == "TRUE"
    assert res["fixed_point"] is True


def test_incremental_belnap_reasoner_conjunction_and_unknown():
    reasoner = IncrementalBelnapReasoner()
    reasoner.add_rule(SymbolicRule("r1", [("A", BELIEF_TRUE), ("B", BELIEF_TRUE)], "C", BELIEF_TRUE))

    # A is TRUE, B is UNKNOWN -> C must remain UNKNOWN
    reasoner.assert_evidence("A", BELIEF_TRUE)
    res1 = reasoner.forward_chain()
    assert res1["beliefs"]["C"] == "UNKNOWN"

    # Now B is TRUE -> C resolves to TRUE
    reasoner.assert_evidence("B", BELIEF_TRUE)
    res2 = reasoner.forward_chain()
    assert res2["beliefs"]["C"] == "TRUE"


def test_incremental_belnap_reasoner_conflict():
    reasoner = IncrementalBelnapReasoner()
    reasoner.add_rule(SymbolicRule("r1", [("A", BELIEF_TRUE)], "C", BELIEF_TRUE))
    reasoner.add_rule(SymbolicRule("r2", [("B", BELIEF_TRUE)], "C", BELIEF_FALSE))

    reasoner.assert_evidence("A", BELIEF_TRUE)
    reasoner.assert_evidence("B", BELIEF_TRUE)
    res = reasoner.forward_chain()
    assert res["beliefs"]["C"] == "CONFLICT"


def test_crldt_h_neutralization_invariance():
    """Verify that zeroing or randomizing H does not alter CR-LDT V4.1 logical beliefs."""
    playground_service.initialize()
    core = playground_service.reasoner.reasoning_core

    N = 3
    D = core.hidden_dim
    device = playground_service.device

    edge_index = torch.tensor([[[0, 1], [1, 2]]], device=device)
    edge_type = torch.tensor([[0, 0]], device=device)
    edge_mask = torch.tensor([[True, True]], device=device)
    init_ev = torch.tensor([[[0., 1., 0., 0.], [1., 0., 0., 0.], [1., 0., 0., 0.]]], device=device)
    cands = torch.tensor([[0, 1, 2]], device=device)
    cmask = torch.ones(1, 3, dtype=torch.bool, device=device)

    h_trained = torch.randn(1, N, D, device=device)
    h_zeros = torch.zeros(1, N, D, device=device)
    h_random = torch.randn(1, N, D, device=device) * 50.0

    with torch.no_grad():
        out_trained = core(h_trained, edge_index, edge_type, edge_mask, init_ev, cands, cmask, num_steps=4)
        out_zeros = core(h_zeros, edge_index, edge_type, edge_mask, init_ev, cands, cmask, num_steps=4)
        out_random = core(h_random, edge_index, edge_type, edge_mask, init_ev, cands, cmask, num_steps=4)

    # Final beliefs must be identical
    assert torch.equal(out_trained["final_beliefs"], out_zeros["final_beliefs"])
    assert torch.equal(out_trained["final_beliefs"], out_random["final_beliefs"])
    assert torch.equal(out_trained["final_viability"], out_zeros["final_viability"])


def test_v6_csv_artifacts_exist():
    """Verify all 12 required result CSV files are generated and non-empty."""
    res_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "results", "cr_ldt_v6_learning_value"))
    expected_files = [
        "symbolic_control.csv",
        "ablation_results.csv",
        "hidden_state_probes.csv",
        "future_belief_prediction.csv",
        "rule_proposal.csv",
        "relevance_routing.csv",
        "semantic_noise.csv",
        "topology_generalization.csv",
        "entity_generalization.csv",
        "dynamic_world_scaling.csv",
        "hybrid_results.csv",
        "leakage_audit.csv",
    ]
    for fname in expected_files:
        fpath = os.path.join(res_dir, fname)
        assert os.path.exists(fpath), f"Missing artifact: {fname}"
        assert os.path.getsize(fpath) > 50, f"Artifact is unexpectedly empty: {fname}"
