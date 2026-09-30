"""
CR-LDT v3: Frozen Qwen Semantic Interface & Baseline Architectures.

Provides:
1. SemanticRelationProbe: 5-way classifier probing frozen Qwen representations
   (IMPLIES, NEGATES, EVIDENCE_TRUE, EVIDENCE_FALSE, UNRELATED).
2. QwenMLPBaseline: Frozen Qwen + MLP candidate classifier.
3. QwenInteractionBaseline: Frozen Qwen + CandidateInteractionModel (Transformer).
4. QwenRecurrentBaseline: Frozen Qwen + RecurrentReasoner (Scalar recurrence).
5. QwenV2SemanticReasoner: Frozen Qwen + CR-LDT v2.
6. QwenV21SemanticReasoner: Frozen Qwen + CR-LDT v2.1 (Proposed Architecture).
"""

from __future__ import annotations
import torch
import torch.nn as nn
import torch.nn.functional as F
from typing import Dict, Any, Optional, List, Tuple

from src.models.lattice_reasoner_v2 import ContrastiveLatticeReasonerV2
from src.models.lattice_reasoner_v21 import ContrastiveLatticeReasonerV21
from src.models.interaction_model import CandidateInteractionModel
from src.models.recurrent_reasoner import RecurrentReasoner


# =========================================================================
# 1. Semantic Relation Classification Probe
# =========================================================================

class SemanticRelationProbe(nn.Module):
    """
    Lightweight probe testing whether frozen Qwen representations linearly or
    non-linearly encode relation types and evidence polarities.
    Classes:
    0: IMPLIES (A -> B)
    1: NEGATES (A -> NOT B)
    2: EVIDENCE_TRUE (A = TRUE)
    3: EVIDENCE_FALSE (A = FALSE)
    4: UNRELATED (distractor / unrelated sentence)
    """

    def __init__(self, qwen_dim: int = 896, hidden_dim: int = 128, num_classes: int = 5):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(qwen_dim, hidden_dim),
            nn.GELU(),
            nn.LayerNorm(hidden_dim),
            nn.Dropout(0.1),
            nn.Linear(hidden_dim, num_classes),
        )

    def forward(self, embs: torch.Tensor) -> torch.Tensor:
        """
        embs: [B, 896]
        returns logits: [B, num_classes]
        """
        return self.net(embs)


# =========================================================================
# 2. Baseline A & B: Qwen + MLP Candidate Classifier
# =========================================================================

class QwenMLPBaseline(nn.Module):
    """
    Classifies candidates by concatenating pooled problem context with candidate embedding.
    No relational message passing, no iterative recurrence.
    """

    def __init__(self, qwen_dim: int = 896, hidden_dim: int = 128):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(qwen_dim * 2, hidden_dim),
            nn.GELU(),
            nn.LayerNorm(hidden_dim),
            nn.Linear(hidden_dim, 1),
        )

    def forward(
        self,
        entity_embs: torch.Tensor,      # [B, N, 896]
        cand_embs: torch.Tensor,        # [B, K, 896]
        cand_mask: torch.Tensor,        # [B, K]
        **kwargs,
    ) -> Dict[str, torch.Tensor]:
        B, N, D = entity_embs.shape
        _, K, _ = cand_embs.shape

        # Global pooled problem context
        context = entity_embs.mean(dim=1, keepdim=True).expand(-1, K, -1)  # [B, K, D]
        pair = torch.cat([context, cand_embs], dim=-1)  # [B, K, 2D]

        logits = self.net(pair).squeeze(-1)  # [B, K]
        viab = torch.sigmoid(logits).masked_fill(~cand_mask, 0.0)

        return {
            "final_viability": viab,
            "viability_probs": viab,
        }


# =========================================================================
# 3. Baseline C: Qwen + Candidate Interaction Transformer
# =========================================================================

class QwenInteractionBaseline(nn.Module):
    """
    Projects Qwen embeddings into hidden_dim and applies multi-head self-attention
    across candidate tokens. Non-recurrent.
    """

    def __init__(self, qwen_dim: int = 896, hidden_dim: int = 64):
        super().__init__()
        self.proj_ctx = nn.Linear(qwen_dim, hidden_dim)
        self.proj_cand = nn.Linear(qwen_dim, hidden_dim)
        self.interaction = CandidateInteractionModel(
            input_dim=hidden_dim,
            hidden_dim=hidden_dim,
            nhead=4,
            dropout=0.0,
        )


    def forward(
        self,
        entity_embs: torch.Tensor,
        cand_embs: torch.Tensor,
        cand_mask: torch.Tensor,
        **kwargs,
    ) -> Dict[str, torch.Tensor]:
        ctx_proj = self.proj_ctx(entity_embs.mean(dim=1))  # [B, H]
        cand_proj = self.proj_cand(cand_embs)              # [B, K, H]

        out = self.interaction(
            state_embeddings=ctx_proj,
            candidate_embeddings=cand_proj,
            candidate_mask=cand_mask,
        )
        return {
            "final_viability": out["final_viability"],
            "viability_probs": out["final_viability"],
        }


# =========================================================================
# 4. Baseline D: Qwen + Recurrent Reasoner (Scalar Viability Recurrence)
# =========================================================================

class QwenRecurrentBaseline(nn.Module):
    """
    Recurrent reasoner that updates scalar candidate viability over iterations.
    """

    def __init__(self, qwen_dim: int = 896, hidden_dim: int = 64, num_steps: int = 4):
        super().__init__()
        self.proj_ctx = nn.Linear(qwen_dim, hidden_dim)
        self.proj_cand = nn.Linear(qwen_dim, hidden_dim)
        self.recurrent = RecurrentReasoner(
            input_dim=hidden_dim,
            hidden_dim=hidden_dim,
            num_recurrent_steps=num_steps,
            dropout=0.0,
        )

    def forward(
        self,
        entity_embs: torch.Tensor,
        cand_embs: torch.Tensor,
        cand_mask: torch.Tensor,
        num_steps: Optional[int] = None,
        **kwargs,
    ) -> Dict[str, torch.Tensor]:
        ctx_proj = self.proj_ctx(entity_embs.mean(dim=1))
        cand_proj = self.proj_cand(cand_embs)

        out = self.recurrent(
            state_embeddings=ctx_proj,
            candidate_embeddings=cand_proj,
            candidate_mask=cand_mask,
            num_steps=num_steps,
        )
        return {
            "final_viability": out["final_viability"],
            "viability_probs": out["final_viability"],
            "trajectory_viability": out.get("trajectory_viability", None),
        }


# =========================================================================
# 5. Proposed Architecture: Qwen + CR-LDT v2.1 Semantic Reasoner
# =========================================================================

class QwenV21SemanticReasoner(nn.Module):
    """
    Ties frozen Qwen unit embeddings into the CR-LDT v2.1 deduction engine.
    - Projects 896-dim Qwen entity embeddings to reasoning dimension
    - Passes projected embeddings, relation graph, and immutable evidence to CR-LDT v2.1
    """

    def __init__(
        self,
        qwen_dim: int = 896,
        reason_dim: int = 64,
        num_recurrent_steps: int = 4,
    ):
        super().__init__()
        self.reason_dim = reason_dim
        # Semantic projection layer
        self.entity_proj = nn.Sequential(
            nn.Linear(qwen_dim, reason_dim),
            nn.GELU(),
            nn.LayerNorm(reason_dim),
        )

        # Reasoning Core: CR-LDT v2.1
        self.reasoning_core = ContrastiveLatticeReasonerV21(
            input_dim=reason_dim,
            hidden_dim=reason_dim,
            num_relation_types=4,
            num_recurrent_steps=num_recurrent_steps,
            dropout=0.0,
        )

    def forward(
        self,
        entity_embs: torch.Tensor,          # [B, N, 896]
        edge_index: torch.Tensor,           # [B, 2, M]
        edge_type: torch.Tensor,            # [B, M]
        edge_mask: torch.Tensor,            # [B, M] bool
        initial_evidence: torch.Tensor,     # [B, N, 4]
        candidate_entities: torch.Tensor,   # [B, K]
        candidate_mask: torch.Tensor,       # [B, K] bool
        num_steps: Optional[int] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        # Project semantic unit embeddings into reasoning space
        h_entities = self.entity_proj(entity_embs)  # [B, N, 64]

        # Execute CR-LDT v2.1 deduction
        return self.reasoning_core(
            entity_embeddings=h_entities,
            edge_index=edge_index,
            edge_type=edge_type,
            edge_mask=edge_mask,
            initial_evidence=initial_evidence,
            candidate_entities=candidate_entities,
            candidate_mask=candidate_mask,
            num_steps=num_steps,
        )
