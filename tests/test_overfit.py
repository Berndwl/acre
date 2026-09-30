"""
Test overfitting capability on a small fixed batch to verify model trainability and gradient flow.
"""

import pytest
import torch
from src.models import build_model
from src.training.losses import DeductionLoss


def test_model_overfit_tiny_batch():
    torch.manual_seed(42)
    B = 4
    K = 5
    D = 384

    model = build_model(
        "lattice",
        input_dim=D,
        hidden_dim=64,
        proj_dim=64,
        num_recurrent_steps=3,
        monotonic_refinement=False,  # Unconstrained overfit test
    )
    optimizer = torch.optim.Adam(model.parameters(), lr=0.01)
    loss_fn = DeductionLoss(weight_contrastive=0.5, weight_viability=1.0, weight_step=0.2, weight_monotonic=0.0)

    # Fixed dummy batch
    state_emb = torch.randn(B, D)
    cand_emb = torch.randn(B, K, D)
    cand_mask = torch.ones(B, K, dtype=torch.bool)
    target_viable = torch.zeros(B, K)
    target_viable[0, 1] = 1.0
    target_viable[1, 3] = 1.0
    target_viable[2, 0] = 1.0
    target_viable[3, 4] = 1.0

    batch = {
        "state_embeddings": state_emb,
        "candidate_embeddings": cand_emb,
        "candidate_mask": cand_mask,
        "target_viable": target_viable,
        "target_contradiction": torch.zeros(B),
        "target_step_viable": target_viable.unsqueeze(1).repeat(1, 4, 1),
        "step_mask": torch.ones(B, 4, dtype=torch.bool),
    }

    initial_loss = None
    final_loss = None

    for epoch in range(40):
        optimizer.zero_grad()
        outputs = model(
            state_embeddings=state_emb,
            candidate_embeddings=cand_emb,
            candidate_mask=cand_mask,
        )
        loss_dict = loss_fn(outputs, batch)
        loss = loss_dict["loss"]
        loss.backward()
        optimizer.step()

        if epoch == 0:
            initial_loss = loss.item()
        final_loss = loss.item()

    assert final_loss < initial_loss * 0.5, f"Loss failed to decrease significantly: {initial_loss} -> {final_loss}"
