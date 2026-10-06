"""
ACRE-RW: 5-Level Memory Consolidation & Provenance Architecture.

Memory Hierarchy:
    Level 1 — Events (Raw observations, telemetry, test results)
    Level 2 — Episodes / Investigations (Structured investigation sessions)
    Level 3 — Mechanics / World Knowledge (Validated empirical relations & behavioral rules)
    Level 4 — Skills (Validated procedural diagnostic routines)
    Level 5 — Generalized Investigation Workflows (Cross-investigation workflows)

Staleness Principles:
    - Revision change, dependency upgrade, or prediction failure triggers STALENESS.
    - Stale != False; staleness is tracked explicitly with provenance links.
"""

from __future__ import annotations
import uuid
import time
from enum import Enum
from typing import Dict, List, Any, Optional, Set
from dataclasses import dataclass, field

from src.acre.realworld.observations import SoftwareObservation
from src.acre.realworld.skills.contract import SkillContract


class MemoryLevel(int, Enum):
    LEVEL_1_EVENTS = 1
    LEVEL_2_EPISODES = 2
    LEVEL_3_MECHANICS = 3
    LEVEL_4_SKILLS = 4
    LEVEL_5_GENERALIZED_WORKFLOWS = 5


class StalenessReason(str, Enum):
    REVISION_CHANGED = "REVISION_CHANGED"
    DEPENDENCY_CHANGED = "DEPENDENCY_CHANGED"
    CONFIG_CHANGED = "CONFIG_CHANGED"
    PREDICTION_FAILED = "PREDICTION_FAILED"
    SKILL_FAILED = "SKILL_FAILED"
    ELAPSED_TIME = "ELAPSED_TIME"


@dataclass
class MemoryProvenanceLink:
    supporting_investigation_ids: List[str] = field(default_factory=list)
    repository_versions: List[str] = field(default_factory=list)
    supporting_experiment_ids: List[str] = field(default_factory=list)
    supporting_observation_ids: List[str] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    last_validated_at: float = field(default_factory=time.time)
    rationale: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "supporting_investigation_ids": self.supporting_investigation_ids,
            "repository_versions": self.repository_versions,
            "supporting_experiment_ids": self.supporting_experiment_ids,
            "supporting_observation_ids": self.supporting_observation_ids,
            "created_at": self.created_at,
            "last_validated_at": self.last_validated_at,
            "rationale": self.rationale,
        }


@dataclass
class GeneralizedWorkflow:
    """Level 5: Generalized workflow consolidated from multiple independently successful investigations."""
    id: str = field(default_factory=lambda: f"wf_{uuid.uuid4().hex[:8]}")
    name: str = ""
    domain_pattern: str = ""
    steps: List[str] = field(default_factory=list)
    provenance: MemoryProvenanceLink = field(default_factory=MemoryProvenanceLink)
    independent_success_count: int = 0
    is_stale: bool = False
    staleness_reason: Optional[StalenessReason] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "domain_pattern": self.domain_pattern,
            "steps": self.steps,
            "provenance": self.provenance.to_dict(),
            "independent_success_count": self.independent_success_count,
            "is_stale": self.is_stale,
            "staleness_reason": self.staleness_reason.value if self.staleness_reason else None,
        }


class ConsolidatedMemoryStore:
    """
    Unified 5-level memory store with staleness management and provenance back-links.
    """

    def __init__(self):
        self.events: Dict[str, SoftwareObservation] = {}             # Level 1
        self.episodes: Dict[str, Dict[str, Any]] = {}                 # Level 2
        self.mechanics: Dict[str, Dict[str, Any]] = {}                # Level 3
        self.skills: Dict[str, SkillContract] = {}                    # Level 4
        self.generalized_workflows: Dict[str, GeneralizedWorkflow] = {} # Level 5

        # Staleness tracking
        self.stale_knowledge: Dict[str, StalenessReason] = {}

    def ingest_event(self, obs: SoftwareObservation):
        """Level 1 ingestion."""
        self.events[obs.id] = obs

    def ingest_episode(self, session_id: str, episode_data: Dict[str, Any]):
        """Level 2 ingestion."""
        self.episodes[session_id] = episode_data

    def record_validated_mechanic(
        self,
        mechanic_id: str,
        rule_statement: str,
        provenance: MemoryProvenanceLink,
    ):
        """Level 3 ingestion."""
        self.mechanics[mechanic_id] = {
            "id": mechanic_id,
            "statement": rule_statement,
            "provenance": provenance,
            "is_stale": False,
        }

    def register_skill(self, skill: SkillContract):
        """Level 4 ingestion."""
        self.skills[skill.id] = skill

    def promote_generalized_workflow(
        self,
        name: str,
        domain_pattern: str,
        steps: List[str],
        supporting_sessions: List[str],
        repo_versions: List[str],
    ) -> Optional[GeneralizedWorkflow]:
        """
        Level 5 promotion: strictly requires at least 2 distinct independent investigation sessions.
        """
        unique_sessions = set(supporting_sessions)
        if len(unique_sessions) < 2:
            # Reject premature generalization
            return None

        prov = MemoryProvenanceLink(
            supporting_investigation_ids=list(unique_sessions),
            repository_versions=repo_versions,
            rationale=f"Consolidated from {len(unique_sessions)} independent investigations for {domain_pattern}",
        )
        wf = GeneralizedWorkflow(
            name=name,
            domain_pattern=domain_pattern,
            steps=steps,
            provenance=prov,
            independent_success_count=len(unique_sessions),
        )
        self.generalized_workflows[wf.id] = wf
        return wf

    def mark_stale(self, entity_id: str, reason: StalenessReason):
        """Explicitly marks knowledge stale without deletion."""
        self.stale_knowledge[entity_id] = reason
        if entity_id in self.mechanics:
            self.mechanics[entity_id]["is_stale"] = True
        if entity_id in self.generalized_workflows:
            self.generalized_workflows[entity_id].is_stale = True
            self.generalized_workflows[entity_id].staleness_reason = reason

    def is_stale(self, entity_id: str) -> bool:
        return entity_id in self.stale_knowledge
