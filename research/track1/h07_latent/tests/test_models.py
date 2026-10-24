"""Unit tests for models and representation generators."""

import numpy as np
import pytest
import torch

from research.track1.h07_latent.models import (
    LatentJEPAWorldModel,
    StateEmbeddingGenerator,
    SupervisedTransitionPredictor,
)
from research.track1.h07_latent.simulator import ALL_ACTIONS, WorkflowState


def test_state_embedding_generator():
    gen = StateEmbeddingGenerator(embedding_dim=256, seed=42)
    state = WorkflowState(family="FAM_DOC_INGEST")
    emb = gen.encode(state)

    assert emb.shape == (256,)
    # Check L2 normalization
    norm = np.linalg.norm(emb)
    assert pytest.approx(norm, 1e-3) == 1.0

    goal_emb = gen.get_goal_embedding("FAM_DOC_INGEST")
    assert goal_emb.shape == (256,)


def test_supervised_predictor():
    model = SupervisedTransitionPredictor(state_dim=16, num_actions=len(ALL_ACTIONS), hidden_dim=64)
    s = torch.randn(4, 16)
    a = torch.zeros(4, len(ALL_ACTIONS))
    a[:, 0] = 1.0

    delta, fail_prob = model(s, a)
    assert delta.shape == (4, 16)
    assert fail_prob.shape == (4, 1)
    assert (fail_prob >= 0.0).all() and (fail_prob <= 1.0).all()


def test_latent_jepa_vicreg_loss():
    model = LatentJEPAWorldModel(
        state_dim=16,
        num_actions=len(ALL_ACTIONS),
        latent_dim=256,
        action_dim=64,
        hidden_dim=128,
    )
    s = torch.randn(8, 16)
    a = torch.randint(0, len(ALL_ACTIONS), (8,))

    z_curr, z_pred = model(s, a)
    assert z_curr.shape == (8, 256)
    assert z_pred.shape == (8, 256)

    # Compute VICReg loss
    z_target = torch.randn(8, 256)
    loss, metrics = model.vicreg_loss(z_pred, z_target)

    assert loss.item() > 0.0
    assert "loss_sim" in metrics
    assert "loss_var" in metrics
    assert "loss_cov" in metrics

    # Verify backprop works
    loss.backward()
    for param in model.parameters():
        if param.requires_grad:
            assert param.grad is not None
