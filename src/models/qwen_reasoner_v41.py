"""
QwenV41SemanticReasoner: Connects frozen Qwen embeddings to ContrastiveLatticeReasonerV41.
"""

from __future__ import annotations
import torch
import torch.nn as nn
from typing import Optional, Dict, Any, List

from .lattice_reasoner_v41 import ContrastiveLatticeReasonerV41


class QwenV41SemanticReasoner(nn.Module):
    """
    End-to-end semantic reasoner integrating frozen Qwen representations
    with the belief-gated signed deduction core.
    """

    def __init__(
        self,
        qwen_dim: int = 896,
        reason_dim: int = 64,
        num_recurrent_steps: int = 4,
        conflict_policy: str = "evidence_preserving",
        gate_mode: str = "hard",
    ):
        super().__init__()
        self.qwen_dim = qwen_dim
        self.reason_dim = reason_dim
        self.num_recurrent_steps = num_recurrent_steps

        self.entity_proj = nn.Sequential(
            nn.Linear(qwen_dim, 256),
            nn.LayerNorm(256),
            nn.ReLU(),
            nn.Linear(256, reason_dim),
            nn.LayerNorm(reason_dim),
        )
        self.reasoning_core = ContrastiveLatticeReasonerV41(
            input_dim=reason_dim,
            hidden_dim=reason_dim,
            num_relation_types=4,
            num_recurrent_steps=num_recurrent_steps,
            conflict_policy=conflict_policy,
            gate_mode=gate_mode,
        )

    def forward(
        self,
        entity_embs: torch.Tensor,
        edge_index: torch.Tensor,
        edge_type: torch.Tensor,
        edge_mask: torch.Tensor,
        initial_evidence: torch.Tensor,
        candidate_entities: torch.Tensor,
        candidate_mask: torch.Tensor,
        num_steps: Optional[int] = None,
        record_trace: bool = False,
    ) -> Dict[str, Any]:
        h_entities = self.entity_proj(entity_embs)
        steps = num_steps if num_steps is not None else self.num_recurrent_steps

        return self.reasoning_core(
            entity_embeddings=h_entities,
            edge_index=edge_index,
            edge_type=edge_type,
            edge_mask=edge_mask,
            initial_evidence=initial_evidence,
            candidate_entities=candidate_entities,
            candidate_mask=candidate_mask,
            num_steps=steps,
            record_trace=record_trace,
        )
