"""
ACRE-RW: Real-World Software Hypothesis Model & Hypothesis Pool.
Implements typed software hypotheses with multi-dimensional epistemic assessment.

Core Principles:
    - Never expose fake calibrated probabilities.
    - Proposal priority (LOW, MEDIUM, HIGH) != Epistemic truth.
    - Separate evidence sufficiency, counterevidence, predictive reliability, and causal support.
    - Hypothesis fusion tracks source lineage to prevent double-counting.
"""

from __future__ import annotations
import uuid
import time
from enum import Enum
from typing import Dict, List, Any, Optional, Set
from dataclasses import dataclass, field

from src.acre.core.statuses import EpistemicStatus, ProposalPriority, ProvenanceType


class HypothesisType(str, Enum):
    FAULT_LOCATION = "FAULT_LOCATION"
    BEHAVIORAL_RULE = "BEHAVIORAL_RULE"
    DEPENDENCY = "DEPENDENCY"
    CONFIGURATION_CAUSE = "CONFIGURATION_CAUSE"
    REGRESSION_CAUSE = "REGRESSION_CAUSE"
    STATE_TRANSITION = "STATE_TRANSITION"
    DATA_CORRUPTION = "DATA_CORRUPTION"
    CACHE_BEHAVIOR = "CACHE_BEHAVIOR"
    TIMING_OR_RACE = "TIMING_OR_RACE"
    EXTERNAL_DEPENDENCY = "EXTERNAL_DEPENDENCY"
    UNKNOWN_MECHANISM = "UNKNOWN_MECHANISM"


class EvidenceSufficiency(str, Enum):
    NONE = "NONE"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class CounterevidenceStrength(str, Enum):
    NONE = "NONE"
    WEAK = "WEAK"
    STRONG = "STRONG"
    REFUTED = "REFUTED"


class SourceAgreement(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class PredictiveReliability(str, Enum):
    UNTESTED = "UNTESTED"
    RELIABLE = "RELIABLE"
    UNRELIABLE = "UNRELIABLE"
    MIXED = "MIXED"


class CausalSupportStatus(str, Enum):
    NONE = "NONE"
    CORRELATIONAL = "CORRELATIONAL"
    INTERVENTIONAL = "INTERVENTIONAL"
    REPRODUCED = "REPRODUCED"


class ReproductionStatus(str, Enum):
    NOT_ATTEMPTED = "NOT_ATTEMPTED"
    FAILED = "FAILED"
    PARTIAL = "PARTIAL"
    REPRODUCED = "REPRODUCED"


@dataclass
class MultiDimensionalAssessment:
    """Multi-dimensional epistemic state replacing naive scalar confidence."""
    proposal_priority: ProposalPriority = ProposalPriority.MEDIUM
    evidence_sufficiency: EvidenceSufficiency = EvidenceSufficiency.NONE
    counterevidence_strength: CounterevidenceStrength = CounterevidenceStrength.NONE
    source_agreement: SourceAgreement = SourceAgreement.LOW
    predictive_reliability: PredictiveReliability = PredictiveReliability.UNTESTED
    causal_support: CausalSupportStatus = CausalSupportStatus.NONE
    reproduction_status: ReproductionStatus = ReproductionStatus.NOT_ATTEMPTED

    def to_dict(self) -> Dict[str, Any]:
        return {
            "proposal_priority": self.proposal_priority.value,
            "evidence_sufficiency": self.evidence_sufficiency.value,
            "counterevidence_strength": self.counterevidence_strength.value,
            "source_agreement": self.source_agreement.value,
            "predictive_reliability": self.predictive_reliability.value,
            "causal_support": self.causal_support.value,
            "reproduction_status": self.reproduction_status.value,
        }


@dataclass
class SoftwareHypothesis:
    """
    Structured hypothesis explaining a software anomaly or system behavior.
    """
    id: str = field(default_factory=lambda: f"hyp_{uuid.uuid4().hex[:8]}")
    statement: str = ""
    type: HypothesisType = HypothesisType.FAULT_LOCATION
    subjects: List[str] = field(default_factory=list)             # e.g. ["PricingCache", "tenant_id"]
    provider: str = "LLM"                                         # LLM, STATIC, RUNTIME, GIT, PRIOR_INVESTIGATION
    creation_reason: str = ""
    supporting_evidence: List[str] = field(default_factory=list) # Observation IDs
    counter_evidence: List[str] = field(default_factory=list)    # Observation IDs
    predictions: List[str] = field(default_factory=list)         # Prediction IDs
    status: EpistemicStatus = EpistemicStatus.HYPOTHESIZED
    exploration_priority: ProposalPriority = ProposalPriority.MEDIUM
    assessment: MultiDimensionalAssessment = field(default_factory=MultiDimensionalAssessment)
    causal_support_status: CausalSupportStatus = CausalSupportStatus.NONE
    provenance: Dict[str, Any] = field(default_factory=dict)
    lineage: List[str] = field(default_factory=list)              # Track originating sources to detect common ancestor
    target_file: Optional[str] = None
    target_symbol: Optional[str] = None
    target_service: Optional[str] = None
    created_at: float = field(default_factory=time.time)
    last_updated: float = field(default_factory=time.time)

    def add_supporting_evidence(self, obs_id: str, is_intervention: bool = False):
        if obs_id not in self.supporting_evidence:
            self.supporting_evidence.append(obs_id)
        if obs_id in self.counter_evidence:
            self.counter_evidence.remove(obs_id)
        
        # Update multidimensional assessment
        n_supp = len(self.supporting_evidence)
        if n_supp >= 3:
            self.assessment.evidence_sufficiency = EvidenceSufficiency.HIGH
        elif n_supp >= 1:
            self.assessment.evidence_sufficiency = EvidenceSufficiency.MEDIUM

        if is_intervention:
            self.causal_support_status = CausalSupportStatus.INTERVENTIONAL
            self.assessment.causal_support = CausalSupportStatus.INTERVENTIONAL
            self.status = EpistemicStatus.CAUSALLY_SUPPORTED
        elif self.status == EpistemicStatus.HYPOTHESIZED:
            self.status = EpistemicStatus.EMPIRICALLY_SUPPORTED

        self.last_updated = time.time()

    def add_counter_evidence(self, obs_id: str, is_conclusive: bool = False):
        if obs_id not in self.counter_evidence:
            self.counter_evidence.append(obs_id)
        
        n_count = len(self.counter_evidence)
        if is_conclusive or n_count >= 2:
            self.assessment.counterevidence_strength = CounterevidenceStrength.STRONG
            self.status = EpistemicStatus.CONTRADICTED
        else:
            self.assessment.counterevidence_strength = CounterevidenceStrength.WEAK

        self.last_updated = time.time()

    def update_predictive_reliability(self, successes: int, failures: int):
        if successes == 0 and failures == 0:
            self.assessment.predictive_reliability = PredictiveReliability.UNTESTED
        elif failures == 0 and successes > 0:
            self.assessment.predictive_reliability = PredictiveReliability.RELIABLE
        elif successes == 0 and failures > 0:
            self.assessment.predictive_reliability = PredictiveReliability.UNRELIABLE
        else:
            self.assessment.predictive_reliability = PredictiveReliability.MIXED
        self.last_updated = time.time()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "statement": self.statement,
            "type": self.type.value if hasattr(self.type, "value") else str(self.type),
            "subjects": self.subjects,
            "provider": self.provider,
            "creation_reason": self.creation_reason,
            "supporting_evidence": self.supporting_evidence,
            "counter_evidence": self.counter_evidence,
            "predictions": self.predictions,
            "status": self.status.value if hasattr(self.status, "value") else str(self.status),
            "exploration_priority": self.exploration_priority.value if hasattr(self.exploration_priority, "value") else str(self.exploration_priority),
            "assessment": self.assessment.to_dict(),
            "causal_support_status": self.causal_support_status.value if hasattr(self.causal_support_status, "value") else str(self.causal_support_status),
            "provenance": self.provenance,
            "lineage": self.lineage,
            "target_file": self.target_file,
            "target_symbol": self.target_symbol,
            "target_service": self.target_service,
            "created_at": self.created_at,
            "last_updated": self.last_updated,
        }


class HypothesisPool:
    """
    Manages active, evaluated, and merged hypotheses during investigation.
    Performs candidate fusion, tracks lineage, and ranks active hypotheses.
    """

    def __init__(self):
        self.hypotheses: Dict[str, SoftwareHypothesis] = {}
        self.merged_lineage_index: Dict[str, str] = {}  # source_sig -> canonical_hyp_id

    def add_or_merge(self, new_hyp: SoftwareHypothesis) -> SoftwareHypothesis:
        """
        Adds a new hypothesis or merges with an equivalent existing hypothesis.
        Prevents double-counting if providers share the same underlying origin.
        """
        # Formulate canonical match signature: (type, target_file, target_symbol, sorted_subjects)
        norm_file = (new_hyp.target_file or "").strip().lower()
        norm_sym = (new_hyp.target_symbol or "").strip().lower()
        norm_sub = tuple(sorted(s.strip().lower() for s in new_hyp.subjects))
        sig = (new_hyp.type.value, norm_file, norm_sym, norm_sub)

        # Check for existing equivalent hypothesis
        canonical_id = None
        for hyp_id, hyp in self.hypotheses.items():
            h_file = (hyp.target_file or "").strip().lower()
            h_sym = (hyp.target_symbol or "").strip().lower()
            h_sub = tuple(sorted(s.strip().lower() for s in hyp.subjects))
            h_sig = (hyp.type.value, h_file, h_sym, h_sub)
            
            # Exact signature match or strong statement match on target symbol
            if sig == h_sig and (norm_file or norm_sym or norm_sub):
                canonical_id = hyp_id
                break
            elif norm_file and h_file == norm_file and norm_sym and h_sym == norm_sym:
                canonical_id = hyp_id
                break

        if canonical_id is not None:
            existing = self.hypotheses[canonical_id]
            # Merge lineage and provider agreement
            if new_hyp.provider not in existing.lineage:
                existing.lineage.append(new_hyp.provider)
            for lin in new_hyp.lineage:
                if lin not in existing.lineage:
                    existing.lineage.append(lin)
            
            # Multi-provider agreement increases source agreement rating
            unique_lineages = set(existing.lineage)
            if len(unique_lineages) >= 3:
                existing.assessment.source_agreement = SourceAgreement.HIGH
            elif len(unique_lineages) >= 2:
                existing.assessment.source_agreement = SourceAgreement.MEDIUM
            
            # Prioritize higher exploration priority
            priority_rank = {ProposalPriority.LOW: 1, ProposalPriority.MEDIUM: 2, ProposalPriority.HIGH: 3}
            if priority_rank.get(new_hyp.exploration_priority, 1) > priority_rank.get(existing.exploration_priority, 1):
                existing.exploration_priority = new_hyp.exploration_priority
                existing.assessment.proposal_priority = new_hyp.exploration_priority

            # Retain any richer details
            if not existing.target_file and new_hyp.target_file:
                existing.target_file = new_hyp.target_file
            if not existing.target_symbol and new_hyp.target_symbol:
                existing.target_symbol = new_hyp.target_symbol
            if not existing.target_service and new_hyp.target_service:
                existing.target_service = new_hyp.target_service

            existing.last_updated = time.time()
            return existing
        else:
            if new_hyp.provider not in new_hyp.lineage:
                new_hyp.lineage.append(new_hyp.provider)
            self.hypotheses[new_hyp.id] = new_hyp
            return new_hyp

    def get(self, hyp_id: str) -> Optional[SoftwareHypothesis]:
        return self.hypotheses.get(hyp_id)

    def all(self) -> List[SoftwareHypothesis]:
        return list(self.hypotheses.values())

    def active_hypotheses(self) -> List[SoftwareHypothesis]:
        """Returns non-contradicted, non-rejected hypotheses."""
        return [
            h for h in self.hypotheses.values()
            if h.status not in (EpistemicStatus.CONTRADICTED, EpistemicStatus.REJECTED)
        ]

    def rank_for_investigation(self) -> List[SoftwareHypothesis]:
        """
        Ranks hypotheses by multi-dimensional epistemic assessment for exploration.
        Priority order:
        1. Non-contradicted over contradicted
        2. Interventional/Empirical support
        3. Predictive reliability
        4. Source agreement
        5. Proposal priority
        """
        priority_weights = {ProposalPriority.HIGH: 3, ProposalPriority.MEDIUM: 2, ProposalPriority.LOW: 1}
        agreement_weights = {SourceAgreement.HIGH: 3, SourceAgreement.MEDIUM: 2, SourceAgreement.LOW: 1}
        status_weights = {
            EpistemicStatus.CAUSALLY_SUPPORTED: 10,
            EpistemicStatus.EMPIRICALLY_SUPPORTED: 7,
            EpistemicStatus.HYPOTHESIZED: 4,
            EpistemicStatus.UNRESOLVED: 2,
            EpistemicStatus.CONTRADICTED: -5,
            EpistemicStatus.REJECTED: -10,
        }
        
        def score(h: SoftwareHypothesis) -> float:
            s = status_weights.get(h.status, 0) * 10
            s += len(h.supporting_evidence) * 5
            s -= len(h.counter_evidence) * 10
            s += agreement_weights.get(h.assessment.source_agreement, 1) * 2
            s += priority_weights.get(h.exploration_priority, 1) * 1.5
            if h.assessment.predictive_reliability == PredictiveReliability.RELIABLE:
                s += 4
            elif h.assessment.predictive_reliability == PredictiveReliability.UNRELIABLE:
                s -= 4
            return s

        return sorted(self.hypotheses.values(), key=score, reverse=True)
