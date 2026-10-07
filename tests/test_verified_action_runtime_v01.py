import hashlib
import json
from pathlib import Path

from src.acre.api.verified_action_routes import (
    EffectsRequest,
    ExecuteActionRequest,
    PrepareActionRequest,
    RepairRequest,
    execute_action,
    prepare_action,
    repair_action,
    verify_action,
    verify_effects,
)
from src.acre.capability_lab.contracts import Capability
from src.acre.capability_lab.registry import CAPABILITY_REGISTRY
from src.acre.public_api.contracts import Candidate, CandidateType, DecisionContext
from src.acre.public_api.engine import PUBLIC_DECISION_ENGINE
from src.acre.verified_actions.benchmark import ROOT, dataset_manifest, register_capabilities, tasks
from src.acre.verified_actions.runtime import ObservableFixtureWorld, VerifiedActionRuntime


def read(relative: str):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def test_frozen_multidomain_dataset_and_failures():
    manifest = dataset_manifest()
    assert manifest["tasks"] == 120
    assert len(manifest["domains"]) == 8
    assert manifest["split_counts"] == {"CALIBRATION": 40, "TEST": 64, "HOLDOUT": 16}
    assert manifest["failure_cases"] == 104
    assert all(sum(row.domain == domain for row in tasks()) == 15 for domain in manifest["domains"])


def _register_test_capability(capability_id="test.update", side_effect="SIDE_EFFECT", reversible=True):
    CAPABILITY_REGISTRY.register(Capability(
        capability_id, "test", "Controlled update", "UPDATE", {"value": {"type": "string", "required": True}}, {}, [], side_effect,
        ["resource.ready"], ["resource.value"], 0, "LOW", {}, [{"key": "resource.value", "expected": "new"}],
        {"strategy": "READ_BACK", "strength": "INDEPENDENT"}, {"supported": True}, {"supported": reversible, "capability": "test.rollback"},
    ))


def test_prepare_never_executes_and_executor_cannot_self_verify():
    _register_test_capability()
    runtime = VerifiedActionRuntime(ObservableFixtureWorld())
    action = runtime.prepare("test.update", {"value": "new"}, observed_state={"resource.ready": True}, metadata={"scenario": "EXECUTOR_FALSE_SUCCESS"})
    assert action.status == "READY"
    assert runtime.world.state.get("resource.value") is None
    runtime.execute(action.action_id)
    assert action.status == "EXECUTED_UNVERIFIED"
    assert "verified" not in action.execution_result
    runtime.verify(action.action_id)
    assert action.status == "VERIFIED_FAILURE"


def test_partial_effects_are_repaired_without_replaying_completed_effects():
    _register_test_capability("test.partial")
    capability = CAPABILITY_REGISTRY.get("test.partial")
    capability_effects = [{"key": "resource.a", "expected": 1}, {"key": "resource.b", "expected": 2}, {"key": "resource.c", "expected": 3}]
    runtime = VerifiedActionRuntime(ObservableFixtureWorld())
    action = runtime.prepare(capability.id, {"value": "new"}, observed_state={"resource.ready": True}, expected_effects=capability_effects, metadata={"scenario": "PARTIAL_SUCCESS"})
    runtime.execute(action.action_id)
    runtime.verify(action.action_id)
    assert action.status == "VERIFIED_PARTIAL"
    assert [effect.key for effect in action.expected_effects if not effect.verified] == ["resource.c"]
    result = runtime.repair(action.action_id, prepare_only=False)
    assert result["status"] == "VERIFIED_SUCCESS"
    assert runtime.world.side_effect_counts == {"resource.a": 1, "resource.b": 1, "resource.c": 1}


def test_unknown_outcome_idempotency_prevents_duplicate_side_effect():
    _register_test_capability("test.idempotent")
    runtime = VerifiedActionRuntime(ObservableFixtureWorld())
    action = runtime.prepare("test.idempotent", {"value": "new"}, observed_state={"resource.ready": True}, metadata={"scenario": "DUPLICATE_RISK", "idempotency_supported": True})
    runtime.execute(action.action_id)
    assert action.status == "EXECUTION_OUTCOME_UNKNOWN"
    second = runtime.world.execute(action)
    assert second["deduplicated"] is True
    assert runtime.world.side_effect_counts["resource.value"] == 1


def test_delayed_effect_waits_and_then_verifies():
    _register_test_capability("test.delayed")
    runtime = VerifiedActionRuntime(ObservableFixtureWorld())
    action = runtime.prepare("test.delayed", {"value": "new"}, observed_state={"resource.ready": True}, verification={"settling_window_ms": 5}, metadata={"scenario": "DELAYED_EFFECT"})
    runtime.execute(action.action_id)
    runtime.verify(action.action_id, settle=True)
    assert action.status == "VERIFIED_SUCCESS"
    assert any(row["status"] == "WAITING_FOR_EFFECT" for row in action.history)


def test_authorization_dry_run_rollback_and_bounded_no_progress():
    _register_test_capability("test.high", side_effect="HIGH_IMPACT")
    runtime = VerifiedActionRuntime(ObservableFixtureWorld())
    blocked = runtime.prepare("test.high", {"value": "new"}, observed_state={"resource.ready": True})
    assert blocked.status == "BLOCKED_AUTHORIZATION"
    dry = runtime.prepare("test.update", {"value": "new"}, observed_state={"resource.ready": True}, dry_run=True)
    runtime.execute(dry.action_id)
    assert runtime.world.state.get("resource.value") is None


def test_verified_result_flows_to_existing_decision_history():
    _register_test_capability("test.decision")
    decision = PUBLIC_DECISION_ENGINE.decide(DecisionContext(goal="Update", options=[Candidate(id="test.decision", type=CandidateType.TOOL)]))
    runtime = VerifiedActionRuntime(ObservableFixtureWorld())
    action = runtime.prepare("test.decision", {"value": "new"}, decision_id=decision.decision_id, observed_state={"resource.ready": True})
    runtime.execute(action.action_id)
    runtime.verify(action.action_id)
    assert action.status == "VERIFIED_SUCCESS"
    assert action.metadata["decision_result"]["decision_id"] == decision.decision_id


def test_public_route_contract_and_external_effect_verification():
    _register_test_capability("test.api")
    prepared = prepare_action(PrepareActionRequest(capability="test.api", arguments={"value": "new"}, observed_state={"resource.ready": True}, expected_effects=[{"key": "api.value", "expected": "new"}]))
    assert prepared["status"] == "READY"
    executed = execute_action(prepared["action_id"], ExecuteActionRequest())
    assert executed["status"] == "EXECUTED_UNVERIFIED"
    verified = verify_action(prepared["action_id"])
    assert verified["status"] == "VERIFIED_SUCCESS"
    external = verify_effects(EffectsRequest(expected=[{"key": "x", "expected": 1}], observed={"x": 0}, observation_sources=["independent_api"]))
    assert external["status"] == "VERIFIED_FAILURE"


def test_benchmark_verdicts_holdout_novel_and_ablations():
    result = read("summary/full_results.json")
    metrics = result["metrics"]
    assert metrics["B0_TRUST_EXECUTOR"]["false_success_rate"] == 0.4
    assert metrics["FULL_VERIFIED_RUNTIME"]["false_success_rate"] == 0
    assert metrics["B1_ALWAYS_VERIFY"]["unnecessary_verification_rate"] == 0.1
    assert metrics["B2_SIDE_EFFECT_VERIFY"]["unnecessary_verification_rate"] == 0
    assert metrics["FULL_VERIFIED_RUNTIME"]["duplicate_side_effect_rate"] == 0
    assert metrics["ABLATION_NO_IDEMPOTENCY"]["duplicate_side_effect_rate"] > 0
    assert metrics["FULL_VERIFIED_RUNTIME"]["task_success"] > metrics["ABLATION_NO_REPAIR"]["task_success"]
    assert metrics["FULL_VERIFIED_RUNTIME"]["precondition_failures_prevented"] == 24
    assert result["novel_capability"]["special_case_logic"] is False
    assert result["novel_capability"]["result"]["final_status"] == "VERIFIED_SUCCESS"
    assert result["holdout"]["FULL_VERIFIED_RUNTIME"]["false_success_rate"] == 0


def test_frozen_hashes_and_all_json_artifacts_are_valid():
    frozen = read("readiness/frozen_manifest.json")
    repository = Path(__file__).resolve().parents[1]
    assert hashlib.sha256((repository / "src/acre/verified_actions/benchmark.py").read_bytes()).hexdigest() == frozen["benchmark_hash"]
    assert hashlib.sha256((repository / "src/acre/verified_actions/runtime.py").read_bytes()).hexdigest() == frozen["runtime_hash"]
    for path in ROOT.rglob("*.json"):
        json.loads(path.read_text(encoding="utf-8"))
