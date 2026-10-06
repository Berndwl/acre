"""
ACRE-RW: Incident Lab Environment.
Multi-service distributed incident simulation environment with injected operational faults
and OpenTelemetry trace spans.

Services:
    Gateway -> Auth -> Redis
            -> Orders -> Postgres -> ExternalPaymentServiceMock
"""

from __future__ import annotations
import uuid
import time
from enum import Enum
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field

from src.acre.realworld.observations import (
    SoftwareObservation,
    ObservationType,
    ReliabilityClass,
    TraceSpanObservation,
)
from src.acre.realworld.experiments.models import DiagnosticExperiment, ExperimentActionType


class InjectedFaultType(str, Enum):
    REDIS_POOL_EXHAUSTION = "REDIS_POOL_EXHAUSTION"
    POSTGRES_LOCK_TIMEOUT = "POSTGRES_LOCK_TIMEOUT"
    AUTH_EXPIRED_CREDENTIAL = "AUTH_EXPIRED_CREDENTIAL"
    GATEWAY_DNS_FAILURE = "GATEWAY_DNS_FAILURE"
    PAYMENT_EXTERNAL_TIMEOUT = "PAYMENT_EXTERNAL_TIMEOUT"
    CACHE_KEY_CORRUPTION = "CACHE_KEY_CORRUPTION"


@dataclass
class IncidentScenario:
    incident_id: str
    title: str
    symptom: str
    injected_fault: InjectedFaultType
    faulty_service: str
    ground_truth_root_cause: str


class IncidentLabEnvironment:
    """
    Simulated distributed infrastructure for incident investigation.
    """

    def __init__(self, scenario: IncidentScenario):
        self.scenario = scenario
        self.diagnostic_cost = 0.0
        self.step = 0

    def get_initial_telemetry(self) -> List[SoftwareObservation]:
        """Provides baseline alarm/incident trigger observation."""
        obs = SoftwareObservation(
            observation_type=ObservationType.SERVICE_HEALTH,
            source="alertmanager",
            subject="Gateway",
            value="DEGRADED",
            reliability_class=ReliabilityClass.HIGH,
            details={"symptom": self.scenario.symptom, "alert": "HighLatencyOrErrors"},
        )
        return [obs]

    def execute_diagnostic_action(self, experiment: DiagnosticExperiment) -> List[SoftwareObservation]:
        self.diagnostic_cost += experiment.cost
        self.step += 1
        fault = self.scenario.injected_fault

        # 1. Query Health Endpoints
        if "health" in experiment.target.lower() or "ping" in experiment.description.lower():
            target_svc = experiment.parameters.get("service", experiment.target)
            if target_svc == self.scenario.faulty_service:
                return [SoftwareObservation(
                    observation_type=ObservationType.SERVICE_HEALTH,
                    source="health_probe",
                    subject=target_svc,
                    value="UNHEALTHY",
                    reliability_class=ReliabilityClass.HIGH,
                    investigation_step=self.step,
                    details={"error": f"Service {target_svc} failing health check."},
                )]
            else:
                return [SoftwareObservation(
                    observation_type=ObservationType.SERVICE_HEALTH,
                    source="health_probe",
                    subject=target_svc,
                    value="HEALTHY",
                    reliability_class=ReliabilityClass.HIGH,
                    investigation_step=self.step,
                )]

        # 2. Inspect Distributed Tracing (OpenTelemetry)
        if experiment.action_type in (ExperimentActionType.ENABLE_TRACING, ExperimentActionType.INSPECT_LOGS):
            trace_id = f"trace_{uuid.uuid4().hex[:12]}"
            spans = []

            # Gateway span
            spans.append(TraceSpanObservation(
                trace_id=trace_id,
                span_id=f"span_gw",
                service_name="Gateway",
                operation_name="HTTP GET /order/checkout",
                latency_ms=1200.0,
                status_code="ERROR" if self.scenario.faulty_service == "Gateway" else "OK",
            ))

            # Service span matching faulty component
            err_msg = None
            status = "OK"
            latency = 15.0

            if self.scenario.faulty_service == "Redis" and fault == InjectedFaultType.REDIS_POOL_EXHAUSTION:
                err_msg = "ConnectionPoolTimeout: All 50 connections checked out."
                status = "ERROR"
                latency = 2500.0
            elif self.scenario.faulty_service == "Postgres" and fault == InjectedFaultType.POSTGRES_LOCK_TIMEOUT:
                err_msg = "LockNotAvailable: could not obtain lock on table orders"
                status = "ERROR"
                latency = 3100.0
            elif self.scenario.faulty_service == "ExternalPayment" and fault == InjectedFaultType.PAYMENT_EXTERNAL_TIMEOUT:
                err_msg = "HTTPSConnectionPool: Read timed out after 5000ms"
                status = "ERROR"
                latency = 5002.0

            spans.append(TraceSpanObservation(
                trace_id=trace_id,
                span_id=f"span_downstream",
                parent_span_id="span_gw",
                service_name=self.scenario.faulty_service,
                operation_name=f"{self.scenario.faulty_service}.query",
                latency_ms=latency,
                status_code=status,
                error_message=err_msg,
            ))
            return spans

        # 3. Default safe query
        return [SoftwareObservation(
            observation_type=ObservationType.PROCESS_STATE,
            source="incident_lab",
            subject=experiment.target,
            value="NO_ANOMALY_DETECTED",
            reliability_class=ReliabilityClass.HIGH,
            investigation_step=self.step,
        )]


def get_standard_incident_scenarios() -> List[IncidentScenario]:
    return [
        IncidentScenario(
            incident_id="INC-001-redis-pool",
            title="Redis Client Pool Exhaustion",
            symptom="Checkout latency spikes to 3s on auth lookup",
            injected_fault=InjectedFaultType.REDIS_POOL_EXHAUSTION,
            faulty_service="Redis",
            ground_truth_root_cause="Redis connection pool starved under load",
        ),
        IncidentScenario(
            incident_id="INC-002-payment-timeout",
            title="External Payment Webhook Timeout",
            symptom="Payment gateway returning 504 Gateway Timeout",
            injected_fault=InjectedFaultType.PAYMENT_EXTERNAL_TIMEOUT,
            faulty_service="ExternalPayment",
            ground_truth_root_cause="External payment provider read timeout",
        ),
        IncidentScenario(
            incident_id="INC-003-postgres-lock",
            title="Postgres Table Lock Deadlock",
            symptom="Order completion hanging on database insert",
            injected_fault=InjectedFaultType.POSTGRES_LOCK_TIMEOUT,
            faulty_service="Postgres",
            ground_truth_root_cause="Postgres table row lock timeout",
        ),
    ]
