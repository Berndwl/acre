"""
ACRE-RW: Real-World Software Observation Model.
Implements strictly typed, provenance-tracked software telemetry.

Core Invariant:
    observation != interpretation
    model output != evidence
"""

from __future__ import annotations
import time
import uuid
from enum import Enum
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field


class ObservationType(str, Enum):
    TEST_RESULT = "TEST_RESULT"
    HTTP_RESPONSE = "HTTP_RESPONSE"
    EXCEPTION = "EXCEPTION"
    STACK_TRACE = "STACK_TRACE"
    LOG_EVENT = "LOG_EVENT"
    TRACE_SPAN = "TRACE_SPAN"
    CODE_RELATION = "CODE_RELATION"
    CONFIG_VALUE = "CONFIG_VALUE"
    DEPENDENCY_RELATION = "DEPENDENCY_RELATION"
    GIT_CHANGE = "GIT_CHANGE"
    COVERAGE_RESULT = "COVERAGE_RESULT"
    PROCESS_STATE = "PROCESS_STATE"
    SERVICE_HEALTH = "SERVICE_HEALTH"
    FILE_CONTENT_OBSERVATION = "FILE_CONTENT_OBSERVATION"
    USER_PROVIDED_FACT = "USER_PROVIDED_FACT"


class ReliabilityClass(str, Enum):
    HIGH = "HIGH"         # Deterministic tests, compiler output, kernel signals
    MEDIUM = "MEDIUM"     # Log text, flaky network telemetry, telemetry traces
    LOW = "LOW"           # User-reported hearsay, noisy external webhooks


@dataclass
class SoftwareObservation:
    """
    Empirical software observation witnessed from code, tests, or runtime.
    Strictly separate from hypotheses and causal interpretations.
    """
    id: str = field(default_factory=lambda: f"obs_{uuid.uuid4().hex[:8]}")
    observation_type: ObservationType = ObservationType.TEST_RESULT
    source: str = "sandbox"                       # test_runner, git, linter, http_client, tracing
    subject: str = "unspecified"                  # target module, function, test, url, or service
    value: Any = None                             # PASS, FAIL, 500, error message, AST dict
    timestamp: float = field(default_factory=time.time)
    provenance: Dict[str, Any] = field(default_factory=dict)
    reliability_class: ReliabilityClass = ReliabilityClass.HIGH
    investigation_step: int = 0
    details: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        # Guarantee invariant: observations cannot assert hypothesis truth directly
        if isinstance(self.value, str) and self.value.startswith("HYPOTHESIS:"):
            raise ValueError("Observation cannot contain raw hypothesis text as value.")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "observation_type": self.observation_type.value if hasattr(self.observation_type, "value") else str(self.observation_type),
            "source": self.source,
            "subject": self.subject,
            "value": self.value,
            "timestamp": self.timestamp,
            "provenance": self.provenance,
            "reliability_class": self.reliability_class.value if hasattr(self.reliability_class, "value") else str(self.reliability_class),
            "investigation_step": self.investigation_step,
            "details": self.details,
        }


@dataclass
class TraceSpanObservation(SoftwareObservation):
    """OpenTelemetry-compatible trace span observation."""
    trace_id: str = ""
    span_id: str = ""
    parent_span_id: Optional[str] = None
    service_name: str = ""
    operation_name: str = ""
    latency_ms: float = 0.0
    status_code: str = "OK"  # OK, ERROR, UNSET
    error_message: Optional[str] = None
    attributes: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        self.observation_type = ObservationType.TRACE_SPAN
        if not self.subject and self.service_name:
            self.subject = f"{self.service_name}::{self.operation_name}"
        if self.value is None:
            self.value = {
                "trace_id": self.trace_id,
                "span_id": self.span_id,
                "status": self.status_code,
                "latency_ms": self.latency_ms,
            }
        super().__post_init__()

    def to_dict(self) -> Dict[str, Any]:
        d = super().to_dict()
        d.update({
            "trace_id": self.trace_id,
            "span_id": self.span_id,
            "parent_span_id": self.parent_span_id,
            "service_name": self.service_name,
            "operation_name": self.operation_name,
            "latency_ms": self.latency_ms,
            "status_code": self.status_code,
            "error_message": self.error_message,
            "attributes": self.attributes,
        })
        return d
