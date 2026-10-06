"""
ACRE Novelty Layer: Deterministic Novelty Detector.
Determines whether expensive LLM reasoning is required or if execution can remain
at the learned knowledge / skill execution level.
"""

from __future__ import annotations
from typing import Dict, List, Any, Optional, Tuple, Set

from src.acre.memory.world_model import PersistentWorldModel
from src.acre.memory.skill_store import SkillStore, Skill
from src.acre.core.types import Hypothesis


class NoveltyDetector:
    """
    Evaluates current state, goal, and feedback to determine if an LLM call is strictly necessary.
    Prevents calling Qwen every step/tick.
    """

    def __init__(
        self,
        world_model: PersistentWorldModel,
        skill_store: SkillStore,
    ):
        self.world_model = world_model
        self.skill_store = skill_store
        self.seen_entities: Set[str] = set()

    def should_trigger_llm(
        self,
        current_state: Dict[str, Any],
        current_goal: str,
        active_hypotheses: List[Hypothesis],
        last_action_mismatch: bool = False,
        last_skill_failed: bool = False,
        conflicts_count: int = 0,
    ) -> Tuple[bool, str, str]:
        """
        Returns:
            should_call: bool
            trigger_reason: str
            call_category: str (HYPOTHESIS, PLANNING, RECOVERY, or NONE)
        """
        # 1. Recovery Trigger: Last action produced unexpected mismatch or skill failed
        if last_action_mismatch:
            return True, "MODEL_MISMATCH: Observed state contradicted verified mechanic", "RECOVERY"
        if last_skill_failed:
            return True, "SKILL_FAILURE: Reusable procedure failed to produce expected outcome", "RECOVERY"

        # 2. Conflict Trigger: Persistent contradiction detected in Belnap lattice
        if conflicts_count > 0:
            return True, f"EPISTEMIC_CONFLICT: {conflicts_count} contradictory propositions detected", "RECOVERY"

        # 3. Novelty Trigger: Unseen object encountered
        visible = current_state.get("visible_objects", [])
        new_objects = [obj for obj in visible if obj not in self.seen_entities]
        if new_objects:
            self.seen_entities.update(new_objects)
            return True, f"NOVEL_OBJECT: Encountered previously unseen entities: {', '.join(new_objects)}", "HYPOTHESIS"

        # 4. Planning Trigger: Check if a validated skill exists for current goal
        compatible_skill = self.skill_store.find_compatible_skill(current_goal, current_state)
        if compatible_skill:
            # Skill exists! No need to call LLM!
            return False, f"SKILL_COVERS_GOAL: Validated skill {compatible_skill.skill_id} available", "NONE"

        # 5. Hypothesis Depletion Trigger: No active hypotheses and goal unachieved
        active_hyps = [h for h in active_hypotheses if h.status.value in ("HYPOTHESIZED", "TESTING")]
        if len(active_hyps) < 2:
            return True, "HYPOTHESIS_DEPLETION: Insufficient candidate hypotheses in ledger", "HYPOTHESIS"

        # If goal is known but no plan exists
        return True, f"UNPLANNED_GOAL: No known plan for goal '{current_goal}'", "PLANNING"
