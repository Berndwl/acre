"""
Unit tests for CR-LDT v2.1 (ContrastiveLatticeReasonerV21).
"""

import pytest
import random
import torch
from src.models import build_model
from src.data.graph_deduction import (
    generate_implication_chain_problem,
    collate_graph_deduction_batch,
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
)


def test_v21_forward_and_shapes():
    rng = random.Random(42)
    prob = generate_implication_chain_problem(rng, "p1", depth=3, num_entities=8)
    batch = collate_graph_deduction_batch([prob], embed_dim=64)

    model = build_model("lattice_v21", input_dim=64, hidden_dim=64, num_recurrent_steps=4)

    out = model(
        entity_embeddings=batch["entity_embeddings"],
        edge_index=batch["edge_index"],
        edge_type=batch["edge_type"],
        edge_mask=batch["edge_mask"],
        initial_evidence=batch["initial_evidence"],
        candidate_entities=batch["candidate_entities"],
        candidate_mask=batch["candidate_mask"],
        num_steps=4,
    )

    assert "final_viability" in out
    assert "final_belief_probs" in out
    assert "trajectory_belief_probs" in out
    assert out["final_belief_probs"].shape == (1, 8, 4)
    assert out["trajectory_belief_probs"].shape == (1, 5, 8, 4)


def test_v21_evidence_preservation_large_t():
    rng = random.Random(123)
    prob = generate_implication_chain_problem(rng, "p_ev", depth=4, num_entities=10)
    batch = collate_graph_deduction_batch([prob], embed_dim=64)

    model = build_model("lattice_v21", input_dim=64, hidden_dim=64, num_recurrent_steps=4)
    ev_true_mask = batch["initial_evidence"][0, :, BELIEF_TRUE] > 0.5
    assert ev_true_mask.any(), "Expected at least one direct evidence entity"

    # Run for T = 32 and T = 64
    for T in [16, 32, 64]:
        out = model(
            entity_embeddings=batch["entity_embeddings"],
            edge_index=batch["edge_index"],
            edge_type=batch["edge_type"],
            edge_mask=batch["edge_mask"],
            initial_evidence=batch["initial_evidence"],
            candidate_entities=batch["candidate_entities"],
            candidate_mask=batch["candidate_mask"],
            num_steps=T,
            clamp_evidence=True,
        )
        traj_b = out["trajectory_belief_probs"][0]  # [T+1, N, 4]
        # Direct evidence should remain TRUE (or CONFLICT), never drop to UNKNOWN
        for t in range(T + 1):
            assert (traj_b[t, ev_true_mask, BELIEF_UNKNOWN] == 0.0).all()
            assert (traj_b[t, ev_true_mask, BELIEF_TRUE] + traj_b[t, ev_true_mask, BELIEF_CONFLICT] >= 0.999).all()


def test_v21_monotonicity():
    rng = random.Random(456)
    prob = generate_implication_chain_problem(rng, "p_mono", depth=3, num_entities=8)
    batch = collate_graph_deduction_batch([prob], embed_dim=64)

    model = build_model("lattice_v21", input_dim=64, hidden_dim=64, num_recurrent_steps=8)
    out = model(
        entity_embeddings=batch["entity_embeddings"],
        edge_index=batch["edge_index"],
        edge_type=batch["edge_type"],
        edge_mask=batch["edge_mask"],
        initial_evidence=batch["initial_evidence"],
        candidate_entities=batch["candidate_entities"],
        candidate_mask=batch["candidate_mask"],
        num_steps=8,
    )

    traj_b = out["trajectory_belief_probs"][0]  # [9, 8, 4]
    # Check that UNKNOWN probability is non-increasing for each entity
    # (i.e. once known, it cannot return to unknown)
    unk_probs = traj_b[:, :, BELIEF_UNKNOWN]  # [9, 8]
    for t in range(1, 9):
        # unk_probs at t should be <= unk_probs at t-1 (+ small eps for numerical tolerance)
        diff = unk_probs[t] - unk_probs[t - 1]
        assert (diff <= 1e-4).all(), f"Belief regressed to UNKNOWN at step {t}: max diff {diff.max().item()}"
