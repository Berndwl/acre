"""
ACRE Benchmark Lab: Incident Diagnosis Lab Domain Adapter.
Simulates a multi-service distributed architecture (Gateway, Auth, Redis, Orders, Postgres)
with injected operational faults, structured telemetry, log streams, and distributed traces.
"""

from __future__ import annotations
import random
from typing import Dict, List, Any, Optional, Tuple

from src.acre.benchmarks.core.environment import (
    BenchmarkEnvironment,
    EnvironmentMetadata,
    BenchmarkCategory,
    EvaluationMode,
)
from src.acre.realworld.evaluation.incident_lab import (
    IncidentLabEnvironment as RawIncidentLab,
    IncidentScenario,
    InjectedFaultType,
)
from src.acre.realworld.experiments.models import DiagnosticExperiment, ExperimentActionType


class IncidentLabDomainEnvironment(BenchmarkEnvironment):
    """
    Domain adapter for multi-service incident diagnosis.
    Allows querying health endpoints, log streams, metrics, and trace spans.
    """

    SCENARIOS = [
        IncidentScenario(
            incident_id="INC-REDIS-01",
            title="Authentication Latency Spike",
            symptom="HTTP 504 Gateway Timeout on /auth/token",
            injected_fault=InjectedFaultType.REDIS_POOL_EXHAUSTION,
            faulty_service="Redis",
            ground_truth_root_cause="Redis connection pool exhaustion due to leaked connection handles",
        ),
        IncidentScenario(
            incident_id="INC-PG-02",
            title="Checkout Database Lock Congestion",
            symptom="Checkout transactions hanging with 500 errors",
            injected_fault=InjectedFaultType.POSTGRES_LOCK_TIMEOUT,
            faulty_service="Postgres",
            ground_truth_root_cause="Exclusive row lock deadlock on orders table during bulk inventory update",
        ),
        IncidentScenario(
            incident_id="INC-AUTH-03",
            title="Service-to-Service Token Rejection",
            symptom="Orders service receiving 401 Unauthorized from downstream",
            injected_fault=InjectedFaultType.AUTH_EXPIRED_CREDENTIAL,
            faulty_service="Auth",
            ground_truth_root_cause="Expired mTLS client certificate rotated with invalid private key",
        ),
        IncidentScenario(
            incident_id="INC-DNS-04",
            title="Ingress Routing Blackhole",
            symptom="Gateway dropping 40% of inbound connections",
            injected_fault=InjectedFaultType.GATEWAY_DNS_FAILURE,
            faulty_service="Gateway",
            ground_truth_root_cause="CoreDNS upstream resolver cache failure in ingress namespace",
        ),
        IncidentScenario(
            incident_id="INC-PAY-05",
            title="External Gateway Payment Failure",
            symptom="Payment webhook timeout and checkout failures",
            injected_fault=InjectedFaultType.PAYMENT_EXTERNAL_TIMEOUT,
            faulty_service="ExternalPaymentServiceMock",
            ground_truth_root_cause="Third-party payment processor SLA breach with connection drop",
        ),
    ]

    def __init__(self):
        metadata = EnvironmentMetadata(
            id="incident_lab",
            name="Incident Diagnosis Lab",
            description="Multi-service distributed incident simulation with logs, metrics, trace spans, and root-cause localization.",
            categories=[
                BenchmarkCategory.DIAGNOSIS,
                BenchmarkCategory.INFORMATION_GAIN,
                BenchmarkCategory.ROUTING,
                BenchmarkCategory.WORLD_MODEL,
            ],
            capabilities_tested={
                "voi": True,
                "memory": True,
                "skills": False,
                "mismatch": True,
                "unknown_unknown": False,
                "routing": True,
            },
            supported_agents=["Random", "Qwen Only", "ACRE Fresh", "Adaptive ACRE", "Oracle"],
            supports_semantic_mode=True,
            supports_anonymous_mode=True,
            supports_remapped_mode=False,
            supports_persistence=True,
            supports_skills=False,
            supports_world_shift=False,
            supports_batch=True,
            ground_truth_type="DISTRIBUTED_TRACE_ROOT_CAUSE",
        )
        super().__init__(metadata)
        self.raw_env: Optional[RawIncidentLab] = None
        self.current_scenario: Optional[IncidentScenario] = None
        self.services = ["Gateway", "Auth", "Redis", "Orders", "Postgres", "ExternalPaymentServiceMock"]
        self.revealed_telemetry: List[Dict[str, Any]] = []
        self.diagnosis_submitted: Optional[str] = None
        self.max_steps = 15

    def reset(
        self,
        seed: Optional[int] = None,
        mode: EvaluationMode = EvaluationMode.SEMANTIC,
        options: Optional[Dict[str, Any]] = None,
    ) -> Any:
        self.seed = seed or 42
        self.mode = mode
        self.step_count = 0
        self.is_done = False
        self.diagnosis_submitted = None
        self.revealed_telemetry = []

        rng = random.Random(self.seed)
        scenario_idx = rng.randint(0, len(self.SCENARIOS) - 1)
        self.current_scenario = self.SCENARIOS[scenario_idx]
        self.raw_env = RawIncidentLab(self.current_scenario)

        # Baseline telemetry
        init_obs = self.raw_env.get_initial_telemetry()
        for o in init_obs:
            self.revealed_telemetry.append({
                "type": o.observation_type.value,
                "service": o.subject,
                "value": o.value,
                "details": o.details,
            })

        return self.observe()

    def observe(self) -> Dict[str, Any]:
        svc_names = self.services
        if self.mode == EvaluationMode.ANONYMOUS:
            svc_map = {s: f"svc_{i+1:02d}" for i, s in enumerate(self.services)}
            displayed_svcs = list(svc_map.values())
            displayed_telemetry = []
            for item in self.revealed_telemetry:
                d = dict(item)
                d["service"] = svc_map.get(d["service"], d["service"])
                displayed_telemetry.append(d)
        else:
            displayed_svcs = svc_names
            displayed_telemetry = list(self.revealed_telemetry)

        return {
            "services": displayed_svcs,
            "incident_id": self.current_scenario.incident_id if self.current_scenario else "",
            "symptom": self.current_scenario.symptom if self.current_scenario else "",
            "recent_observations": displayed_telemetry[-5:],
            "total_observations_count": len(self.revealed_telemetry),
            "step": self.step_count,
            "max_steps": self.max_steps,
        }

    def available_actions(self) -> List[Dict[str, Any]]:
        if self.is_done:
            return []
        actions = []
        # Diagnostic inspection actions
        for svc in self.services:
            actions.append({"action": "query_health", "service": svc})
            actions.append({"action": "query_logs", "service": svc})
            actions.append({"action": "query_metrics", "service": svc})
            actions.append({"action": "trace_service", "service": svc})

        # Submit diagnosis action for each service
        for svc in self.services:
            actions.append({"action": "submit_diagnosis", "service": svc})
        return actions

    def execute(self, action: Any) -> Tuple[Dict[str, Any], float, bool, Dict[str, Any]]:
        self.step_count += 1
        if isinstance(action, str):
            action_name = action
            target_svc = "Gateway"
        elif isinstance(action, dict):
            action_name = action.get("action", "query_health")
            target_svc = action.get("service", "Gateway")
        else:
            action_name = getattr(action, "action", "query_health")
            target_svc = getattr(action, "service", "Gateway")

        cost = 1.0
        info = {"action": action_name, "service": target_svc}

        if action_name == "submit_diagnosis":
            self.diagnosis_submitted = target_svc
            self.is_done = True
            is_correct = (target_svc == self.current_scenario.faulty_service)
            info["success"] = is_correct
            info["faulty_service"] = self.current_scenario.faulty_service
            reward = 10.0 if is_correct else -5.0
            return self.observe(), reward, True, info

        # Map to diagnostic experiment
        act_type_map = {
            "query_health": ExperimentActionType.PROBE_HTTP_ENDPOINT,
            "query_logs": ExperimentActionType.INSPECT_LOGS,
            "query_metrics": ExperimentActionType.QUERY_METRICS,
            "trace_service": ExperimentActionType.ENABLE_TRACING,
        }
        exp = DiagnosticExperiment(
            id=f"exp_{self.step_count}",
            action_type=act_type_map.get(action_name, ExperimentActionType.RUN_TEST),
            target=target_svc,
            parameters={"service": target_svc, "metric": "error_rate"},
            cost=cost,
            description=f"{action_name} on {target_svc}",
        )

        obs_list = self.raw_env.execute_diagnostic_action(exp)
        for o in obs_list:
            self.revealed_telemetry.append({
                "type": o.observation_type.value,
                "service": o.subject,
                "value": o.value,
                "details": o.details,
            })

        if self.step_count >= self.max_steps:
            self.is_done = True

        return self.observe(), -cost, self.is_done, info

    def is_terminal(self) -> bool:
        return self.is_done or (self.step_count >= self.max_steps)

    def score(self) -> float:
        if not self.current_scenario:
            return 0.0
        if self.diagnosis_submitted == self.current_scenario.faulty_service:
            # Efficiency bonus for fewer steps
            step_efficiency = max(0.0, 1.0 - (self.step_count / self.max_steps) * 0.5)
            return round(step_efficiency, 3)
        return 0.0

    def _get_private_ground_truth(self) -> Dict[str, Any]:
        if not self.current_scenario:
            return {}
        return {
            "incident_id": self.current_scenario.incident_id,
            "title": self.current_scenario.title,
            "faulty_service": self.current_scenario.faulty_service,
            "injected_fault": self.current_scenario.injected_fault.value,
            "root_cause": self.current_scenario.ground_truth_root_cause,
        }
