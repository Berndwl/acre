"""
ACRE-RW: Skill Composition & Gap Detection.
Chains diagnostic skill contracts to achieve complex multi-step goals.
Detects missing transitions (SKILL_GAP) so the system only queries the LLM for missing parts.
"""

from __future__ import annotations
import uuid
import time
from typing import Dict, List, Any, Optional, Set, Tuple
from dataclasses import dataclass, field

from src.acre.memory.skill_store import SkillStatus
from src.acre.realworld.skills.contract import SkillContract


@dataclass
class SkillGapRecord:
    """Represents an impassable state transition in a composed plan."""
    id: str = field(default_factory=lambda: f"gap_{uuid.uuid4().hex[:8]}")
    goal: str = ""
    current_facts: List[str] = field(default_factory=list)
    desired_effect: str = ""
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "goal": self.goal,
            "current_facts": self.current_facts,
            "desired_effect": self.desired_effect,
            "timestamp": self.timestamp,
        }


@dataclass
class ComposedPlan:
    goal: str
    skills: List[SkillContract]
    gaps: List[SkillGapRecord] = field(default_factory=list)
    is_complete: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "goal": self.goal,
            "skills": [s.to_dict() for s in self.skills],
            "gaps": [g.to_dict() for g in self.gaps],
            "is_complete": self.is_complete,
        }


class SkillComposer:
    """
    Composes validated and reusable skills into multi-stage investigation procedures.
    """

    def __init__(self, available_skills: Optional[List[SkillContract]] = None):
        self.skills: Dict[str, SkillContract] = {}
        for s in (available_skills or []):
            self.skills[s.id] = s

    def add_skill(self, skill: SkillContract):
        self.skills[skill.id] = skill

    def compose(
        self,
        target_goal: str,
        initial_facts: Set[str],
        max_depth: int = 5,
    ) -> ComposedPlan:
        """
        Attempts forward search from initial_facts to achieve target_goal using available skills.
        """
        curr_facts = set(initial_facts)
        executed_chain: List[SkillContract] = []
        gaps: List[SkillGapRecord] = []

        # If goal already in facts
        if target_goal in curr_facts:
            return ComposedPlan(goal=target_goal, skills=[], gaps=[], is_complete=True)

        for _ in range(max_depth):
            # Find a skill whose preconditions are satisfied and produces novel facts
            promising_skill = None
            for s in self.skills.values():
                if s.status in (SkillStatus.VALIDATED, SkillStatus.REUSABLE):
                    if s.can_apply(curr_facts):
                        # Does it add new effects?
                        novel_effects = set(s.expected_effects) - curr_facts
                        if novel_effects:
                            promising_skill = s
                            break

            if promising_skill:
                executed_chain.append(promising_skill)
                curr_facts.update(promising_skill.expected_effects)
                if target_goal in curr_facts:
                    return ComposedPlan(goal=target_goal, skills=executed_chain, gaps=[], is_complete=True)
            else:
                # Skill gap reached
                gap = SkillGapRecord(
                    goal=target_goal,
                    current_facts=list(curr_facts),
                    desired_effect=target_goal,
                )
                gaps.append(gap)
                return ComposedPlan(goal=target_goal, skills=executed_chain, gaps=gaps, is_complete=False)

        # Reached max depth without full closure
        gap = SkillGapRecord(
            goal=target_goal,
            current_facts=list(curr_facts),
            desired_effect=target_goal,
        )
        gaps.append(gap)
        return ComposedPlan(goal=target_goal, skills=executed_chain, gaps=gaps, is_complete=False)
