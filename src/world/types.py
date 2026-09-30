"""
Core Data Types, Enums, and Models for CR-LDT V5 Persistent World Model.
"""

from __future__ import annotations
from enum import Enum
from typing import List, Dict, Any, Optional, Tuple, Union
from pydantic import BaseModel, Field


class SourceType(str, Enum):
    USER = "USER"
    PREFERENCE = "PREFERENCE"
    CALENDAR = "CALENDAR"
    TODO = "TODO"
    DEVICE = "DEVICE"
    SYSTEM = "SYSTEM"
    NOTIFICATION = "NOTIFICATION"


class BeliefState(str, Enum):
    UNKNOWN = "UNKNOWN"
    TRUE = "TRUE"
    FALSE = "FALSE"
    CONFLICT = "CONFLICT"


class ActionType(str, Enum):
    INFORMATIONAL = "INFORMATIONAL"
    REMINDER = "REMINDER"
    CALENDAR_CHANGE = "CALENDAR_CHANGE"
    DEVICE_CONTROL = "DEVICE_CONTROL"
    SECURITY_SENSITIVE = "SECURITY_SENSITIVE"


class PolicyDecision(str, Enum):
    SURFACE = "SURFACE"
    ASK = "ASK"
    BLOCK = "BLOCK"


class FailureCategory(str, Enum):
    SEMANTIC_EXTRACTION = "SEMANTIC_EXTRACTION"
    ENTITY_RESOLUTION = "ENTITY_RESOLUTION"
    WORLD_MERGE = "WORLD_MERGE"
    TEMPORAL_SEMANTICS = "TEMPORAL_SEMANTICS"
    RULE_REPRESENTATION = "RULE_REPRESENTATION"
    CRLDT_REASONING = "CRLDT_REASONING"
    CONFLICT_HANDLING = "CONFLICT_HANDLING"
    ACTION_POLICY = "ACTION_POLICY"
    UNSUPPORTED_CAPABILITY = "UNSUPPORTED_CAPABILITY"


# =========================================================================
# Pydantic Schemas for API & Storage
# =========================================================================

class ObservationRecord(BaseModel):
    id: str
    timestamp: str
    source: SourceType
    source_detail: Optional[str] = None
    text: str
    entity: str
    state: BeliefState
    confidence: float = 0.99
    is_active: bool = True
    superseded_by: Optional[str] = None
    retracts_previous: bool = False


class AntecedentLiteral(BaseModel):
    entity: str
    required_state: BeliefState = BeliefState.TRUE


class WorldRuleRecord(BaseModel):
    id: str
    name: str
    antecedents: List[AntecedentLiteral]
    consequent_entity: str
    consequent_state: BeliefState = BeliefState.TRUE
    action_type: Optional[ActionType] = None
    text: str
    source: SourceType = SourceType.PREFERENCE
    is_preference: bool = False


class WorldBeliefRecord(BaseModel):
    entity: str
    state: BeliefState
    viability: float
    is_evidence: bool
    source_observation_ids: List[str] = Field(default_factory=list)
    last_updated: str
    proof_summary: Optional[str] = None


class ActionCandidateRecord(BaseModel):
    id: str
    action_type: ActionType
    subject: str
    required_belief: str
    decision: PolicyDecision
    reason: str
    why_now: str
    proof_summary: str
    triggering_event_id: str
    timestamp: str


class EventDeltaRecord(BaseModel):
    event_id: str
    timestamp: str
    source: SourceType
    text: str
    new_entities: List[str] = Field(default_factory=list)
    new_beliefs: List[Dict[str, str]] = Field(default_factory=list)
    changed_beliefs: List[Dict[str, Any]] = Field(default_factory=list)
    new_derived_beliefs: List[Dict[str, str]] = Field(default_factory=list)
    new_action_candidates: List[ActionCandidateRecord] = Field(default_factory=list)
    reasoning_iterations: int = 0
    fixed_point_reached: bool = True


class AddEventRequest(BaseModel):
    timestamp: Optional[str] = Field(None, description="ISO timestamp of event; defaults to world clock", examples=["2026-10-01T09:00:00"])
    source: SourceType = Field(..., description="Provenance source category", examples=["CALENDAR"])
    text: str = Field(..., description="Natural language observation or rule statement", examples=["Plastic collection is tomorrow."])
    is_rule: Optional[bool] = Field(False, description="Explicitly declare if text expresses a rule or user preference", examples=[False])


class SetTimeRequest(BaseModel):
    time: str = Field(..., description="Simulated world clock in ISO format", examples=["2026-10-01T19:00:00"])


class ScenarioRunResponse(BaseModel):
    scenario: str
    description: str
    total_events: int
    clock: str
    final_beliefs: Dict[str, str]
    action_candidates: List[ActionCandidateRecord]
    timeline: List[EventDeltaRecord]
    passed: bool
    evaluation_notes: Dict[str, Any]
