"""
ACRE Memory Layer: Persistent Skill Store.
Maintains reusable procedures (skills) discovered through repeated interaction.
Implements the skill lifecycle: CANDIDATE -> REPEATED_SUCCESS -> VALIDATED -> REUSABLE.
Supports skill composition, execution verification, and invalidation on mismatch.
"""

from __future__ import annotations
import json
import sqlite3
import time
from typing import Dict, List, Any, Optional, Set
from dataclasses import dataclass, field, asdict
from enum import Enum


class SkillStatus(str, Enum):
    CANDIDATE = "CANDIDATE"                   # 1 observed success
    REPEATED_SUCCESS = "REPEATED_SUCCESS"     # 2 successes under varying states
    VALIDATED = "VALIDATED"                   # >= 3 successes, >= 80% success rate
    REUSABLE = "REUSABLE"                     # Certified for autonomous execution without LLM
    INVALIDATED = "INVALIDATED"               # Falsified / failed upon world change


@dataclass
class Skill:
    skill_id: str
    goal: str
    preconditions: List[str]                  # Required items or state properties
    steps: List[Dict[str, Any]]               # Action dictionaries or sub-skill invocations
    status: SkillStatus = SkillStatus.CANDIDATE
    success_count: int = 1
    failure_count: int = 0
    consecutive_failures: int = 0
    average_cost: float = 1.0
    source: str = "DISCOVERED"                # DISCOVERED, COMPOSED, QWEN_PROPOSED
    supporting_episodes: List[str] = field(default_factory=list)
    last_failure_reason: str = ""
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "skill_id": self.skill_id,
            "goal": self.goal,
            "preconditions": self.preconditions,
            "steps": self.steps,
            "status": self.status.value if hasattr(self.status, "value") else str(self.status),
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "consecutive_failures": self.consecutive_failures,
            "average_cost": round(self.average_cost, 2),
            "source": self.source,
            "supporting_episodes": self.supporting_episodes,
            "last_failure_reason": self.last_failure_reason,
            "created_at": self.created_at,
        }


class SkillStore:
    """
    Persistent store for procedural skills.
    Allows ACRE to bypass expensive LLM planning when a trusted skill covers the goal.
    """

    def __init__(self, db_path: str = ":memory:"):
        self.db_path = db_path
        self.skills: Dict[str, Skill] = {}
        self.reusable_executions_count = 0
        self.avoided_llm_calls_count = 0
        self.conn = sqlite3.connect(self.db_path)
        self._init_db()
        self.load_from_db()

    def _init_db(self):
        cursor = self.conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS skills (
                skill_id TEXT PRIMARY KEY,
                goal TEXT,
                preconditions TEXT,
                steps TEXT,
                status TEXT,
                success_count INTEGER,
                failure_count INTEGER,
                consecutive_failures INTEGER,
                average_cost REAL,
                source TEXT,
                supporting_episodes TEXT,
                last_failure_reason TEXT,
                created_at REAL
            )
        """)
        self.conn.commit()

    def load_from_db(self):
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM skills")
        rows = cursor.fetchall()
        for r in rows:
            sk = Skill(
                skill_id=r[0],
                goal=r[1],
                preconditions=json.loads(r[2]),
                steps=json.loads(r[3]),
                status=SkillStatus(r[4]),
                success_count=r[5],
                failure_count=r[6],
                consecutive_failures=r[7],
                average_cost=r[8],
                source=r[9],
                supporting_episodes=json.loads(r[10]),
                last_failure_reason=r[11],
                created_at=r[12],
            )
            self.skills[sk.skill_id] = sk

    def sync_to_db(self, skill: Skill):
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO skills (
                skill_id, goal, preconditions, steps, status,
                success_count, failure_count, consecutive_failures,
                average_cost, source, supporting_episodes, last_failure_reason, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            skill.skill_id,
            skill.goal,
            json.dumps(skill.preconditions),
            json.dumps(skill.steps),
            skill.status.value,
            skill.success_count,
            skill.failure_count,
            skill.consecutive_failures,
            skill.average_cost,
            skill.source,
            json.dumps(skill.supporting_episodes),
            skill.last_failure_reason,
            skill.created_at,
        ))
        self.conn.commit()


    def register_candidate_skill(
        self,
        skill_id: str,
        goal: str,
        preconditions: List[str],
        steps: List[Dict[str, Any]],
        cost: float,
        episode_id: Optional[str] = None,
        source: str = "DISCOVERED",
    ) -> Skill:
        # Check if an existing skill achieves this goal with the same steps
        for existing in self.skills.values():
            if existing.goal == goal and existing.steps == steps:
                existing.success_count += 1
                existing.consecutive_failures = 0
                if episode_id and episode_id not in existing.supporting_episodes:
                    existing.supporting_episodes.append(episode_id)
                self._update_lifecycle(existing)
                self.sync_to_db(existing)
                return existing

        episodes = [episode_id] if episode_id else []
        sk = Skill(
            skill_id=skill_id,
            goal=goal,
            preconditions=preconditions,
            steps=steps,
            status=SkillStatus.CANDIDATE,
            success_count=1,
            failure_count=0,
            average_cost=cost,
            source=source,
            supporting_episodes=episodes,
        )
        self.skills[skill_id] = sk
        self.sync_to_db(sk)
        return sk

    def _update_lifecycle(self, skill: Skill):
        """Advances skill status along the validation lifecycle."""
        total = skill.success_count + skill.failure_count
        rate = skill.success_count / max(1, total)

        if skill.status == SkillStatus.CANDIDATE and skill.success_count >= 2:
            skill.status = SkillStatus.REPEATED_SUCCESS
        elif skill.status in (SkillStatus.CANDIDATE, SkillStatus.REPEATED_SUCCESS) and skill.success_count >= 3 and rate >= 0.80:
            skill.status = SkillStatus.VALIDATED
        elif skill.status == SkillStatus.VALIDATED and skill.success_count >= 5 and rate >= 0.85:
            skill.status = SkillStatus.REUSABLE

    def find_compatible_skill(self, goal: str, state: Dict[str, Any]) -> Optional[Skill]:
        """
        Finds a validated or reusable skill that satisfies the goal and whose preconditions hold.
        """
        valid_skills = [
            s for s in self.skills.values()
            if s.goal == goal and s.status in (SkillStatus.VALIDATED, SkillStatus.REUSABLE)
        ]
        inventory = state.get("inventory", {})
        if isinstance(inventory, list):
            inv_keys = set(inventory)
        else:
            inv_keys = set(inventory.keys())

        location = state.get("location", "")
        visible_objects = set(state.get("visible_objects", []))

        for sk in valid_skills:
            preconds_met = True
            for p in sk.preconditions:
                if p.startswith("have_"):
                    item = p.replace("have_", "")
                    if item not in inv_keys:
                        preconds_met = False
                        break
                elif p.startswith("at_"):
                    req_loc = p.replace("at_", "")
                    if location != req_loc:
                        preconds_met = False
                        break
                elif p.startswith("visible_"):
                    req_obj = p.replace("visible_", "")
                    if req_obj not in visible_objects:
                        preconds_met = False
                        break
            if preconds_met:
                return sk
        return None

    def record_execution_outcome(self, skill_id: str, success: bool, reason: str = ""):
        """
        Records the empirical outcome of executing a skill.
        If a skill fails unexpectedly, records failure and invalidates if persistent.
        """
        sk = self.skills.get(skill_id)
        if not sk:
            return

        if success:
            sk.success_count += 1
            sk.consecutive_failures = 0
            self.reusable_executions_count += 1
            self.avoided_llm_calls_count += 1
            self._update_lifecycle(sk)
        else:
            sk.failure_count += 1
            sk.consecutive_failures += 1
            sk.last_failure_reason = reason or "Skill step failed or produced unexpected state"
            # Invalidation trigger: 2 consecutive failures or high failure rate
            if sk.consecutive_failures >= 2 or (sk.failure_count > 2 and (sk.success_count / (sk.success_count + sk.failure_count)) < 0.60):
                sk.status = SkillStatus.INVALIDATED

        self.sync_to_db(sk)

    def invalidate_skill(self, skill_id: str, reason: str = ""):
        """Explicitly marks a skill as INVALIDATED due to world change or failure."""
        sk = self.skills.get(skill_id)
        if not sk:
            return
        sk.status = SkillStatus.INVALIDATED
        sk.last_failure_reason = reason or "Explicitly invalidated"
        self.sync_to_db(sk)

    def compose_skills(
        self,
        composite_id: str,
        goal: str,
        sub_skill_ids: List[str],
    ) -> Optional[Skill]:
        """
        Composes multiple sub-skills into a higher-level macro skill.
        Merges steps and combines preconditions.
        """
        sub_skills = [self.skills[sid] for sid in sub_skill_ids if sid in self.skills]
        if len(sub_skills) != len(sub_skill_ids):
            return None

        combined_steps: List[Dict[str, Any]] = []
        combined_preconds: Set[str] = set()
        total_cost = 0.0

        for sk in sub_skills:
            combined_steps.extend(sk.steps)
            combined_preconds.update(sk.preconditions)
            total_cost += sk.average_cost

        comp_skill = Skill(
            skill_id=composite_id,
            goal=goal,
            preconditions=list(combined_preconds),
            steps=combined_steps,
            status=SkillStatus.VALIDATED,
            success_count=1,
            failure_count=0,
            average_cost=total_cost,
            source="COMPOSED",
        )
        self.skills[composite_id] = comp_skill
        self.sync_to_db(comp_skill)
        return comp_skill

    def get_validated_skills(self) -> List[Skill]:
        return [
            s for s in self.skills.values()
            if s.status in (SkillStatus.VALIDATED, SkillStatus.REUSABLE)
        ]

    def get_skill(self, skill_id: str) -> Optional[Skill]:
        return self.skills.get(skill_id)

    def get_all_skills(self) -> List[Skill]:
        return list(self.skills.values())


    def clear(self):
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM skills")
        self.conn.commit()
        self.skills.clear()
        self.reusable_executions_count = 0
        self.avoided_llm_calls_count = 0

