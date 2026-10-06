"""
ACRE Memory Layer: Context Retrieval Engine.
Enforces the Small-Context Constraint (N <= 25) for local reasoning and Qwen prompting.
Selects only knowledge relevant to current entities, location, goal, and hypothesis neighborhood.
"""

from __future__ import annotations
import time
from typing import Dict, List, Any, Optional, Set

from src.acre.memory.event_store import EventStore, EventRecord
from src.acre.memory.world_model import PersistentWorldModel, LearnedMechanic
from src.acre.memory.skill_store import SkillStore, Skill
from src.acre.core.types import Hypothesis


class ContextRetriever:
    """
    Filters and formats persistent memory into a compact local micro-world (N <= 25).
    Prevents context blowup in ACRE reasoning and LLM prompts.
    """

    def __init__(
        self,
        event_store: EventStore,
        world_model: PersistentWorldModel,
        skill_store: SkillStore,
        max_context_entities: int = 25,
    ):
        self.event_store = event_store
        self.world_model = world_model
        self.skill_store = skill_store
        self.max_context_entities = max_context_entities
        self.last_retrieval_latency_ms = 0.0

    def retrieve_context(
        self,
        current_state: Dict[str, Any],
        current_goal: str,
        active_hypotheses: Optional[List[Hypothesis]] = None,
        max_events: int = 5,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()

        # Identify focal entities
        focal_entities: Set[str] = set()
        location = current_state.get("location")
        if location:
            focal_entities.add(str(location))

        visible_objects = current_state.get("visible_objects", [])
        for obj in visible_objects:
            focal_entities.add(str(obj))

        inventory = current_state.get("inventory", {})
        if isinstance(inventory, dict):
            for item in inventory.keys():
                focal_entities.add(str(item))
        elif isinstance(inventory, list):
            for item in inventory:
                focal_entities.add(str(item))

        # Add goal entity
        for part in current_goal.split("_"):
            if part.startswith("item") or part.startswith("object") or part.startswith("L"):
                focal_entities.add(part)

        # 1. Retrieve Relevant Mechanics
        relevant_mechanics: List[Dict[str, Any]] = []
        for m in self.world_model.get_supported_mechanics():
            m_when = m.when
            m_target = str(m_when.get("target", ""))
            m_action = str(m_when.get("action", ""))
            m_effects = [str(k) for k in m.effect.keys()]

            # If mechanic touches any focal entity or goal
            if m_target in focal_entities or any(e in focal_entities for e in m_effects) or m_target in current_goal:
                relevant_mechanics.append(m.to_dict())

        # 2. Retrieve Relevant Skills
        relevant_skills: List[Dict[str, Any]] = []
        for sk in self.skill_store.get_validated_skills():
            if sk.goal == current_goal or any(e in sk.goal for e in focal_entities):
                relevant_skills.append(sk.to_dict())

        # 3. Retrieve Relevant Past Events
        all_recent_events = self.event_store.query_events(limit=50)
        relevant_events: List[Dict[str, Any]] = []
        for ev in reversed(all_recent_events):
            act_target = str(ev.action.get("target", ""))
            if act_target in focal_entities:
                relevant_events.append(ev.to_dict())
                if len(relevant_events) >= max_events:
                    break

        # 4. Filter active hypotheses neighborhood
        relevant_hyps: List[Dict[str, Any]] = []
        if active_hypotheses:
            for h in active_hypotheses:
                if h.subject in focal_entities or h.target in focal_entities or h.target in current_goal:
                    relevant_hyps.append(h.to_dict())

        self.last_retrieval_latency_ms = round((time.perf_counter() - t0) * 1000, 2)

        return {
            "focal_entities": list(focal_entities)[:self.max_context_entities],
            "relevant_mechanics": relevant_mechanics[:10],
            "relevant_skills": relevant_skills[:5],
            "relevant_events": relevant_events,
            "relevant_hypotheses": relevant_hyps[:10],
            "retrieval_latency_ms": self.last_retrieval_latency_ms,
        }
