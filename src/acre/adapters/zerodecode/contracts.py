"""ACRE Adapters: Zero-Decode - Domain & Governance Contracts.

Defines data contracts for Tree-Masked Zero-Decode AST Evaluation,
Domain-Conditional PMI (DC-PMI) calibration, and Tripartite Tool-Routing Governance.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional
import numpy as np

from src.acre.adapters.visual.contracts import VisualPolicyAction
from src.acre.core.statuses import EpistemicStatus


class ZeroDecodeDiagnosticState(str, Enum):
    """Diagnostic state of the Zero-Decode tree evaluation."""
    SINGLETON_EXECUTE = "SINGLETON_EXECUTE"      # Exactly 1 candidate in prediction set -> EXECUTE
    AMBIGUOUS_CLARIFY = "AMBIGUOUS_CLARIFY"      # Multiple candidates plausible -> CLARIFY
    OOD_ESCALATE = "OOD_ESCALATE"                # Prediction set empty or top prob below confidence floor -> ESCALATE
    NO_FIT_ESCALATE = "NO_FIT_ESCALATE"          # No candidate fits: abstain candidate won or candidate mass too low -> ESCALATE


@dataclass
class ZeroDecodeCandidate:
    """A structured candidate action, tool-call, or AST branch to be evaluated."""
    candidate_id: str                            # Unique identifier (e.g. 'tool:db_query')
    payload: Dict[str, Any]                      # Canonical JSON AST dictionary
    tokens: Optional[List[int]] = None           # Optional pre-tokenized token sequence
    description: str = ""                        # Optional human-readable description
    schema_order: Optional[List[str]] = None     # Optional deterministic key serialization order

    def to_dict(self) -> Dict[str, Any]:
        return {
            "candidate_id": self.candidate_id,
            "payload": self.payload,
            "description": self.description,
        }


@dataclass
class ZeroDecodeScoreDetail:
    """Detailed score breakdown for a single candidate branch in the Prefix-Trie."""
    candidate_id: str
    token_length: int
    raw_log_likelihood: float                    # S_sum = sum_t log P(t_k,t | x, t_k,<t)
    mean_log_likelihood: float                   # S_mean = (1 / L_k) * S_sum
    null_prior_log_likelihood: float             # log P(T_k | x_null)
    dc_pmi_score: float                          # S_sum - alpha * log P(T_k | x_null)
    posterior_probability: float                 # Calibrated posterior probability P(T_k | x)
    in_prediction_set: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "candidate_id": self.candidate_id,
            "token_length": int(self.token_length),
            "raw_log_likelihood": round(float(self.raw_log_likelihood), 4),
            "mean_log_likelihood": round(float(self.mean_log_likelihood), 4),
            "null_prior_log_likelihood": round(float(self.null_prior_log_likelihood), 4),
            "dc_pmi_score": round(float(self.dc_pmi_score), 4),
            "posterior_probability": round(float(self.posterior_probability), 4),
            "in_prediction_set": bool(self.in_prediction_set),
        }


@dataclass
class ZeroDecodeInferenceResult:
    """Result of single-pass Zero-Decode AST evaluation across K candidates."""
    selected_candidate_id: str
    selected_payload: Dict[str, Any]
    posterior_probability: float
    conformal_prediction_set: List[str]
    policy_action: VisualPolicyAction
    epistemic_status: EpistemicStatus
    diagnostic_state: ZeroDecodeDiagnosticState
    scores: Dict[str, ZeroDecodeScoreDetail]
    naive_total_tokens: int                      # Tokens if all K candidates were evaluated separately
    evaluated_node_count: int                    # Actual active batch tokens evaluated in Trie
    elided_leaf_count: int                       # Terminal leaf projections saved
    compression_ratio: float                     # Fraction of tokens saved (1 - M / naive_total)
    latency_ms: float = 0.0
    explanation: str = ""
    candidate_mass: float = 1.0                  # P(any real candidate | x) before renormalising over candidates

    @property
    def declined(self) -> bool:
        return self.diagnostic_state == ZeroDecodeDiagnosticState.NO_FIT_ESCALATE

    @property
    def is_singleton(self) -> bool:
        return len(self.conformal_prediction_set) == 1

    def to_dict(self) -> Dict[str, Any]:
        return {
            "selected_candidate_id": self.selected_candidate_id,
            "selected_payload": self.selected_payload,
            "posterior_probability": round(float(self.posterior_probability), 4),
            "conformal_prediction_set": list(self.conformal_prediction_set),
            "is_singleton": self.is_singleton,
            "policy_action": self.policy_action.value,
            "epistemic_status": self.epistemic_status.value,
            "diagnostic_state": self.diagnostic_state.value,
            "naive_total_tokens": int(self.naive_total_tokens),
            "evaluated_node_count": int(self.evaluated_node_count),
            "elided_leaf_count": int(self.elided_leaf_count),
            "compression_ratio": round(float(self.compression_ratio), 4),
            "latency_ms": round(float(self.latency_ms), 4),
            "explanation": self.explanation,
            "candidate_mass": round(float(self.candidate_mass), 4),
            "declined": self.declined,
            "candidate_scores": {k: v.to_dict() for k, v in self.scores.items()},
        }
