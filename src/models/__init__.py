"""
Models package for Contrastive Lattice Deduction.
"""

from .backbone import SemanticBackbone
from .contrastive_ranker import ContrastiveRanker
from .interaction_model import CandidateInteractionModel
from .recurrent_reasoner import RecurrentReasoner
from .lattice_reasoner import ContrastiveLatticeReasoner
ContrastiveLatticeReasonerV1 = ContrastiveLatticeReasoner
from .lattice_reasoner_v2 import ContrastiveLatticeReasonerV2
from .lattice_reasoner_v21 import ContrastiveLatticeReasonerV21
from .lattice_join import BeliefLatticeJoin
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
    """Factory to construct one of the benchmark or proposed models."""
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
    elif model_type in ["lattice", "contrastive_lattice", "lattice_v1", "v1"]:
        return ContrastiveLatticeReasoner(
            input_dim=input_dim,
            proj_dim=proj_dim,
            hidden_dim=hidden_dim,
            num_recurrent_steps=num_recurrent_steps,
            monotonic_refinement=monotonic_refinement,
            dropout=dropout,
        )
    elif model_type in ["lattice_v2", "v2", "cr_ldt_v2"]:
        return ContrastiveLatticeReasonerV2(
            input_dim=input_dim,
            hidden_dim=hidden_dim,
            num_recurrent_steps=num_recurrent_steps,
            dropout=dropout,
            **kwargs,
        )
    elif model_type in ["lattice_v21", "v21", "cr_ldt_v21", "v2.1"]:
        return ContrastiveLatticeReasonerV21(
            input_dim=input_dim,
            hidden_dim=hidden_dim,
            num_recurrent_steps=num_recurrent_steps,
            dropout=dropout,
            **kwargs,
        )
    else:
        raise ValueError(f"Unknown model_type: '{model_type}'. Choose from ['contrastive', 'interaction', 'recurrent', 'lattice', 'lattice_v2', 'lattice_v21']")


__all__ = [
    "SemanticBackbone",
    "ContrastiveRanker",
    "CandidateInteractionModel",
    "RecurrentReasoner",
    "ContrastiveLatticeReasoner",
    "ContrastiveLatticeReasonerV1",
    "ContrastiveLatticeReasonerV2",
    "ContrastiveLatticeReasonerV21",
    "BeliefLatticeJoin",
    "build_model",
]


