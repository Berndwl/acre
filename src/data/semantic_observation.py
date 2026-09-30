"""
CR-LDT V4 Semantic Data Structures: Rich Semantic Observations, Provenance, and Uncertainty-Aware Graphs.

Moves beyond primitive Boolean facts to support:
1. Semantic Observation Objects with explicit predicates, values, units, polarities, confidences, and evidence types.
2. Fine-grained Evidence Categorization:
   - EXPLICIT_EVIDENCE: Direct assertions ("The pump is operational")
   - OBSERVATION: Quantitative/metric telemetry ("Pressure measured at 4.2 bar")
   - INFERRED_EVIDENCE: Derived via explicit textual rule ("Pressure > 3.0 bar implies operational")
   - UNCERTAIN_EVIDENCE: Lower-confidence or speculative sources
   - UNKNOWN: Explicit lack of information
3. Source Provenance:
   - Sentence ID, text span, source type (SYSTEM_LOG, USER_CHAT, TOOL, FILE, etc.), derivation path.
4. Confidence & Calibration Attributes.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Dict, Tuple, Optional, Any, Union
import torch

from src.data.graph_deduction import (
    RELATION_IMPLIES,
    RELATION_NOT_IMPLIES,
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
)


class SemanticEvidenceType(str, Enum):
    EXPLICIT_EVIDENCE = "EXPLICIT_EVIDENCE"
    OBSERVATION = "OBSERVATION"
    INFERRED_EVIDENCE = "INFERRED_EVIDENCE"
    UNCERTAIN_EVIDENCE = "UNCERTAIN_EVIDENCE"
    UNKNOWN = "UNKNOWN"
    CONFLICT = "CONFLICT"


class SourceType(str, Enum):
    RAW_TEXT = "RAW_TEXT"
    SYSTEM_LOG = "SYSTEM_LOG"
    USER_CHAT = "USER_CHAT"
    TOOL_OUTPUT = "TOOL_OUTPUT"
    FILE_CONTENT = "FILE_CONTENT"
    CALENDAR_EVENT = "CALENDAR_EVENT"
    SENSOR_FEED = "SENSOR_FEED"


@dataclass
class ProvenanceRecord:
    source_type: SourceType = SourceType.RAW_TEXT
    sentence_idx: Optional[int] = None
    raw_sentence: str = ""
    char_span: Optional[Tuple[int, int]] = None
    rule_id: Optional[str] = None
    parent_provenances: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source_type": self.source_type.value,
            "sentence_idx": self.sentence_idx,
            "raw_sentence": self.raw_sentence,
            "char_span": list(self.char_span) if self.char_span else None,
            "rule_id": self.rule_id,
            "parent_provenances": self.parent_provenances,
        }


@dataclass
class SemanticObservation:
    """
    Structured semantic observation object.
    Supports qualitative and quantitative assertions.
    """
    subject: str
    predicate: str
    object: Optional[str] = None
    value: Optional[float] = None
    unit: Optional[str] = None
    polarity: str = "POSITIVE"             # "POSITIVE" or "NEGATIVE"
    confidence: float = 1.0               # Calibrated probability in [0, 1]
    evidence_type: SemanticEvidenceType = SemanticEvidenceType.EXPLICIT_EVIDENCE
    provenance: ProvenanceRecord = field(default_factory=ProvenanceRecord)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "subject": self.subject,
            "predicate": self.predicate,
            "object": self.object,
            "value": self.value,
            "unit": self.unit,
            "polarity": self.polarity,
            "confidence": round(self.confidence, 4),
            "evidence_type": self.evidence_type.value,
            "provenance": self.provenance.to_dict(),
        }


@dataclass
class SemanticRule:
    """
    Explicit textual rule governing quantitative observations or conditionals.
    Example: 'Latency > 500 ms implies degraded = TRUE'
    """
    rule_id: str
    target_property: str
    operator: str                         # ">", "<", ">=", "<=", "=="
    threshold_value: float
    derived_predicate: str
    derived_polarity: str                 # "POSITIVE" or "NEGATIVE"
    provenance: ProvenanceRecord = field(default_factory=ProvenanceRecord)


@dataclass
class SemanticRelationEdge:
    source_entity: str
    target_entity: str
    relation_type: int                    # RELATION_IMPLIES or RELATION_NOT_IMPLIES
    confidence: float = 1.0
    provenance: ProvenanceRecord = field(default_factory=ProvenanceRecord)
    is_critical: bool = False             # Whether this edge lies on the deduction chain to a query candidate


@dataclass
class SemanticGraphV4:
    """
    Uncertainty-aware reasoning graph representation produced by V4 Semantic Compiler.
    Directly feeds into CR-LDT while retaining full provenance and observation tracking.
    """
    problem_id: str
    num_entities: int
    entity_names: List[str]
    entity_embs: torch.Tensor             # [N, D]
    edge_index: torch.Tensor              # [2, M]
    edge_type: torch.Tensor               # [M]
    edge_mask: torch.Tensor               # [M] bool
    edge_confidences: torch.Tensor        # [M] float
    initial_evidence: torch.Tensor        # [N, 4] categorical simplex (or confidence-weighted)
    candidate_entities: torch.Tensor      # [K] canonical indices
    candidate_mask: torch.Tensor          # [K] bool
    
    # Rich semantic metadata
    observations: List[SemanticObservation] = field(default_factory=list)
    relation_edges: List[SemanticRelationEdge] = field(default_factory=list)
    relevance_scores: Dict[int, float] = field(default_factory=dict) # sentence_idx -> score
    provenance_traces: Dict[str, Any] = field(default_factory=dict)
    abstain_from_prediction: bool = False
    abstention_reason: Optional[str] = None
