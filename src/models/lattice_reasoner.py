"""
Model D: ContrastiveLatticeReasoner (Proposed Architecture).

Unifies semantic contrastive candidate initialization (CLM) with recurrent
monotonic lattice-style deduction (LDT). Enforces information monotonicity
via differentiable lattice projections and tracks hypothesis viability sets.
"""

from __future__ import annotations
import torch
import torch.nn as nn
import torch.nn.functional as F
from typing import Dict, Any, Optional, List, Tuple


class ContrastiveLatticeReasoner(nn.Module):
    """
    Contrastive Lattice Deduction Transformer.
    Combines:
    1. Semantic state & candidate embeddings (Backbone)
    2. Dual contrastive projection heads for t=0 initialization (CLM)
    3. Recurrent candidate-to-candidate transformer block (LDT)
    4. Explicit continuous lattice viability state v_i in [0, 1]
    5. Configurable monotonic refinement: v_i^(t) <= v_i^(t-1)
    6. Sound contradiction and uncertainty representation.
    """

    def __init__(
        self,
        input_dim: int = 384,
        proj_dim: int = 256,
        hidden_dim: int = 256,
        nhead: int = 4,
        num_recurrent_steps: int = 4,
        monotonic_refinement: bool = True,
        temperature: float = 0.07,
        dropout: float = 0.1,
    ):
        super().__init__()
        self.input_dim = input_dim
        self.proj_dim = proj_dim
        self.hidden_dim = hidden_dim
        self.num_recurrent_steps = num_recurrent_steps
        self.monotonic_refinement = monotonic_refinement
        self.temperature = temperature

        # 1. Dual contrastive projection heads (CLM stage)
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

        # 2. Input fusion for recurrent reasoning:
        # Candidate token = [candidate_emb (D) + state_emb (D) + viability (1)]
        self.token_fuse = nn.Sequential(
            nn.Linear(input_dim * 2 + 1, hidden_dim),
            nn.GELU(),
            nn.LayerNorm(hidden_dim),
        )

        # Global state token = [state_emb (D) + mean_viability (1)]
        self.global_token_fuse = nn.Sequential(
            nn.Linear(input_dim + 1, hidden_dim),
            nn.GELU(),
            nn.LayerNorm(hidden_dim),
        )

        # 3. Looped Transformer deduction block (LDT stage)
        self.recurrent_block = nn.TransformerEncoderLayer(
            d_model=hidden_dim,
            nhead=nhead,
            dim_feedforward=hidden_dim * 4,
            dropout=dropout,
            activation="gelu",
            batch_first=True,
            norm_first=True,
        )

        # 4. Lattice Projection Head (maps latent state to candidate viability update)
        self.lattice_projection_head = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.GELU(),
            nn.Linear(hidden_dim // 2, 1),
        )

        # 5. Contradiction Head (predicts empty viable set / bottom state)
        self.contradiction_head = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.GELU(),
            nn.Linear(hidden_dim // 2, 1),
        )

    def forward(
        self,
        state_embeddings: torch.Tensor,       # [B, D]
        candidate_embeddings: torch.Tensor,   # [B, K, D]
        candidate_mask: torch.Tensor,         # [B, K] bool
        num_steps: Optional[int] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        B, K, D = candidate_embeddings.shape
        T = num_steps if num_steps is not None else self.num_recurrent_steps
        device = candidate_embeddings.device

        # --- Stage 1: Contrastive Initialization (t = 0) ---
        s_proj = F.normalize(self.state_projector(state_embeddings), p=2, dim=-1)  # [B, proj_dim]
        cand_flat = candidate_embeddings.view(B * K, D)
        h_proj = F.normalize(self.candidate_projector(cand_flat), p=2, dim=-1).view(B, K, self.proj_dim)

        contrastive_logits = torch.sum(s_proj.unsqueeze(1) * h_proj, dim=-1) / self.temperature  # [B, K]
        contrastive_logits = contrastive_logits.masked_fill(~candidate_mask, -1e4)

        # Initial lattice viability state v^(0) in [0, 1]
        v_0 = torch.sigmoid(contrastive_logits * 0.1).masked_fill(~candidate_mask, 0.0)

        step_viabilities: List[torch.Tensor] = [v_0]
        step_contradictions: List[torch.Tensor] = []

        # Initial contradiction at t=0
        mask_exp = candidate_mask.float()
        cand_count = torch.clamp(mask_exp.sum(dim=1), min=1.0)
        mean_v0 = (v_0 * mask_exp).sum(dim=1) / cand_count
        contra_0 = torch.clamp(1.0 - mean_v0 * 2.0, min=0.0, max=1.0)
        step_contradictions.append(contra_0)

        # Padding masks
        state_padding = torch.zeros(B, 1, dtype=torch.bool, device=device)
        total_padding_mask = torch.cat([state_padding, ~candidate_mask], dim=1)

        # --- Stage 2: Recurrent Lattice Deduction Loop (t = 1 .. T) ---
        v_curr = v_0
        for t in range(1, T + 1):
            # Form candidate tokens: [h_i || s || v_i^(t-1)]
            s_exp = state_embeddings.unsqueeze(1).expand(B, K, D)
            cand_features = torch.cat([candidate_embeddings, s_exp, v_curr.unsqueeze(-1)], dim=-1)
            cand_tokens = self.token_fuse(cand_features.view(B * K, -1)).view(B, K, self.hidden_dim)

            # Form global token: [s || mean(v^(t-1))]
            mean_v = ((v_curr * mask_exp).sum(dim=1) / cand_count).unsqueeze(-1)  # [B, 1]
            global_features = torch.cat([state_embeddings, mean_v], dim=-1)
            global_token = self.global_token_fuse(global_features).unsqueeze(1)    # [B, 1, H]

            all_tokens = torch.cat([global_token, cand_tokens], dim=1)  # [B, 1 + K, H]

            # Recurrent transformer reasoning pass
            interacted = self.recurrent_block(all_tokens, src_key_padding_mask=total_padding_mask)

            global_repr = interacted[:, 0, :]
            cand_repr = interacted[:, 1:, :]

            # Compute raw deduction update
            raw_update_logits = self.lattice_projection_head(cand_repr).squeeze(-1)  # [B, K]
            raw_update_logits = raw_update_logits.masked_fill(~candidate_mask, -1e4)

            # Monotonic Lattice Refinement:
            # v^(t) = v^(t-1) * sigmoid(update)
            # This strictly guarantees v^(t) <= v^(t-1) because sigmoid(x) in (0, 1).
            if self.monotonic_refinement:
                refinement_factor = torch.sigmoid(raw_update_logits)
                v_next = v_curr * refinement_factor
            else:
                v_next = torch.sigmoid(raw_update_logits)

            v_next = v_next.masked_fill(~candidate_mask, 0.0)
            v_curr = v_next
            step_viabilities.append(v_curr)

            # Contradiction head at step t
            contra_logit = self.contradiction_head(global_repr).squeeze(-1)
            contra_prob = torch.sigmoid(contra_logit)
            step_contradictions.append(contra_prob)

        trajectory_viability = torch.stack(step_viabilities, dim=1)  # [B, T + 1, K]
        trajectory_contradiction = torch.stack(step_contradictions, dim=1)  # [B, T + 1]

        final_viability = step_viabilities[-1]
        final_contradiction = step_contradictions[-1]

        return {
            "logits": contrastive_logits,
            "contrastive_logits": contrastive_logits,
            "initial_viability": v_0,
            "viability_probs": final_viability,
            "final_viability": final_viability,
            "contradiction_prob": final_contradiction,
            "contradiction_logits": contra_logit,
            "trajectory_viability": trajectory_viability,
            "trajectory_contradiction": trajectory_contradiction,
        }
