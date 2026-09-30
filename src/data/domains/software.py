"""
Domain B: Software Bug Localization.
Procedurally generates software service topologies, bug candidates, and multi-step diagnostic telemetry.
"""

from __future__ import annotations
import random
from typing import List, Dict, Any, Set
from .base import BaseDomain
from ..logic_engine import (
    AbstractHypothesis,
    AbstractEvidence,
    TrajectoryRecord,
    SymbolicOracle,
)


class SoftwareDomain(BaseDomain):
    """Synthetic software bug localization domain."""

    STANDARD_SERVICES = [
        "auth_service",
        "api_gateway",
        "cache_redis",
        "database_orders",
        "payment_client",
        "rate_limiter",
        "inventory_worker",
        "notification_hub",
    ]
    OOD_SERVICES = [
        "grpc_mesh_ingress",
        "token_vault_sidecar",
        "parquet_indexer",
        "distributed_lock_mgr",
        "event_broker_kafka",
        "schema_registry_v3",
    ]

    BUG_TYPES = [
        ("auth_failure", "expired token or signature verification failure"),
        ("cache_stale", "stale cache entry returning outdated object"),
        ("timeout", "downstream RPC timeout (>5000ms)"),
        ("db_pool_exhaustion", "connection pool exhausted in database driver"),
        ("deserialization_err", "unexpected schema field causing JSON parse error"),
        ("rate_limited", "HTTP 429 rate limit exceeded due to burst traffic"),
        ("null_pointer", "null pointer / unhandled exception in request handler"),
    ]

    STATE_TEMPLATES = [
        "Service mesh alert: elevated error rate detected in cluster subsystem handling {svc}.",
        "Regression test suite flagged unexpected 5xx responses originating from {svc}.",
        "Production incident P2: latency spike and failed user requests traced to {svc}.",
        "Telemetry anomaly: canary deployment of {svc} triggered automated rollback alert.",
    ]

    EVIDENCE_TEMPLATES = {
        "http_status": [
            "Synthetic probe to {target} returned HTTP {val}.",
            "Healthcheck endpoint /health for {target} responded with status {val}.",
            "API gateway log for route {target} recorded status code {val}.",
        ],
        "latency": [
            "P99 latency metric for {target} measured at {val}.",
            "APM trace through {target} recorded response duration: {val}.",
        ],
        "log_level": [
            "Log stream for {target} generated log event: {val}.",
            "Syslog aggregator captured message from {target}: {val}.",
        ],
        "test_result": [
            "Integration test suite for {target} executed: {val}.",
            "Unit test runner reported {val} for module {target}.",
        ],
        "multi_hop": [
            "Distributed tracing span: downstream dependency {target} confirms successful cascade from upstream microservices: {val}.",
            "End-to-end trace propagation across route {target} confirms complete call chain integrity: {val}.",
        ],
    }

    CANDIDATE_TEMPLATES = [
        "Bug in {svc}: {desc}",
        "{svc} root cause: {desc}",
        "Hypothesis: {desc} within module {svc}",
        "Fault isolated to {svc} due to {desc}",
    ]

    def __init__(self):
        super().__init__("software")

    def candidate_to_text(self, candidate: AbstractHypothesis, rng: random.Random) -> str:
        tmpl = rng.choice(self.CANDIDATE_TEMPLATES)
        svc = candidate.attributes.get("service", candidate.name)
        desc = candidate.attributes.get("fault_desc", "unspecified software defect")
        return tmpl.format(svc=svc, desc=desc)

    def evidence_to_text(self, evidence: AbstractEvidence, rng: random.Random) -> str:
        obs_type = evidence.observation_type
        tmpls = self.EVIDENCE_TEMPLATES.get(obs_type, ["Telemetry for {target}: {val}."])
        tmpl = rng.choice(tmpls)
        return tmpl.format(target=evidence.target_entity, val=evidence.observed_value)

    def generate_problem(
        self,
        rng: random.Random,
        problem_id: str,
        num_candidates: int = 6,
        reasoning_depth: int = 3,
        num_distractors: int = 1,
        allow_contradiction: bool = False,
        allow_uncertainty: bool = True,
        unseen_entities: bool = False,
        unseen_rule_combos: bool = False,
    ) -> TrajectoryRecord:
        svc_pool = self.OOD_SERVICES if unseen_entities else self.STANDARD_SERVICES
        svc_pool = list(svc_pool)
        rng.shuffle(svc_pool)

        selected_svcs = svc_pool[:min(len(svc_pool), num_candidates)]
        while len(selected_svcs) < num_candidates:
            selected_svcs.append(f"svc_{len(selected_svcs)+1}")

        candidates: List[AbstractHypothesis] = []
        for i, svc in enumerate(selected_svcs):
            bug_code, bug_desc = rng.choice(self.BUG_TYPES)
            c_id = f"bug_{i}_{svc}"
            candidates.append(
                AbstractHypothesis(
                    id=c_id,
                    name=svc,
                    category="software_bug",
                    attributes={"service": svc, "fault_code": bug_code, "fault_desc": bug_desc},
                )
            )

        if allow_contradiction and rng.random() < 0.15:
            target_viable_count = 0
        elif allow_uncertainty and rng.random() < 0.35:
            target_viable_count = rng.randint(2, min(3, len(candidates)))
        else:
            target_viable_count = 1

        viable_candidates = set(rng.sample(candidates, k=max(1, target_viable_count)))
        if target_viable_count == 0:
            viable_candidates = set()

        eliminated_candidates = [c for c in candidates if c not in viable_candidates]
        rng.shuffle(eliminated_candidates)

        evidence_sequence: List[AbstractEvidence] = []
        steps_count = max(1, reasoning_depth)
        elim_per_step: List[List[AbstractHypothesis]] = [[] for _ in range(steps_count)]
        for idx, elim_c in enumerate(eliminated_candidates):
            step_idx = idx % steps_count
            elim_per_step[step_idx].append(elim_c)

        for step_idx in range(steps_count):
            to_eliminate = elim_per_step[step_idx]
            if unseen_rule_combos and step_idx % 2 == 1:
                obs_type = "multi_hop"
            else:
                obs_type = rng.choice(["http_status", "latency", "log_level", "test_result"])

            if to_eliminate:
                target_svc = to_eliminate[0].attributes["service"]
                if obs_type == "http_status":
                    obs_val = 200
                elif obs_type == "latency":
                    obs_val = "12ms (healthy)"
                elif obs_type == "log_level":
                    obs_val = "INFO: All connections healthy"
                else:
                    obs_val = "PASS: all test assertions succeeded"

                incomp_ids = {c.id for c in to_eliminate}
                ev = AbstractEvidence(
                    id=f"ev_step_{step_idx}_{target_svc}",
                    observation_type=obs_type,
                    target_entity=target_svc,
                    observed_value=obs_val,
                    incompatible_hypotheses=incomp_ids,
                    is_distractor=False,
                )
                evidence_sequence.append(ev)
            else:
                svc = rng.choice(selected_svcs)
                ev = AbstractEvidence(
                    id=f"ev_step_{step_idx}_neutral_{svc}",
                    observation_type=obs_type,
                    target_entity=svc,
                    observed_value="healthy",
                    incompatible_hypotheses=set(),
                    is_distractor=False,
                )
                evidence_sequence.append(ev)

        if target_viable_count == 0 and len(candidates) > 0:
            all_remaining = set(candidates) - {c for ev in evidence_sequence for c_id in ev.incompatible_hypotheses for c in candidates if c.id == c_id}
            if all_remaining:
                ev_conflict = AbstractEvidence(
                    id="ev_contradiction_log",
                    observation_type="log_level",
                    target_entity="global_monitor",
                    observed_value="FATAL: Global hardware failure, all services unreachable",
                    incompatible_hypotheses={c.id for c in all_remaining},
                    is_distractor=False,
                )
                evidence_sequence.append(ev_conflict)

        for d in range(num_distractors):
            evidence_sequence.append(
                AbstractEvidence(
                    id=f"ev_distractor_{d}",
                    observation_type="http_status",
                    target_entity=f"external_cdn_cache_{d+1}",
                    observed_value=200,
                    incompatible_hypotheses=set(),
                    is_distractor=True,
                )
            )

        steps = SymbolicOracle.compute_trajectory(candidates, evidence_sequence)

        state_tmpl = rng.choice(self.STATE_TEMPLATES)
        state_svc = candidates[0].name if candidates else "main_gateway"
        state_text = state_tmpl.format(svc=state_svc)

        return TrajectoryRecord(
            domain=self.name,
            problem_id=problem_id,
            state_description=state_text,
            all_candidates=candidates,
            all_evidence=evidence_sequence,
            steps=steps,
            metadata={
                "reasoning_depth": reasoning_depth,
                "unseen_entities": unseen_entities,
                "target_viable_count": target_viable_count,
            },
        )
