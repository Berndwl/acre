"""Unit tests for models and representation architectures."""

import pytest
import torch
from research.track1_v2.h07_latent_v2.models import (
    LatentJEPAWorldModel,
    SupervisedStatePredictor,
)
from research.track1_v2.h07_latent_v2.simulator import ALL_ACTIONS


def test_supervised_predictor():
    model = SupervisedStatePredictor(state_dim=18, num_actions=len(ALL_ACTIONS), hidden_dim=64)
    s = torch.randn(4, 18)
    a = torch.zeros(4, len(ALL_ACTIONS))
    a[:, 0] = 1.0

    delta, fail_p = model(s, a)
    assert delta.shape == (4, 18)
    assert fail_p.shape == (4, 1)


def test_latent_jepa_vicreg_loss():
    model = LatentJEPAWorldModel(state_dim=18, num_actions=len(ALL_ACTIONS), latent_dim=256, hidden_dim=128)
    s = torch.randn(8, 18)
    a = torch.randint(0, len(ALL_ACTIONS), (8,))

    z_curr, z_pred = model(s, a)
    assert z_curr.shape == (8, 256)
    assert z_pred.shape == (8, 256)

    z_target = torch.randn(8, 256)
    loss, metrics = model.vicreg_loss(z_pred, z_target)

    assert loss.item() > 0.0
    assert "loss_sim" in metrics
    assert "loss_var" in metrics
    assert "loss_cov" in metrics
    assert "mean_latent_std" in metrics

    loss.backward()
    for p in model.parameters():
        if p.requires_grad:
            assert p.grad is not None
