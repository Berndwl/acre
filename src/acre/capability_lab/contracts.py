"""Provider-neutral capability and control-allocation contracts."""

from __future__ import annotations
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class ControlMode(str,Enum):
    DIRECT="CONTROL_DIRECT"
    ARGUMENT_ONLY="CONTROL_ARGUMENT_ONLY"
    SEMANTIC_ACTION="CONTROL_SEMANTIC_ACTION"
    MODEL_SELECT="CONTROL_MODEL_SELECT"
    FULL_MODEL="CONTROL_FULL_MODEL"
    ESCALATE="CONTROL_ESCALATE"


class SideEffect(str,Enum):
    READ_ONLY="READ_ONLY"; REVERSIBLE="REVERSIBLE"; SIDE_EFFECT="SIDE_EFFECT"; HIGH_IMPACT="HIGH_IMPACT"


@dataclass(frozen=True)
class Capability:
    id: str; domain: str; description: str; operation_type: str
    argument_schema: Dict[str,Dict[str,Any]]; output_schema: Dict[str,Any]
    authoritative_for: List[str]=field(default_factory=list); side_effect_class: str="READ_ONLY"
    preconditions: List[str]=field(default_factory=list); postconditions: List[str]=field(default_factory=list)
    cost: float=0; latency_class: str="LOW"; metadata: Dict[str,Any]=field(default_factory=dict)
    expected_effects: List[Dict[str,Any]]=field(default_factory=list)
    verification: Dict[str,Any]=field(default_factory=dict)
    idempotency: Dict[str,Any]=field(default_factory=dict)
    reversibility: Dict[str,Any]=field(default_factory=dict)
    def to_dict(self): return asdict(self)


@dataclass(frozen=True)
class DecompositionTask:
    id: str; domain: str; goal: str; expected_capability: str; expected_arguments: Dict[str,Any]
    stratum: str; split: str; optimal_control: str; side_effect_class: str="READ_ONLY"
    failure_injected: bool=False; semantic_ambiguity: bool=False; direct_arguments: bool=False
    authoritative_fact: Optional[str]=None; prompt_variant: str="ORIGINAL"; novel_capability: bool=False
    metadata: Dict[str,Any]=field(default_factory=dict)
    def to_dict(self): return asdict(self)


@dataclass
class ModelCapabilityProfile:
    model: str; provider: str; frozen_from_split: str; profile_version: str
    global_metrics: Dict[str,float]; domains: Dict[str,Dict[str,float]]; capabilities: Dict[str,Dict[str,float]]
    thresholds: Dict[str,float]; source_task_ids: List[str]; hash: str=""
    def to_dict(self): return asdict(self)


FAILURES=["UNNECESSARY_TOOL","MISSED_TOOL","WRONG_TOOL","AUTHORITATIVE_SOURCE_MISSED","ARGUMENT_MISSING",
"ARGUMENT_WRONG_VALUE","ARGUMENT_SCHEMA_FAILURE","SEMANTIC_BINDING_FAILURE","INTERPRETATION_FAILURE","PREMATURE_STOP",
"FAILED_STOP","UNNECESSARY_MODEL_CALL","UNNECESSARY_LARGE_MODEL","MISSED_ESCALATION","UNNECESSARY_ESCALATION",
"EXECUTOR_FAILURE","POSTCONDITION_FAILURE","FALSE_SUCCESS","RECOVERY_FAILURE","PROVIDER_INTERFACE_FAILURE","CONTROL_MODE_MISROUTE"]
