from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from time import perf_counter
from typing import Any, Dict, List
import json

from src.acre.developer_platform.contracts import ExecutorResource, PlatformCapability
from src.acre.developer_platform.registry import CAPABILITIES, EXECUTORS

from .runtime import AdaptiveRuntime
from .store import V2Store


DOMAINS = ("commerce", "logistics", "support", "files", "browser", "it_operations", "procurement", "simulation_crafting")
EXECUTOR_ID = "acre-v2-generic-benchmark"


class BenchmarkWorld:
    def __init__(self):
        self.states: Dict[str, Dict[str, Any]] = {}

    def __call__(self, operation: str, arguments: Dict[str, Any], context: Dict[str, Any]):
        run_id = str(context["platform_run_id"])
        state = self.states.setdefault(run_id, {"bench": {"stage": 0, "observed": True}})
        if operation.startswith("advance:"):
            stage = int(operation.split(":", 1)[1])
            state["bench"]["stage"] = max(stage, int(state["bench"]["stage"]))
            return {"output": {"accepted": True}}
        return {"output": json.loads(json.dumps(state))}


def register_benchmark_capabilities() -> None:
    EXECUTORS.register(ExecutorResource(EXECUTOR_ID, "LOCAL_FUNCTION", {"purpose": "controlled-v2-benchmark"}), BenchmarkWorld())
    for domain in DOMAINS:
        read_id = f"v2bench.{domain}.observe"
        CAPABILITIES.register(PlatformCapability(
            read_id, f"Observe controlled {domain} benchmark state", domain,
            side_effect="READ_ONLY", executor_id=EXECUTOR_ID, operation="observe",
            authoritative_for=["bench.stage", "bench.observed"], discovery_enabled=False,
        ))
        for stage in range(1, 5):
            CAPABILITIES.register(PlatformCapability(
                f"v2bench.{domain}.advance_{stage}", f"Advance controlled {domain} state to stage {stage}", domain,
                side_effect="SIDE_EFFECT", executor_id=EXECUTOR_ID, operation=f"advance:{stage}",
                expected_effects=[{"path":"bench.stage", "equals":stage}], verification_capability=read_id,
                idempotency={"supported":True}, discovery_enabled=False,
            ))


def dataset() -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for domain in DOMAINS:
        for index in range(10):
            final_stage = 4 if index < 4 else 1
            read_id = f"v2bench.{domain}.observe"
            requirements = [{
                "id":"observe", "type":"OBSERVATION_REQUIRED", "description":f"Observe {domain} state",
                "target":{"path":"bench.observed", "operator":"equals", "value":True}, "capability_id":read_id,
            }]
            capabilities = [read_id]
            previous = "observe"
            for stage in range(1, final_stage + 1):
                capability = f"v2bench.{domain}.advance_{stage}"; capabilities.append(capability)
                requirements.append({
                    "id":f"stage-{stage}", "type":"ACTION_REQUIRED", "description":f"Reach {domain} stage {stage}",
                    "target":{"path":"bench.stage", "operator":"gte", "value":stage}, "depends_on":[previous],
                    "capability_id":capability,
                })
                previous = f"stage-{stage}"
            rows.append({"id":f"{domain}-{index+1:02d}", "domain":domain, "expected_min_cycles":5 if final_stage == 4 else 2,
                         "request":{"goal":f"Complete controlled {domain} workflow {index+1}", "execution_mode":"MANAGED",
                                    "capabilities":capabilities, "requirements":requirements,
                                    "budgets":{"max_steps":10, "max_actions":10}}})
    return rows


def run_generic_loop_benchmark(output: str | Path | None = None) -> Dict[str, Any]:
    register_benchmark_capabilities()
    rows = dataset(); outcomes = []
    runtime = AdaptiveRuntime(V2Store(":memory:"))
    for case in rows:
        started = perf_counter(); run = runtime.create_run(case["request"]); elapsed = (perf_counter() - started) * 1000
        cycles = len([item for item in run.trace if item.type == "ACTION_PREPARED"])
        outcomes.append({"id":case["id"], "domain":case["domain"], "status":run.status, "cycles":cycles,
                         "expected_min_cycles":case["expected_min_cycles"], "latency_ms":elapsed,
                         "actions":run.counters["actions"], "writes":run.counters["writes"],
                         "passed":run.status == "VERIFIED_SUCCESS" and cycles >= case["expected_min_cycles"]})
    by_domain: Dict[str, Dict[str, int]] = defaultdict(lambda: {"runs":0, "passed":0})
    for row in outcomes:
        by_domain[row["domain"]]["runs"] += 1; by_domain[row["domain"]]["passed"] += int(row["passed"])
    result = {
        "benchmark":"Generic Run Loop Benchmark v0.1", "scenario_count":len(outcomes), "domain_count":len(by_domain),
        "four_plus_cycle_scenarios":sum(row["cycles"] >= 4 for row in outcomes),
        "passed":sum(row["passed"] for row in outcomes), "failed":sum(not row["passed"] for row in outcomes),
        "by_domain":dict(by_domain), "outcomes":outcomes,
        "limitations":["Controlled deterministic executor", "No model calls", "No failure-injection strata", "Not evidence for real-environment generalization"],
    }
    if output:
        target = Path(output); target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result
