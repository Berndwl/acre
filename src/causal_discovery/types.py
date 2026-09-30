"""
Formal Causal Epistemic Semantics, Ledger, and Data Models for CR-LDT V8.

Implements the strict epistemic boundary:
- Separates statistical association, temporal precedence, and genuine causality.
- Distinguishes 'NO_COUNTEREXAMPLE_OBSERVED' from 'LOGICALLY_VERIFIED' and 'CAUSALLY_SUPPORTED'.
- Maintains explicit EvidenceLedger with observational and interventional counts.
"""

from __future__ import annotations
from enum import Enum
from typing import List, Dict, Any, Optional, Tuple, Set
from pydantic import BaseModel, Field


class EpistemicStatus(str, Enum):
    OBSERVED = "OBSERVED"                           # Direct sensory input or user assertion
    HYPOTHESIZED = "HYPOTHESIZED"                   # Proposed by neural model / embedding; unverified
    EMPIRICALLY_SUPPORTED = "EMPIRICALLY_SUPPORTED" # Observed association across historical episodes
    CAUSALLY_SUPPORTED = "CAUSALLY_SUPPORTED"       # Verified causal invariance under intervention
    LOGICALLY_PROVEN = "LOGICALLY_PROVEN"           # Deductively proven by symbolic forward chaining
    USER_CONFIRMED = "USER_CONFIRMED"               # Explicitly confirmed by human interaction
    EXTERNALLY_VERIFIED = "EXTERNALLY_VERIFIED"     # Verified by intervention / external sensor oracle
    CONTRADICTED = "CONTRADICTED"                   # Directly contradicted by current evidence
    REJECTED = "REJECTED"                           # Falsified by counterexample or intervention
    UNRESOLVED = "UNRESOLVED"                       # Ambiguous, unidentifiable, or insufficient data


class HypothesisType(str, Enum):
    ASSOCIATION = "ASSOCIATION"                                       # Statistical correlation A <-> B
    TEMPORAL_PRECEDENCE = "TEMPORAL_PRECEDENCE"                       # A precedes B in time (A < B)
    PREDICTIVE_RELATION = "PREDICTIVE_RELATION"                       # A predicts B statistically
    CAUSAL_HYPOTHESIS = "CAUSAL_HYPOTHESIS"                           # do(A) causes change in B
    CONDITIONAL_CAUSAL_HYPOTHESIS = "CONDITIONAL_CAUSAL_HYPOTHESIS"   # (do(A) -> B) ONLY IF C
    LOGICAL_RULE = "LOGICAL_RULE"                                     # Deterministic implication
    ENTITY_EQUIVALENCE = "ENTITY_EQUIVALENCE"                         # A == B (alias)


class VerificationLevel(str, Enum):
    NONE = "NONE"
    NO_COUNTEREXAMPLE_OBSERVED = "NO_COUNTEREXAMPLE_OBSERVED" # Empirical correlation (NOT causal proof)
    CAUSALLY_SUPPORTED = "CAUSALLY_SUPPORTED"                 # Invariance under intervention or conditioning
    LOGICALLY_VERIFIED = "LOGICALLY_VERIFIED"                 # Deductive consistency with proven axioms


class IdentifiabilityStatus(str, Enum):
    IDENTIFIABLE = "IDENTIFIABLE"                             # Causal direction identifiable from data
    UNIDENTIFIABLE = "UNIDENTIFIABLE"                         # Markov equivalent; observational data insufficient
    CONFOUNDED = "CONFOUNDED"                                 # Common cause induces spurious correlation
    COLLIDER_INDUCED = "COLLIDER_INDUCED"                     # Conditioning on collider induces spurious correlation


class EvidenceLedger(BaseModel):
    observational_support: int = Field(0, description="Count of (A=1, B=1) observations")
    observational_counterexamples: int = Field(0, description="Count of (A=1, B=0) observations")
    interventional_support: int = Field(0, description="Count of (do(A=1) -> B=1)")
    interventional_counterexamples: int = Field(0, description="Count of (do(A=1) -> B=0)")
    confounders_considered: List[str] = Field(default_factory=list)
    model_confidence: float = Field(0.0, description="Neural/statistical proposal confidence")
    identifiability_status: IdentifiabilityStatus = IdentifiabilityStatus.IDENTIFIABLE
    verification_level: VerificationLevel = VerificationLevel.NONE


class CausalHypothesisRecord(BaseModel):
    id: str
    hypothesis_type: HypothesisType
    subject: str                                      # Cause or antecedent
    target: str                                       # Effect or consequent
    condition: Optional[str] = None                   # Context conditioning entity (e.g. "backup_failed")
    polarity: bool = True                             # True for positive, False for negative consequent
    status: EpistemicStatus = EpistemicStatus.HYPOTHESIZED
    ledger: EvidenceLedger = Field(default_factory=EvidenceLedger)
    rationale: str = ""
    proposer_system: str = "LearnedProposer"
    value_of_information: float = Field(0.0, description="Uncertainty reduction in downstream graph")
    expected_voi: float = Field(0.0, description="EVI accounting for hypothesis probability")
    risk_weight: float = Field(1.0, description="Consequence weight for risk-weighted VOI")


class DisaggregatedFPR(BaseModel):
    false_logical_promotion_rate: float = 0.0     # Promoted hypotheses that are logically false
    false_association_promotion_rate: float = 0.0 # Spurious statistical correlations
    false_causal_promotion_rate: float = 0.0      # Confounded / non-causal relations claimed as causal
    false_direction_promotion_rate: float = 0.0   # Arrow reversed (effect -> cause claimed)
    false_conditional_promotion_rate: float = 0.0 # Missing context conditioning
