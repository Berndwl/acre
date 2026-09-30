"""
Unit tests for Monotonic Lattice Refinement Property.
"""

import pytest
import torch
from src.models.lattice_reasoner import ContrastiveLatticeReasoner


def test_monotonic_refinement_strict_invariant():
    B = 4
    K = 8
    D = 384
    T = 6

    # Model with monotonic refinement enabled
    model = ContrastiveLatticeReasoner(
        input_dim=D,
        hidden_dim=64,
        proj_dim=64,
        num_recurrent_steps=T,
        monotonic_refinement=True,
    )
    model.eval()

    state_emb = torch.randn(B, D)
    cand_emb = torch.randn(B, K, D)
    cand_mask = torch.ones(B, K, dtype=torch.bool)

    with torch.no_grad():
        out = model(
            state_embeddings=state_emb,
            candidate_embeddings=cand_emb,
            candidate_mask=cand_mask,
            num_steps=T,
        )

    traj = out["trajectory_viability"]  # [B, T+1, K]
    assert traj.shape == (B, T + 1, K)

    # For every step t > 0: v^(t) <= v^(t-1)
    diff = traj[:, 1:, :] - traj[:, :-1, :]  # [B, T, K]

    # Positive difference means resurrection / violation
    max_increase = torch.max(diff).item()
    assert max_increase <= 1e-6, f"Monotonicity violated! Max increase: {max_increase}"


def test_non_monotonic_allows_variations():
    B = 2
    K = 4
    D = 384
    model = ContrastiveLatticeReasoner(
        input_dim=D,
        hidden_dim=64,
        proj_dim=64,
        num_recurrent_steps=3,
        monotonic_refinement=False,
    )
    model.eval()

    out = model(
        state_embeddings=torch.randn(B, D),
        candidate_embeddings=torch.randn(B, K, D),
        candidate_mask=torch.ones(B, K, dtype=torch.bool),
    )
    traj = out["trajectory_viability"]
    assert traj.shape[1] == 4  # t=0, 1, 2, 3
