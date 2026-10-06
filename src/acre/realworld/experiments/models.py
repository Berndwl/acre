"""
ACRE-RW: Real-World Diagnostic Experiment Model.
Defines explicit experiments with safety classification, expected costs, and predictions.
"""

from __future__ import annotations
import uuid
from enum import Enum
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field


class SafetyClass(str, Enum):
    READ_ONLY = "READ_ONLY"
    SANDBOX_MUTATION = "SANDBOX_MUTATION"
    REVERSIBLE_MUTATION = "REVERSIBLE_MUTATION"
    DESTRUCTIVE = "DESTRUCTIVE"


class ExperimentActionType(str, Enum):
    RUN_TEST = "RUN_TEST"
    RUN_TEST_WITH_INPUT = "RUN_TEST_WITH_INPUT"
    TOGGLE_FEATURE_FLAG = "TOGGLE_FEATURE_FLAG"
    MOCK_DEPENDENCY = "MOCK_DEPENDENCY"
    RESTART_ISOLATED_SERVICE = "RESTART_ISOLATED_SERVICE"
    INSPECT_LOGS = "INSPECT_LOGS"
    QUERY_METRICS = "QUERY_METRICS"
    ENABLE_TRACING = "ENABLE_TRACING"
    DISABLE_CACHE = "DISABLE_CACHE"
    COMPARE_REVISIONS = "COMPARE_REVISIONS"
    GIT_BISECT_STEP = "GIT_BISECT_STEP"
    PROBE_HTTP_ENDPOINT = "PROBE_HTTP_ENDPOINT"
    CHANGE_SANDBOX_CONFIG = "CHANGE_SANDBOX_CONFIG"


@dataclass
class DiagnosticExperiment:
    """
    Controlled diagnostic action designed to distinguish between candidate hypotheses.
    """
    id: str = field(default_factory=lambda: f"exp_{uuid.uuid4().hex[:8]}")
    description: str = ""
    action_type: ExperimentActionType = ExperimentActionType.RUN_TEST
    target: str = ""                                               # Test path, function name, service, or flag
    parameters: Dict[str, Any] = field(default_factory=dict)       # Inputs, environment vars, mocks
    preconditions: List[str] = field(default_factory=list)
    safety_class: SafetyClass = SafetyClass.READ_ONLY
    cost: float = 1.0                                              # Resource / latency cost
    risk: float = 0.0                                              # 0.0 (safe) to 1.0 (dangerous)
    reversibility: bool = True
    expected_duration_s: float = 2.0
    hypotheses_distinguished: List[str] = field(default_factory=list) # Hypothesis IDs
    predicted_outcomes: Dict[str, Any] = field(default_factory=dict)  # hypothesis_id -> expected outcome dict
    required_tools: List[str] = field(default_factory=lambda: ["pytest"])

    def is_auto_executable(self) -> bool:
        """Only READ_ONLY, SANDBOX_MUTATION, and safe REVERSIBLE_MUTATION may be auto-executed."""
        return self.safety_class in (
            SafetyClass.READ_ONLY,
            SafetyClass.SANDBOX_MUTATION,
            SafetyClass.REVERSIBLE_MUTATION,
        ) and self.risk < 0.70

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "description": self.description,
            "action_type": self.action_type.value if hasattr(self.action_type, "value") else str(self.action_type),
            "target": self.target,
            "parameters": self.parameters,
            "preconditions": self.preconditions,
            "safety_class": self.safety_class.value if hasattr(self.safety_class, "value") else str(self.safety_class),
            "cost": self.cost,
            "risk": self.risk,
            "reversibility": self.reversibility,
            "expected_duration_s": self.expected_duration_s,
            "hypotheses_distinguished": self.hypotheses_distinguished,
            "predicted_outcomes": self.predicted_outcomes,
            "required_tools": self.required_tools,
        }
