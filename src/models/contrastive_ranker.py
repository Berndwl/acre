"""
Model A: ContrastiveRanker (CLM Baseline).

Pointwise contrastive scoring between state and candidate representations.
Candidates are independently encodable and score without interaction or recurrence.
"""

from __future__ import annotations
import torch
import torch.nn as nn
import torch.nn.functional as F
from typing import Dict, Any, Optional, Tuple


class ContrastiveRanker(nn.Module):
    """
    CLM-inspired contrastive baseline.
    Projects state and candidate embeddings into a shared metric space.
    Computes compatibility via dot-product similarity.
    """

    def __init__(
        self,
        input_dim: int = 384,
        proj_dim: int = 256,
        temperature: float = 0.07,
        dropout: float = 0.1,
    ):
        super().__init__()
        self.input_dim = input_dim
        self.proj_dim = proj_dim
        self.temperature = temperature

        # Dual projection heads (CLM style)
        self.state_projector = nn.Sequential(
            nn.Linear(input_dim, proj_dim),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(proj_dim, proj_dim),
            nn.LayerNorm(proj_dim),
        )

        self.candidate_projector = nn.Sequential(
            nn.Linear(input_dim, proj_dim),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(proj_dim, proj_dim),
            nn.LayerNorm(proj_dim),
        )

        # Contradiction head (determines if no candidate is viable)
        self.contradiction_head = nn.Sequential(
            nn.Linear(proj_dim * 2, proj_dim // 2),
            nn.GELU(),
            nn.Linear(proj_dim // 2, 1),
        )

    def forward(
        self,
        state_embeddings: torch.Tensor,       # [B, D]
        candidate_embeddings: torch.Tensor,   # [B, K, D]
        candidate_mask: torch.Tensor,         # [B, K] bool
        **kwargs,
    ) -> Dict[str, torch.Tensor]:
        """
        Forward pass for contrastive ranking.
        """
        B, K, D = candidate_embeddings.shape

        # 1. Project state: [B, proj_dim]
        s_proj = F.normalize(self.state_projector(state_embeddings), p=2, dim=-1)

        # 2. Project candidates independently: [B, K, proj_dim]
        cand_flat = candidate_embeddings.view(B * K, D)
        h_proj = F.normalize(self.candidate_projector(cand_flat), p=2, dim=-1)
        h_proj = h_proj.view(B, K, self.proj_dim)

        # 3. Compatibility logits (dot product): [B, K]
        # s_proj: [B, 1, proj_dim] * h_proj: [B, K, proj_dim] -> sum over proj_dim
        compat_logits = torch.sum(s_proj.unsqueeze(1) * h_proj, dim=-1) / self.temperature

        # Mask invalid padded candidates with large negative value
        compat_logits = compat_logits.masked_fill(~candidate_mask, -1e4)

        # Candidate viability probability: sigmoid over calibrated logits
        # Scale to standard probability range
        viability_probs = torch.sigmoid(compat_logits * 0.1)
        viability_probs = viability_probs.masked_fill(~candidate_mask, 0.0)

        # 4. Contradiction prediction
        # Pool candidate embeddings with mask
        mask_expanded = candidate_mask.unsqueeze(-1).float()
        cand_pooled = (h_proj * mask_expanded).sum(dim=1) / torch.clamp(mask_expanded.sum(dim=1), min=1.0)
        state_cand_pair = torch.cat([s_proj, cand_pooled], dim=-1)
        contradiction_logits = self.contradiction_head(state_cand_pair).squeeze(-1)
        contradiction_prob = torch.sigmoid(contradiction_logits)

        return {
            "logits": compat_logits,
            "viability_probs": viability_probs,
            "final_viability": viability_probs,
            "contradiction_prob": contradiction_prob,
            "contradiction_logits": contradiction_logits,
            # Trajectory representation for uniform API: single step
            "trajectory_viability": viability_probs.unsqueeze(1),  # [B, 1, K]
        }
