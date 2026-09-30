"""
Model B: CandidateInteractionModel (Interaction Baseline).

Adds candidate-to-candidate cross-attention and state conditioning via a single-step
Transformer encoder block, without recurrent iteration.
"""

from __future__ import annotations
import torch
import torch.nn as nn
import torch.nn.functional as F
from typing import Dict, Any, Optional


class CandidateInteractionModel(nn.Module):
    """
    Interaction baseline.
    Enables candidates to attend to one another and the global state embedding,
    evaluating whether non-recurrent candidate cross-talk alone solves the problem.
    """

    def __init__(
        self,
        input_dim: int = 384,
        hidden_dim: int = 256,
        nhead: int = 4,
        num_layers: int = 2,
        dropout: float = 0.1,
    ):
        super().__init__()
        self.input_dim = input_dim
        self.hidden_dim = hidden_dim

        self.state_proj = nn.Linear(input_dim, hidden_dim)
        self.cand_proj = nn.Linear(input_dim, hidden_dim)

        encoder_layer = nn.TransformerEncoderLayer(
            d_model=hidden_dim,
            nhead=nhead,
            dim_feedforward=hidden_dim * 4,
            dropout=dropout,
            activation="gelu",
            batch_first=True,
            norm_first=True,
        )
        self.transformer = nn.TransformerEncoder(encoder_layer, num_layers=num_layers)

        # Viability head for each candidate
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
        **kwargs,
    ) -> Dict[str, torch.Tensor]:
        B, K, D = candidate_embeddings.shape

        s_emb = self.state_proj(state_embeddings).unsqueeze(1)  # [B, 1, H]
        c_emb = self.cand_proj(candidate_embeddings)            # [B, K, H]

        # Prepend state token as first element: sequence length = 1 + K
        tokens = torch.cat([s_emb, c_emb], dim=1)  # [B, 1 + K, H]

        # Padding mask: state is never masked (False), candidates masked if not valid
        state_mask = torch.zeros(B, 1, dtype=torch.bool, device=candidate_mask.device)
        padding_mask = torch.cat([state_mask, ~candidate_mask], dim=1)  # True = ignore

        # Transformer interaction
        interacted = self.transformer(tokens, src_key_padding_mask=padding_mask)

        # Separate state and candidate representations
        state_repr = interacted[:, 0, :]   # [B, H]
        cand_repr = interacted[:, 1:, :]   # [B, K, H]

        # Compute candidate viability logits
        viability_logits = self.viability_head(cand_repr).squeeze(-1)  # [B, K]
        viability_logits = viability_logits.masked_fill(~candidate_mask, -1e4)
        viability_probs = torch.sigmoid(viability_logits)
        viability_probs = viability_probs.masked_fill(~candidate_mask, 0.0)

        # Contradiction prediction from state token representation
        contradiction_logits = self.contradiction_head(state_repr).squeeze(-1)
        contradiction_prob = torch.sigmoid(contradiction_logits)

        return {
            "logits": viability_logits,
            "viability_probs": viability_probs,
            "final_viability": viability_probs,
            "contradiction_prob": contradiction_prob,
            "contradiction_logits": contradiction_logits,
            "trajectory_viability": viability_probs.unsqueeze(1),
        }
