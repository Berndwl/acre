"""
Models package for Contrastive Lattice Deduction.
"""

from .backbone import SemanticBackbone
from .contrastive_ranker import ContrastiveRanker
from .interaction_model import CandidateInteractionModel
from .recurrent_reasoner import RecurrentReasoner
from .lattice_reasoner import ContrastiveLatticeReasoner
from typing import Dict, Any


def build_model(
    model_type: str,
    input_dim: int = 384,
    hidden_dim: int = 256,
    proj_dim: int = 256,
    num_recurrent_steps: int = 4,
    monotonic_refinement: bool = True,
    dropout: float = 0.1,
    **kwargs,
):
    """Factory to construct one of the four benchmark models."""
    model_type = model_type.lower()
    if model_type in ["contrastive", "contrastive_ranker"]:
        return ContrastiveRanker(
            input_dim=input_dim,
            proj_dim=proj_dim,
            dropout=dropout,
        )
    elif model_type in ["interaction", "candidate_interaction"]:
        return CandidateInteractionModel(
            input_dim=input_dim,
            hidden_dim=hidden_dim,
            dropout=dropout,
        )
    elif model_type in ["recurrent", "recurrent_reasoner"]:
        return RecurrentReasoner(
            input_dim=input_dim,
            hidden_dim=hidden_dim,
            num_recurrent_steps=num_recurrent_steps,
            dropout=dropout,
        )
    elif model_type in ["lattice", "contrastive_lattice", "proposed"]:
        return ContrastiveLatticeReasoner(
            input_dim=input_dim,
            proj_dim=proj_dim,
            hidden_dim=hidden_dim,
            num_recurrent_steps=num_recurrent_steps,
            monotonic_refinement=monotonic_refinement,
            dropout=dropout,
        )
    else:
        raise ValueError(f"Unknown model_type: '{model_type}'. Choose from ['contrastive', 'interaction', 'recurrent', 'lattice']")


__all__ = [
    "SemanticBackbone",
    "ContrastiveRanker",
    "CandidateInteractionModel",
    "RecurrentReasoner",
    "ContrastiveLatticeReasoner",
    "build_model",
]
