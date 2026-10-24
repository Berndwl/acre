"""Transition Predictor Models and Architectures.

Contains:
1. StateEmbeddingGenerator: projects state features to 256d semantic embedding space (EmbeddingGemma-compatible).
2. SupervisedTransitionPredictor: Direct MLP predicting delta state and failure probability.
3. LatentJEPAWorldModel: Action-conditioned latent transition model T_psi(z_t, e_a) -> z_hat_{t+1}
   trained with VICReg collapse prevention (Variance, Invariance, Covariance).
"""

from __future__ import annotations

import math
from typing import Dict, List, Tuple, Optional
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from .simulator import ALL_ACTIONS, ActionType, WorkflowState


class StateEmbeddingGenerator:
    """Generates 256d semantic representations from workflow states."""

    def __init__(self, embedding_dim: int = 256, seed: int = 42):
        self.embedding_dim = embedding_dim
        rng = np.random.RandomState(seed)
        # Deterministic projection from 16d feature space to 256d
        self.projection = rng.randn(16, embedding_dim).astype(np.float32) / math.sqrt(16)
        # Family offsets to ensure family separation in semantic space
        families = ["FAM_DOC_INGEST", "FAM_UI_PATCH", "FAM_RESOURCE_LEASE", "FAM_DB_MIGRATION"]
        self.family_offsets = {
            f: rng.randn(embedding_dim).astype(np.float32) * 0.5 for f in families
        }

    def encode(self, state: WorkflowState) -> np.ndarray:
        feat = state.to_feature_vector()
        raw = np.dot(feat, self.projection) + self.family_offsets.get(state.family, 0.0)
        # L2 normalize
        norm = np.linalg.norm(raw)
        return raw / max(norm, 1e-6)

    def get_goal_embedding(self, family: str) -> np.ndarray:
        """Returns the canonical goal embedding for a workflow family."""
        goal_state = WorkflowState(family=family, goal_completed=True, step_idx=4, max_steps=5, readback_verified=True)
        return self.encode(goal_state)


class SupervisedTransitionPredictor(nn.Module):
    """Direct supervised MLP predicting discrete/continuous state delta and failure probability."""

    def __init__(self, state_dim: int = 16, num_actions: int = len(ALL_ACTIONS), hidden_dim: int = 128):
        super().__init__()
        self.state_dim = state_dim
        self.num_actions = num_actions
        self.fc1 = nn.Linear(state_dim + num_actions, hidden_dim)
        self.fc2 = nn.Linear(hidden_dim, hidden_dim)
        self.delta_head = nn.Linear(hidden_dim, state_dim)
        self.failure_head = nn.Linear(hidden_dim, 1)

    def forward(self, state_feat: torch.Tensor, action_onehot: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        x = torch.cat([state_feat, action_onehot], dim=-1)
        h = F.relu(self.fc1(x))
        h = F.relu(self.fc2(h))
        delta = self.delta_head(h)
        fail_prob = torch.sigmoid(self.failure_head(h))
        return delta, fail_prob


class LatentJEPAWorldModel(nn.Module):
    r"""Latent Joint-Embedding Predictive Architecture (Latent-ACRE-JEPA).

    Architecture:
    - State Encoder E_theta(s_t) -> z_t (256d)
    - Action Encoder A_phi(a) -> e_a (64d)
    - Transition Predictor T_psi(z_t, e_a) -> \hat{z}_{t+1} (256d)
    - VICReg collapse prevention:
        * Invariance: MSE(z_hat, stop_grad(z_target))
        * Variance: hinge loss on std(z) >= 1.0 along each latent dimension
        * Covariance: off-diagonal penalty on Cov(z)
    """

    def __init__(
        self,
        state_dim: int = 16,
        num_actions: int = len(ALL_ACTIONS),
        latent_dim: int = 256,
        action_dim: int = 64,
        hidden_dim: int = 256,
    ):
        super().__init__()
        self.latent_dim = latent_dim
        self.action_dim = action_dim

        # State encoder E_theta
        self.encoder = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, latent_dim),
        )

        # Action encoder A_phi
        self.action_embedding = nn.Embedding(num_actions, action_dim)

        # Transition predictor T_psi
        self.predictor = nn.Sequential(
            nn.Linear(latent_dim + action_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, latent_dim),
        )

    def encode_state(self, state_feat: torch.Tensor) -> torch.Tensor:
        z = self.encoder(state_feat)
        return z

    def forward(self, state_feat: torch.Tensor, action_idx: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        z_t = self.encode_state(state_feat)
        e_a = self.action_embedding(action_idx)
        pred_input = torch.cat([z_t, e_a], dim=-1)
        z_next_pred = self.predictor(pred_input)
        return z_t, z_next_pred

    def vicreg_loss(
        self,
        z_pred: torch.Tensor,
        z_target: torch.Tensor,
        sim_coeff: float = 25.0,
        std_coeff: float = 25.0,
        cov_coeff: float = 1.0,
    ) -> Tuple[torch.Tensor, Dict[str, float]]:
        """Computes VICReg loss (Invariance + Variance + Covariance)."""
        # 1. Invariance (MSE between prediction and target)
        sim_loss = F.mse_loss(z_pred, z_target)

        # 2. Variance loss on both predicted and target latent representations
        def variance_loss(x: torch.Tensor) -> torch.Tensor:
            std = torch.sqrt(x.var(dim=0) + 1e-4)
            return torch.mean(F.relu(1.0 - std))

        std_loss = 0.5 * (variance_loss(z_pred) + variance_loss(z_target))

        # 3. Covariance loss (decorrelation of latent dimensions)
        def covariance_loss(x: torch.Tensor) -> torch.Tensor:
            n, d = x.shape
            if n <= 1:
                return torch.tensor(0.0, device=x.device)
            x_centered = x - x.mean(dim=0)
            cov = (x_centered.T @ x_centered) / (n - 1)
            # Zero out diagonal
            off_diag = cov - torch.diag(torch.diag(cov))
            return (off_diag ** 2).sum() / d

        cov_loss = 0.5 * (covariance_loss(z_pred) + covariance_loss(z_target))

        total_loss = sim_coeff * sim_loss + std_coeff * std_loss + cov_coeff * cov_loss

        metrics = {
            "loss_total": float(total_loss.item()),
            "loss_sim": float(sim_loss.item()),
            "loss_var": float(std_loss.item()),
            "loss_cov": float(cov_loss.item()),
        }
        return total_loss, metrics
