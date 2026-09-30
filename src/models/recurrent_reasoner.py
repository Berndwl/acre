"""
Model C: RecurrentReasoner (Recurrent Interaction Baseline).

Iteratively passes candidate and state representations through a shared Transformer
block across T recurrence steps, without enforcing monotonic lattice projection.
"""

from __future__ import annotations
import torch
import torch.nn as nn
import torch.nn.functional as F
from typing import Dict, Any, Optional, List


class RecurrentReasoner(nn.Module):
    """
    Recurrent candidate interaction baseline.
    Repeats a weight-tied Transformer reasoning step across multiple iterations,
    allowing latent representations to evolve without monotonic elimination constraints.
    """

    def __init__(
        self,
        input_dim: int = 384,
        hidden_dim: int = 256,
        nhead: int = 4,
        num_recurrent_steps: int = 4,
        dropout: float = 0.1,
    ):
        super().__init__()
        self.input_dim = input_dim
        self.hidden_dim = hidden_dim
        self.num_recurrent_steps = num_recurrent_steps

        self.state_proj = nn.Linear(input_dim, hidden_dim)
        self.cand_proj = nn.Linear(input_dim, hidden_dim)

        # Single shared Transformer layer reused across recurrent steps
        self.recurrent_block = nn.TransformerEncoderLayer(
            d_model=hidden_dim,
            nhead=nhead,
            dim_feedforward=hidden_dim * 4,
            dropout=dropout,
            activation="gelu",
            batch_first=True,
            norm_first=True,
        )

        # Candidate viability head
        self.viability_head = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.GELU(),
            nn.Linear(hidden_dim // 2, 1),
        )

        # Contradiction head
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
    ) -> Dict[str, torch.Tensor]:
        B, K, D = candidate_embeddings.shape
        T = num_steps if num_steps is not None else self.num_recurrent_steps

        s_emb = self.state_proj(state_embeddings).unsqueeze(1)  # [B, 1, H]
        c_emb = self.cand_proj(candidate_embeddings)            # [B, K, H]

        tokens = torch.cat([s_emb, c_emb], dim=1)  # [B, 1 + K, H]

        state_mask = torch.zeros(B, 1, dtype=torch.bool, device=candidate_mask.device)
        padding_mask = torch.cat([state_mask, ~candidate_mask], dim=1)

        step_viabilities: List[torch.Tensor] = []
        step_contradictions: List[torch.Tensor] = []

        curr_state = tokens
        for t in range(T):
            # Apply shared recurrent block
            curr_state = self.recurrent_block(curr_state, src_key_padding_mask=padding_mask)

            # Evaluate step output
            state_repr = curr_state[:, 0, :]
            cand_repr = curr_state[:, 1:, :]

            step_logits = self.viability_head(cand_repr).squeeze(-1)
            step_logits = step_logits.masked_fill(~candidate_mask, -1e4)
            step_prob = torch.sigmoid(step_logits).masked_fill(~candidate_mask, 0.0)

            contra_logit = self.contradiction_head(state_repr).squeeze(-1)
            contra_prob = torch.sigmoid(contra_logit)

            step_viabilities.append(step_prob)
            step_contradictions.append(contra_prob)

        trajectory_viability = torch.stack(step_viabilities, dim=1)  # [B, T, K]
        final_viability = step_viabilities[-1]
        final_contradiction = step_contradictions[-1]

        return {
            "logits": step_logits,
            "viability_probs": final_viability,
            "final_viability": final_viability,
            "contradiction_prob": final_contradiction,
            "contradiction_logits": contra_logit,
            "trajectory_viability": trajectory_viability,
        }
