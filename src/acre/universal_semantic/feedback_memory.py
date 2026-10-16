"""ACRE Cross-Lingual Feedback & Ephemeral Memory (Experiment 12).

Maintains conversational state, applies typed user corrections across languages,
and preserves slot-level provenance without language bias.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from acre.intent_aware.schemas import EntityValue


@dataclass
class ConversationalTurn:
    turn_id: int
    raw_query: str
    language: Optional[str]
    active_component: str
    canonical_intent: str
    bound_entities: Dict[str, EntityValue]
    timestamp: float = field(default_factory=time.time)


@dataclass
class CorrectionDelta:
    corrected_slots: Dict[str, Any]  # slot -> new value
    suppressed_slots: List[str]      # slots to remove
    preserved_slots: Dict[str, Any]   # slots kept from prior turn
    target_component: str
    provenance: str = "USER_CORRECTION"


class CrossLingualFeedbackMemory:
    """Manages cross-lingual conversational corrections and memory."""

    def __init__(self) -> None:
        self.turns: List[ConversationalTurn] = []
        self.learned_preferences: Dict[str, Any] = {}

    def record_turn(
        self,
        raw_query: str,
        active_component: str,
        canonical_intent: str,
        bound_entities: Dict[str, EntityValue],
        language: Optional[str] = None,
    ) -> ConversationalTurn:
        turn = ConversationalTurn(
            turn_id=len(self.turns) + 1,
            raw_query=raw_query,
            language=language,
            active_component=active_component,
            canonical_intent=canonical_intent,
            bound_entities=dict(bound_entities),
        )
        self.turns.append(turn)
        return turn

    def apply_correction(
        self,
        correction_query: str,
        detected_correction_slots: Dict[str, Any],
        suppress_slots: Optional[List[str]] = None,
        new_component: Optional[str] = None,
    ) -> CorrectionDelta:
        if not self.turns:
            return CorrectionDelta(
                corrected_slots=detected_correction_slots,
                suppressed_slots=suppress_slots or [],
                preserved_slots={},
                target_component=new_component or "generic_card",
            )

        last_turn = self.turns[-1]
        suppress_list = list(suppress_slots or [])
        preserved: Dict[str, Any] = {}

        # Preserve existing entities that are not suppressed or overwritten
        for k, v in last_turn.bound_entities.items():
            if k not in suppress_list and k not in detected_correction_slots:
                preserved[k] = v.normalized_value

        target_comp = new_component or last_turn.active_component

        # Update last turn in memory
        updated_entities = dict(last_turn.bound_entities)
        for s in suppress_list:
            updated_entities.pop(s, None)
        for k, val in detected_correction_slots.items():
            updated_entities[k] = EntityValue(
                name=k,
                entity_type="correction",
                raw_value=str(val),
                normalized_value=val,
                confidence=1.0,
                provenance="USER_CORRECTION",
            )

        self.record_turn(
            raw_query=correction_query,
            active_component=target_comp,
            canonical_intent=last_turn.canonical_intent,
            bound_entities=updated_entities,
        )

        return CorrectionDelta(
            corrected_slots=detected_correction_slots,
            suppressed_slots=suppress_list,
            preserved_slots=preserved,
            target_component=target_comp,
        )
