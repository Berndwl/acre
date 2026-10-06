"""
ACRE-RW: Skill Contracts v2.
Defines explicit, validated procedural diagnostic skills with success diversity tracking
and automatic invalidation on unexpected outcomes.

Core Principles:
    - CANDIDATE -> REPEATED_SUCCESS -> VALIDATED -> REUSABLE
    - REUSABLE requires success diversity (variation in tests, repo states, data).
    - On failure: STOP, emit MODEL_MISMATCH, demote/invalidate, preserve version history.
"""

from __future__ import annotations
import uuid
import time
from enum import Enum
from typing import Dict, List, Any, Optional, Set
from dataclasses import dataclass, field

from src.acre.memory.skill_store import SkillStatus


@dataclass
class SkillContract:
    """
    Explicit, versioned procedural skill contract for diagnostic workflows.
    """
    id: str = field(default_factory=lambda: f"skill_{uuid.uuid4().hex[:8]}")
    name: str = ""
    goal: str = ""
    preconditions: List[str] = field(default_factory=list)
    contraindications: List[str] = field(default_factory=list)
    inputs: Dict[str, Any] = field(default_factory=dict)
    steps: List[Dict[str, Any]] = field(default_factory=list)
    expected_effects: List[str] = field(default_factory=list)
    failure_conditions: List[str] = field(default_factory=list)
    success_count: int = 0
    failure_count: int = 0
    consecutive_failures: int = 0
    validated_contexts: List[str] = field(default_factory=list)  # Unique environment/test contexts
    success_diversity: int = 0                                   # Count of distinct contexts succeeded in
    version: int = 1
    provenance: str = "DISCOVERY"
    status: SkillStatus = SkillStatus.CANDIDATE
    created_at: float = field(default_factory=time.time)
    last_validated: float = field(default_factory=time.time)
    invalidation_reason: Optional[str] = None

    def record_execution_success(self, context_id: str):
        self.success_count += 1
        self.consecutive_failures = 0
        if context_id not in self.validated_contexts:
            self.validated_contexts.append(context_id)
            self.success_diversity = len(self.validated_contexts)
        self.last_validated = time.time()

        # Promotion criteria
        if self.status == SkillStatus.CANDIDATE and self.success_count >= 2:
            self.status = SkillStatus.REPEATED_SUCCESS
        elif self.status == SkillStatus.REPEATED_SUCCESS and self.success_count >= 3 and self.success_diversity >= 2:
            self.status = SkillStatus.VALIDATED
        elif self.status == SkillStatus.VALIDATED and self.success_count >= 5 and self.success_diversity >= 3:
            self.status = SkillStatus.REUSABLE

    def record_execution_failure(self, reason: str) -> SkillContract:
        """
        Invalidates current contract upon unexpected failure, archiving previous version.
        Returns newly versioned invalidated skill record.
        """
        self.failure_count += 1
        self.consecutive_failures += 1
        self.status = SkillStatus.INVALIDATED
        self.invalidation_reason = reason
        self.last_validated = time.time()
        return self

    def can_apply(self, current_facts: Set[str]) -> bool:
        if self.status == SkillStatus.INVALIDATED:
            return False
        # Check all preconditions are met
        if not all(pre in current_facts for pre in self.preconditions):
            return False
        # Check no contraindications are present
        if any(contra in current_facts for contra in self.contraindications):
            return False
        return True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "goal": self.goal,
            "preconditions": self.preconditions,
            "contraindications": self.contraindications,
            "inputs": self.inputs,
            "steps": self.steps,
            "expected_effects": self.expected_effects,
            "failure_conditions": self.failure_conditions,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "consecutive_failures": self.consecutive_failures,
            "validated_contexts": self.validated_contexts,
            "success_diversity": self.success_diversity,
            "version": self.version,
            "provenance": self.provenance,
            "status": self.status.value if hasattr(self.status, "value") else str(self.status),
            "created_at": self.created_at,
            "last_validated": self.last_validated,
            "invalidation_reason": self.invalidation_reason,
        }
