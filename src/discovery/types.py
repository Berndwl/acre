"""
Core Data Types, Epistemic States, and Models for CR-LDT V7:
Learned Structure Discovery + Symbolic Verification.
"""

from __future__ import annotations
from enum import Enum
from typing import List, Dict, Any, Optional, Tuple, Set
from pydantic import BaseModel, Field


class EpistemicStatus(str, Enum):
    OBSERVED = "OBSERVED"                 # Ground fact directly observed in input
    PROVEN = "PROVEN"                     # Deductively proven by symbolic reasoner from observed evidence
    HYPOTHESIZED = "HYPOTHESIZED"         # Proposed by learned model; awaiting verification
    SUPPORTED = "SUPPORTED"               # Empirically supported across historical traces
    VERIFIED = "VERIFIED"                 # Passed logical consistency & counterexample search
    CONTRADICTED = "CONTRADICTED"         # Actively contradicted by known evidence
    REJECTED = "REJECTED"                 # Falsified by counterexample or low empirical support
    UNRESOLVED = "UNRESOLVED"             # Ambiguous or insufficient evidence to verify/reject


class HypothesisType(str, Enum):
    ENTITY_ALIAS = "ENTITY_ALIAS"                   # Type 1: SAME_ENTITY(A, B)
    RELATION = "RELATION"                           # Type 2: A RELATED_TO B
    CAUSAL_RELATION = "CAUSAL_RELATION"             # Type 3: A -> B or A -> ~B
    LATENT_STATE = "LATENT_STATE"                   # Type 4: Unobserved cluster/system state
    INTERMEDIATE_CONCEPT = "INTERMEDIATE_CONCEPT"   # Type 5: Missing mediator A -> ? -> C
    CANDIDATE_RULE = "CANDIDATE_RULE"               # Type 6: Multi-antecedent rule (X AND Y -> Z)


class VerificationMode(str, Enum):
    LOGICAL = "LOGICAL"                   # Deductive consistency with proven axioms
    HISTORICAL = "HISTORICAL"             # Cross-world empirical frequency
    COUNTEREXAMPLE = "COUNTEREXAMPLE"     # Active search for falsifying worlds
    EXTERNAL = "EXTERNAL"                 # Reserved: requires external API/sensor
    HUMAN = "HUMAN"                       # Requires explicit user confirmation


class ConfidenceScores(BaseModel):
    semantic_confidence: float = Field(0.0, description="Confidence from language/semantic embedding similarity")
    relation_confidence: float = Field(0.0, description="Probability score from learned relation proposer")
    empirical_support: float = Field(0.0, description="Ratio of supporting historical observations [0, 1]")
    counterexample_count: int = Field(0, description="Number of observed counterexamples")
    support_count: int = Field(0, description="Number of observed supporting instances")


class HypothesisRecord(BaseModel):
    id: str
    hypothesis_type: HypothesisType
    subject: str                                  # Source entity or premise
    target: str                                   # Target entity or consequent
    relation_name: str                            # e.g., "IMPLIES", "SAME_ENTITY", "CO_OCCURS"
    polarity: bool = True                         # True for positive, False for negative consequent
    status: EpistemicStatus = EpistemicStatus.HYPOTHESIZED
    confidences: ConfidenceScores = Field(default_factory=ConfidenceScores)
    rationale: str = ""
    proposer_system: str = "LearnedProposer"
    created_at_step: int = 0
    verification_mode: Optional[VerificationMode] = None
    verification_notes: str = ""
    value_of_information: float = Field(0.0, description="Number of downstream beliefs unlocked if verified")


class ConditionalBeliefRecord(BaseModel):
    entity: str
    state: str                                    # "TRUE", "FALSE", "UNKNOWN", "CONFLICT"
    is_conditional: bool = False
    required_assumptions: List[str] = Field(default_factory=list) # Hypothesis IDs required
    proof_tree: str = ""
