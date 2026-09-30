"""
Unit tests for candidate-order permutation equivariance and checkpoint saving/loading.
"""

import os
import pytest
import torch
from src.models import build_model


def test_candidate_order_permutation_equivariance():
    """
    Permuting candidates at input should yield correspondingly permuted output viabilities.
    """
    model = build_model("lattice", input_dim=384, hidden_dim=64, proj_dim=64)
    model.eval()

    state_emb = torch.randn(1, 384)
    cands = torch.randn(1, 4, 384)
    mask = torch.ones(1, 4, dtype=torch.bool)

    # Permutation: [2, 0, 3, 1]
    perm = [2, 0, 3, 1]
    cands_perm = cands[:, perm, :]

    with torch.no_grad():
        out_orig = model(state_embeddings=state_emb, candidate_embeddings=cands, candidate_mask=mask)
        out_perm = model(state_embeddings=state_emb, candidate_embeddings=cands_perm, candidate_mask=mask)

    viab_orig = out_orig["final_viability"][0].numpy()
    viab_perm = out_perm["final_viability"][0].numpy()

    # The permuted outputs should match the original indexed by perm
    import numpy as np
    assert np.allclose(viab_orig[perm], viab_perm, atol=1e-4)


def test_checkpoint_save_and_load(tmp_path):
    model = build_model("contrastive", input_dim=384, proj_dim=64)
    ckpt_path = os.path.join(tmp_path, "test_ckpt.pt")

    torch.save({"model_state_dict": model.state_dict()}, ckpt_path)
    assert os.path.exists(ckpt_path)

    loaded_model = build_model("contrastive", input_dim=384, proj_dim=64)
    ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    loaded_model.load_state_dict(ckpt["model_state_dict"])

    # Verify weights match
    for p1, p2 in zip(model.parameters(), loaded_model.parameters()):
        assert torch.allclose(p1, p2)
