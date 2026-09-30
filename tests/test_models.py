"""
Unit tests for Model Architectures.
"""

import pytest
import torch
from src.models import build_model


@pytest.mark.parametrize("model_type", ["contrastive", "interaction", "recurrent", "lattice"])
def test_model_forward_pass(model_type):
    B = 2
    K = 6
    D = 384
    model = build_model(
        model_type=model_type,
        input_dim=D,
        hidden_dim=64,
        proj_dim=64,
        num_recurrent_steps=3,
    )

    state_emb = torch.randn(B, D)
    cand_emb = torch.randn(B, K, D)
    cand_mask = torch.ones(B, K, dtype=torch.bool)
    cand_mask[0, 5] = False  # Mask one candidate in first sample

    out = model(
        state_embeddings=state_emb,
        candidate_embeddings=cand_emb,
        candidate_mask=cand_mask,
    )

    assert "final_viability" in out
    assert out["final_viability"].shape == (B, K)
    assert "contradiction_prob" in out
    assert out["contradiction_prob"].shape == (B,)

    # Verify masked candidates have 0 viability
    assert out["final_viability"][0, 5].item() == 0.0


def test_variable_candidate_counts():
    model = build_model("lattice", input_dim=384, hidden_dim=64, proj_dim=64)

    # Test with 4 candidates
    out4 = model(
        state_embeddings=torch.randn(1, 384),
        candidate_embeddings=torch.randn(1, 4, 384),
        candidate_mask=torch.ones(1, 4, dtype=torch.bool),
    )
    assert out4["final_viability"].shape == (1, 4)

    # Test with 20 candidates
    out20 = model(
        state_embeddings=torch.randn(1, 384),
        candidate_embeddings=torch.randn(1, 20, 384),
        candidate_mask=torch.ones(1, 20, dtype=torch.bool),
    )
    assert out20["final_viability"].shape == (1, 20)
