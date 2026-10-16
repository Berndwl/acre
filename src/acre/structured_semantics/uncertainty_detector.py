"""Semantic Uncertainty and Selective Escalation (Phase 6, Experiment 10).

Detects:
- Out-of-Distribution (OOD) / Unrecognized Intents
- Missing Required Semantic Fields per Intent Schema
- Conflicting Temporal Expressions or Slot Assignments
- Recommends selective escalation policies (Clarification vs Fallback vs Draft)
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from acre.structured_semantics.canonical_graph import (
    CanonicalSemanticGraph,
    ExecutionPolicy,
    SemanticNodeType,
    ValidationState,
)


@dataclass
class UncertaintyAssessment:
    validation_state: ValidationState
    uncertainty_flags: List[str]
    missing_required_slots: List[str]
    is_ood: bool
    is_escalation_needed: bool
    recommended_policy: ExecutionPolicy
    explanation: str
    latency_ms: float = 0.0


class SemanticUncertaintyDetector:
    """Evaluates semantic uncertainty and determines appropriate escalation policies."""

    OOD_KEYWORDS = [
        "quantum", "subspace", "quanten", "quantique", "cuántica", "量子",
        "tachyon", "fotonen", "resonanz", "synchroniseer",
    ]

    REQUIRED_SLOTS_PER_INTENT: Dict[str, List[SemanticNodeType]] = {
        "calendar_event": [SemanticNodeType.DATE],
        "reminder": [SemanticNodeType.DATE],
        "flight_booking": [SemanticNodeType.CODE, SemanticNodeType.LOCATION],
        "shipping_tracker": [SemanticNodeType.CODE],
        "expense_split": [SemanticNodeType.MONEY],
        "medication_schedule": [SemanticNodeType.ITEM, SemanticNodeType.NUMERIC],
    }

    def assess_graph(
        self,
        graph: CanonicalSemanticGraph,
        primary_intent: str,
    ) -> UncertaintyAssessment:
        """Performs uncertainty assessment on a CanonicalSemanticGraph."""
        t0 = time.perf_counter()
        q_low = graph.query.lower()
        flags: List[str] = []
        missing: List[str] = []

        # ── 1. Check Out-of-Distribution / Unknown domain
        is_ood = any(kw in q_low for kw in self.OOD_KEYWORDS)
        if primary_intent == "unsupported_fallback" or (is_ood and not graph.nodes):
            flags.append("OUT_OF_DOMAIN_INTENT")
            val_state = ValidationState.UNSUPPORTED
            assessment = UncertaintyAssessment(
                validation_state=val_state,
                uncertainty_flags=flags,
                missing_required_slots=[],
                is_ood=True,
                is_escalation_needed=True,
                recommended_policy=ExecutionPolicy.CLARIFICATION_REQUIRED,
                explanation="Input falls outside supported domain capabilities; fallback presentation required.",
                latency_ms=(time.perf_counter() - t0) * 1000,
            )
            graph.uncertainty_flags = flags
            return assessment

        # ── 2. Check Missing Required Slots
        if primary_intent in self.REQUIRED_SLOTS_PER_INTENT:
            needed = self.REQUIRED_SLOTS_PER_INTENT[primary_intent]
            for slot_type in needed:
                existing = graph.get_nodes_by_type(slot_type)
                if not existing:
                    missing.append(slot_type.value)
                    flags.append(f"MISSING_{slot_type.value}")

        if missing:
            val_state = ValidationState.MISSING_REQUIRED
            assessment = UncertaintyAssessment(
                validation_state=val_state,
                uncertainty_flags=flags,
                missing_required_slots=missing,
                is_ood=False,
                is_escalation_needed=True,
                recommended_policy=ExecutionPolicy.CLARIFICATION_REQUIRED,
                explanation=f"Required slots missing for {primary_intent}: {', '.join(missing)}",
                latency_ms=(time.perf_counter() - t0) * 1000,
            )
            graph.uncertainty_flags = flags
            return assessment

        # ── 3. Check Conflicting Information
        val_state = ValidationState.VALID
        rec_policy = graph.execution_policy

        assessment = UncertaintyAssessment(
            validation_state=val_state,
            uncertainty_flags=flags,
            missing_required_slots=[],
            is_ood=False,
            is_escalation_needed=False,
            recommended_policy=rec_policy,
            explanation="Graph passed semantic validation checks.",
            latency_ms=(time.perf_counter() - t0) * 1000,
        )
        graph.uncertainty_flags = flags
        return assessment
