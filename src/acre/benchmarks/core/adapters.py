"""
ACRE Benchmark Lab: Generic Observation & Action Adapters.
Transforms domain-specific environment states into typed ACRE observations
and translates ACRE-selected actions into environment execution calls.
"""

from __future__ import annotations
import abc
import time
import uuid
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field


@dataclass
class GenericObservationEnvelope:
    """Universal envelope for observations delivered to ACRE epistemic core."""
    id: str = field(default_factory=lambda: f"obs_{uuid.uuid4().hex[:8]}")
    observation_type: str = "GENERIC_STATE"  # ENTITY_STATE, HTTP_RESPONSE, SENSOR_OBSERVATION, CONSTRAINT_FEEDBACK, SPATIAL_OBSERVATION, etc.
    subject: str = ""
    value: Any = None
    details: Dict[str, Any] = field(default_factory=dict)
    reliability: float = 1.0
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "observation_type": self.observation_type,
            "subject": self.subject,
            "value": str(self.value) if not isinstance(self.value, (int, float, bool, dict, list)) else self.value,
            "details": self.details,
            "reliability": self.reliability,
            "timestamp": self.timestamp,
        }


@dataclass
class GenericActionEnvelope:
    """Universal envelope for actions selected by ACRE or baselines."""
    id: str = field(default_factory=lambda: f"act_{uuid.uuid4().hex[:8]}")
    action_type: str = "GENERIC_EXECUTE"     # HTTP_REQUEST, INTERACT_OBJECT, INSPECT_TRACE, REVEAL_CELL, GUESS_COMBINATION, etc.
    target: str = ""
    parameters: Dict[str, Any] = field(default_factory=dict)
    estimated_cost: float = 1.0
    reasoning: str = ""
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "action_type": self.action_type,
            "target": self.target,
            "parameters": self.parameters,
            "estimated_cost": self.estimated_cost,
            "reasoning": self.reasoning,
            "timestamp": self.timestamp,
        }


class ObservationAdapter(abc.ABC):
    """Abstract adapter converting raw environment state into typed ACRE observations."""

    @abc.abstractmethod
    def adapt(self, raw_state: Any, context: Optional[Dict[str, Any]] = None) -> List[GenericObservationEnvelope]:
        pass


class ActionAdapter(abc.ABC):
    """Abstract adapter translating ACRE action envelopes into environment-executable calls."""

    @abc.abstractmethod
    def translate(self, action: GenericActionEnvelope) -> Any:
        pass


class DefaultObservationAdapter(ObservationAdapter):
    """Fallback observation adapter serializing dictionary or object attributes."""

    def adapt(self, raw_state: Any, context: Optional[Dict[str, Any]] = None) -> List[GenericObservationEnvelope]:
        if isinstance(raw_state, list):
            return [
                GenericObservationEnvelope(
                    observation_type="LIST_ITEM",
                    subject=f"item_{i}",
                    value=item,
                    details={"raw": str(item)},
                )
                for i, item in enumerate(raw_state)
            ]
        elif isinstance(raw_state, dict):
            return [
                GenericObservationEnvelope(
                    observation_type=str(raw_state.get("type", "DICT_FIELD")),
                    subject=str(k),
                    value=v,
                    details={"raw": str(v)},
                )
                for k, v in raw_state.items()
            ]
        else:
            return [
                GenericObservationEnvelope(
                    observation_type="RAW_STATE",
                    subject="state",
                    value=raw_state,
                    details={"repr": repr(raw_state)},
                )
            ]


class DefaultActionAdapter(ActionAdapter):
    """Fallback action adapter returning raw action target and parameters."""

    def translate(self, action: GenericActionEnvelope) -> Any:
        if action.parameters:
            return {"action": action.action_type, "target": action.target, **action.parameters}
        return action.target or action.action_type

    def adapt(self, raw_action: Any) -> GenericActionEnvelope:
        action_type = str(raw_action.get("action", "ACTION")) if isinstance(raw_action, dict) else "ACTION"
        target = str(raw_action.get("target", raw_action) if isinstance(raw_action, dict) else raw_action)
        params = raw_action if isinstance(raw_action, dict) else {}
        return GenericActionEnvelope(
            action_type=action_type,
            target=target,
            parameters=params,
        )

