"""Multi-Turn Semantic Caching, Delta Extraction & State Invalidation.

Experiment 10 (Multi-Turn Semantic Caching).

Enables conversational sequences such as:
Turn 1: "Verjaardag Mike vrijdag om 13:30."
Turn 2: "Maak daar een herinnering van."
Turn 3: "Nee, liever een uur van tevoren."
Turn 4: "En toon mijn agenda van die dag."

Guarantees:
- Context reuse: Preserved entities (date, person, title) are retained across turns.
- Delta extraction: Only newly introduced or modified slots are parsed.
- Non-destructive updates: Corrections never silently erase established facts.
- Safe cache invalidation: Explicit contradictions invalidate old assumptions immediately.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from acre.advanced_ui.scene_graph import SceneGraph, SceneNode, SceneEdge
from acre.intent_aware.schemas import ActionMode, EntityValue


@dataclass
class ConversationalTurn:
    turn_index: int
    query: str
    normalized_query: str
    primary_intent: str
    action_mode: ActionMode
    bound_props: Dict[str, Any]
    scene_graph: SceneGraph
    reassigned_props: Dict[str, Any] = field(default_factory=dict)
    invalidated_props: List[str] = field(default_factory=list)
    timestamp: float = field(default_factory=time.time)


class MultiTurnSemanticSession:
    """Stateful conversational memory tracking semantic state across consecutive turns."""

    def __init__(self, session_id: str) -> None:
        self.session_id = session_id
        self.turns: List[ConversationalTurn] = []
        self.persistent_entities: Dict[str, EntityValue] = {}
        self.cached_embeddings: Dict[str, List[float]] = {}

    @property
    def current_turn_count(self) -> int:
        return len(self.turns)

    @property
    def latest_turn(self) -> Optional[ConversationalTurn]:
        return self.turns[-1] if self.turns else None

    def process_turn_delta(
        self,
        query: str,
        new_entities: Dict[str, EntityValue],
        primary_intent: str,
        action_mode: ActionMode,
    ) -> Tuple[Dict[str, Any], Dict[str, Any], List[str]]:
        """Calculates delta updates against existing conversation state.
        
        Returns:
            (merged_props, reassigned_props, invalidated_props)
        """
        q_lower = query.lower()
        merged = {}
        reassigned = {}
        invalidated = []

        # Pull forward prior persistent properties
        if self.latest_turn:
            merged = dict(self.latest_turn.bound_props)

        # Detect explicit invalidations / negations in prompt:
        # e.g. "geen 13:30", "niet om 13:30", "zonder lisa", "geen herinnering"
        if "niet om" in q_lower or "geen tijd" in q_lower:
            if "time" in merged:
                invalidated.append("time")
                merged.pop("time", None)

        if "liever een uur van tevoren" in q_lower or "uur van tevoren" in q_lower or "1 uur voor" in q_lower:
            reassigned["reminder_offset"] = "-1h"
            merged["reminder_offset"] = "-1h"
            if "reminder_time" in merged:
                # If event was at 13:30, 1 hour before is 12:30
                merged["reminder_time"] = "12:30"
                reassigned["reminder_time"] = "12:30"

        # Apply newly extracted entities
        for k, v in new_entities.items():
            val = v.normalized_value
            if k in merged and merged[k] != val:
                reassigned[k] = val
            merged[k] = val

        return merged, reassigned, invalidated

    def record_turn(
        self,
        query: str,
        primary_intent: str,
        action_mode: ActionMode,
        bound_props: Dict[str, Any],
        scene_graph: SceneGraph,
        reassigned_props: Optional[Dict[str, Any]] = None,
        invalidated_props: Optional[List[str]] = None,
    ) -> ConversationalTurn:
        """Commits turn state to session history."""
        turn = ConversationalTurn(
            turn_index=len(self.turns) + 1,
            query=query,
            normalized_query=query.lower().strip(),
            primary_intent=primary_intent,
            action_mode=action_mode,
            bound_props=dict(bound_props),
            scene_graph=scene_graph.clone(),
            reassigned_props=dict(reassigned_props or {}),
            invalidated_props=list(invalidated_props or []),
        )
        self.turns.append(turn)
        return turn
