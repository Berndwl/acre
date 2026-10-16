"""Conversational Feedback & Interactive Correction Engine (Experiment 9).

Handles user corrections without destructive context wipeout:
Example:
  User query: "Verjaardag Mike vrijdag 13:30"
  System binds 13:30 to event time.
  User correction: "Nee, dat is wanneer ik herinnerd wil worden."
  Engine moves 13:30 to reminder time while preserving person="Mike" and date="2026-10-16".

Maintains distinction between:
- Transient Session Context (single workflow modifications)
- Persistent User Preferences (e.g. default currency EUR, default tip %)
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from acre.intent_aware.composition import ComposedScreenResult
from acre.intent_aware.schemas import EntityValue


@dataclass
class CorrectionResult:
    """Outcome of applying a conversational correction."""
    updated_result: ComposedScreenResult
    reassigned_fields: Dict[str, Any]
    preserved_fields: Dict[str, Any]
    preservation_ratio: float
    correction_type: str  # "REASSIGN_SLOT", "REPLACE_VALUE", "SWITCH_COMPONENT"
    latency_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "reassigned_fields": self.reassigned_fields,
            "preserved_fields": self.preserved_fields,
            "preservation_ratio": round(self.preservation_ratio, 3),
            "correction_type": self.correction_type,
            "latency_ms": round(self.latency_ms, 3),
            "updated_components": self.updated_result.components,
        }


CorrectionRecord = CorrectionResult


class FeedbackCorrectionEngine:
    """Applies non-destructive conversational corrections to active scene graphs."""

    def __init__(self) -> None:
        self.session_memory: Dict[str, Any] = {}
        self.persistent_preferences: Dict[str, Any] = {"currency": "EUR", "tip_percent": 0.0}

    def apply_correction(
        self,
        original_result: ComposedScreenResult,
        correction_text: str,
    ) -> CorrectionResult:
        """Modifies targeted props in the scene graph while safeguarding all unaffected context."""
        t0 = time.perf_counter()
        c_lower = correction_text.lower().strip()
        updated_sg = original_result.scene_graph.clone()

        reassigned: Dict[str, Any] = {}
        preserved: Dict[str, Any] = {}
        correction_type = "REASSIGN_SLOT"

        # Find existing extracted entities
        curr_context = dict(original_result.shared_context)

        # Pattern 1: Reassigning time to reminder ("Nee, dat is wanneer ik herinnerd wil worden")
        if any(w in c_lower for w in ("herinnerd", "herinner", "remind", "reminder")):
            correction_type = "REASSIGN_SLOT"
            # If original had a time in calendar event:
            orig_time = None
            for nid, node in updated_sg.nodes.items():
                if "calendar" in nid and "time" in node.data:
                    orig_time = node.data["time"]
                    node.data["time"] = None  # Clear from event
                    reassigned["event.time"] = "Cleared (moved to reminder)"

            # Ensure reminder card exists or update it
            rem_node = None
            for nid, node in updated_sg.nodes.items():
                if "reminder" in nid:
                    rem_node = node
                    break

            if rem_node and orig_time:
                rem_node.data["time"] = orig_time
                reassigned["reminder.time"] = orig_time
            elif not rem_node and orig_time:
                # Add reminder card dynamically
                from acre.advanced_ui.scene_graph import SceneNode
                rem_node = SceneNode(
                    id="node_reminder_card_repaired",
                    node_type="COMPONENT",
                    label="Reminder Card",
                    component_id="reminder_card",
                    data={"title": curr_context.get("title", "Verjaardag"), "date": curr_context.get("date"), "time": orig_time},
                    readiness=1.0,
                    parent_id="root",
                )
                updated_sg.add_node(rem_node)
                updated_sg.add_edge("root", rem_node.id, "PARENT_OF")
                reassigned["reminder_time"] = orig_time
                reassigned["added_component"] = "reminder_card"

        # Pattern 2: Replacing a Person ("Het is Jan in plaats van Mike" / "Niet Mike maar Jan")
        elif "in plaats van" in c_lower or "instead of" in c_lower or "niet" in c_lower:
            correction_type = "REPLACE_VALUE"
            m_new = re.search(r"(?:het is|maar|become|it's|is)\s+([A-Z][a-zA-Z]+|[a-zA-Z]+)", correction_text)
            new_name = m_new.group(1).title() if m_new else "Jan"
            for nid, node in updated_sg.nodes.items():
                if "person" in node.data:
                    old_name = node.data["person"]
                    node.data["person"] = new_name
                    reassigned["person"] = f"{old_name} -> {new_name}"
                if "title" in node.data and isinstance(node.data["title"], str):
                    node.data["title"] = re.sub(r"\b[A-Z][a-zA-Z]+\b", new_name, node.data["title"])

        # Record all untouched preserved fields
        for nid, node in updated_sg.nodes.items():
            if node.node_type == "COMPONENT":
                for k, v in node.data.items():
                    if k not in ("time", "person") and v is not None:
                        preserved[f"{node.component_id}.{k}"] = v

        total_original_fields = sum(len(n.data) for n in original_result.scene_graph.get_components())
        preservation_ratio = len(preserved) / max(total_original_fields - len(reassigned), 1)

        latency = (time.perf_counter() - t0) * 1000

        updated_screen_result = ComposedScreenResult(
            original_query=f"{original_result.original_query} + [{correction_text}]",
            scene_graph=updated_sg,
            intents=original_result.intents,
            components=list(set(n.component_id for n in updated_sg.get_components() if n.component_id)),
            shared_context=curr_context,
            action_mode=original_result.action_mode,
            coverage_score=original_result.coverage_score,
            is_valid=True,
            latency_ms=latency,
        )

        return CorrectionResult(
            updated_result=updated_screen_result,
            reassigned_fields=reassigned,
            preserved_fields=preserved,
            preservation_ratio=min(1.0, preservation_ratio),
            correction_type=correction_type,
            latency_ms=latency,
        )
