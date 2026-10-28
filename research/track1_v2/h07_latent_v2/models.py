"""Models and Latent World Model Architectures for H7 v2.

Features:
1. SupervisedStatePredictor: Direct MLP predicting state delta and failure probability.
2. LatentJEPAWorldModel: Action-conditioned latent transition model in 256d space.
   - Jointly trained State Encoder E_theta and Transition Predictor T_psi.
   - Exact same encoder used for goal encoding z_goal = E_theta(s_goal).
   - VICReg loss preventing dimensional and representational collapse.
"""

from __future__ import annotations

import copy
from typing import Dict, List, Tuple
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from .simulator import ALL_ACTIONS, ActionType, WorkflowState


class SupervisedStatePredictor(nn.Module):
    """Direct MLP predicting continuous state delta and failure probability."""

    def __init__(self, state_dim: int = 18, num_actions: int = len(ALL_ACTIONS), hidden_dim: int = 128):
        super().__init__()
        self.state_dim = state_dim
        self.num_actions = num_actions
        self.net = nn.Sequential(
            nn.Linear(state_dim + num_actions, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.ReLU(),
        )
        self.delta_head = nn.Linear(hidden_dim, state_dim)
        self.failure_head = nn.Linear(hidden_dim, 1)

    def forward(self, state_feat: torch.Tensor, action_onehot: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        x = torch.cat([state_feat, action_onehot], dim=-1)
        h = self.net(x)
        delta = self.delta_head(h)
        fail_prob = torch.sigmoid(self.failure_head(h))
        return delta, fail_prob


class LatentJEPAWorldModel(nn.Module):
    r"""Latent Joint-Embedding Predictive Architecture (Latent-ACRE-JEPA v2).

    Architecture:
    - State Encoder E_theta(s_t) -> z_t \in \mathbb{R}^{256}
    - Action Encoder A_phi(a) -> e_a \in \mathbb{R}^{64}
    - Transition Predictor T_psi(z_t, e_a) -> \hat{z}_{t+1} \in \mathbb{R}^{256}
    - VICReg collapse prevention:
        * Invariance: MSE(z_hat, z_target)
        * Variance: hinge loss ensuring std(z) >= 1.0 along each latent dimension
        * Covariance: off-diagonal decorrelation penalty
    """

    def __init__(
        self,
        state_dim: int = 18,
        num_actions: int = len(ALL_ACTIONS),
        latent_dim: int = 256,
        action_dim: int = 64,
        hidden_dim: int = 256,
    ):
        super().__init__()
        self.state_dim = state_dim
        self.num_actions = num_actions
        self.latent_dim = latent_dim
        self.action_dim = action_dim

        # State Encoder E_theta
        self.encoder = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, latent_dim),
        )

        # Action Encoder A_phi
        self.action_embedding = nn.Embedding(num_actions, action_dim)

        # Transition Predictor T_psi
        self.predictor = nn.Sequential(
            nn.Linear(latent_dim + action_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, latent_dim),
        )

    def encode_state(self, state_feat: torch.Tensor) -> torch.Tensor:
        """Encodes state vector into 256d latent space."""
        return self.encoder(state_feat)

    def forward(self, state_feat: torch.Tensor, action_idx: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        z_t = self.encode_state(state_feat)
        e_a = self.action_embedding(action_idx)
        pred_in = torch.cat([z_t, e_a], dim=-1)
        z_next_pred = self.predictor(pred_in)
        return z_t, z_next_pred

    def get_goal_latent(self, family: str, device: str = "cpu") -> torch.Tensor:
        """Returns the canonical goal latent representation using the exact same encoder."""
        goal_state = WorkflowState(
            family=family,
            step_idx=5,
            max_steps=6,
            goal_completed=True,
            readback_verified=True,
            detour_cleared=True if family == "FAM_DETOUR_RESOURCE" else False,
            buffer_dirty=False,
        )
        feat = torch.tensor(goal_state.to_feature_vector(), dtype=torch.float32, device=device).unsqueeze(0)
        with torch.no_grad():
            return self.encode_state(feat)

    def vicreg_loss(
        self,
        z_pred: torch.Tensor,
        z_target: torch.Tensor,
        sim_coeff: float = 25.0,
        std_coeff: float = 25.0,
        cov_coeff: float = 1.0,
    ) -> Tuple[torch.Tensor, Dict[str, float]]:
        """Computes Variance-Invariance-Covariance Regularization loss."""
        # 1. Invariance
        sim_loss = F.mse_loss(z_pred, z_target)

        # 2. Variance loss on both predicted and target latents
        def variance_loss(x: torch.Tensor) -> Tuple[torch.Tensor, float]:
            std = torch.sqrt(x.var(dim=0) + 1e-4)
            mean_std = float(std.mean().item())
            loss = torch.mean(F.relu(1.0 - std))
            return loss, mean_std

        var_pred, std_pred_val = variance_loss(z_pred)
        var_target, std_target_val = variance_loss(z_target)
        std_loss = 0.5 * (var_pred + var_target)

        # 3. Covariance loss (decorrelation)
        def covariance_loss(x: torch.Tensor) -> torch.Tensor:
            n, d = x.shape
            if n <= 1:
                return torch.tensor(0.0, device=x.device)
            x_centered = x - x.mean(dim=0)
            cov = (x_centered.T @ x_centered) / (n - 1)
            off_diag = cov - torch.diag(torch.diag(cov))
            return (off_diag ** 2).sum() / d

        cov_loss = 0.5 * (covariance_loss(z_pred) + covariance_loss(z_target))

        total_loss = sim_coeff * sim_loss + std_coeff * std_loss + cov_coeff * cov_loss

        metrics = {
            "loss_total": float(total_loss.item()),
            "loss_sim": float(sim_loss.item()),
            "loss_var": float(std_loss.item()),
            "loss_cov": float(cov_loss.item()),
            "mean_latent_std": std_pred_val,
        }
        return total_loss, metrics
