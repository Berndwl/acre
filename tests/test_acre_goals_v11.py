from __future__ import annotations

from src.acre.developer_platform.app import create_app
from src.acre.developer_platform.registry import EXECUTORS
from src.acre.developer_platform.runtime import DeveloperPlatformRuntime
from src.acre.goals.controller import GoalController
from src.acre.goals.store import GoalStore


def controller(tmp_path):
    EXECUTORS.world.reset()
    runtime = DeveloperPlatformRuntime()
    return GoalController(GoalStore(str(tmp_path / "goals.sqlite3")), runtime), runtime


def order_request(**overrides):
    value = {
        "objective": "Mark order 1842 as shipped.",
        "capabilities": ["orders.get", "orders.mark_shipped"],
        "context": {"capability_arguments": {
            "orders.get": {"order_id": 1842}, "orders.mark_shipped": {"order_id": 1842},
        }},
    }
    value.update(overrides)
    return value


def test_canonical_openapi_has_55_operations_and_20_goal_operations():
    schema = create_app().openapi()
    operations = [(method.upper(), path) for path, item in schema["paths"].items()
                  for method in item if method in {"get", "post", "put", "patch", "delete"}]
    assert len(operations) == 55
    assert len([item for item in operations if item[1].startswith("/v1/goals")]) == 20
    assert not [path for path in schema["paths"] if path.startswith("/v2")]
    assert not {"/v1/skills", "/v1/knowledge", "/v1/events", "/v1/workflows"} & set(schema["paths"])


def test_standalone_run_is_unchanged_and_has_no_parent_goal():
    runtime = DeveloperPlatformRuntime()
    run = runtime.create_run("Read order 1842", "MANAGED", ["orders.get"],
                             {"capability_arguments": {"orders.get": {"order_id": 1842}}})
    assert run.status == "VERIFIED_SUCCESS"
    assert run.parent_goal_id is None
    assert run.origin == "STANDALONE"
    assert run.target_requirement_ids == []


def test_goal_spawns_normal_child_runs_and_reconciles_verified_evidence(tmp_path):
    goals, runtime = controller(tmp_path)
    goal = goals.create(order_request())
    assert goal.status == "SATISFIED"
    assert len(goal.child_run_ids) == 2
    assert goal.state["order.status"] == "SHIPPED"
    assert all(runtime.get(item).parent_goal_id == goal.id for item in goal.child_run_ids)
    assert all(runtime.get(item).goal_revision == 1 for item in goal.child_run_ids)
    assert {item.status for item in goal.evidence} <= {"OBSERVED", "VERIFIED"}
    assert any(item.provenance == "VERIFIED_CURRENT_RESULT" for item in goal.evidence)


def test_already_satisfied_goal_does_not_spawn_run(tmp_path):
    goals, _ = controller(tmp_path)
    goal = goals.create({
        "objective": "Keep the flag ready", "state": {"ready": True},
        "requirements": [{"id": "ready", "target": {"path": "ready", "operator": "equals", "value": True}}],
    })
    assert goal.status == "SATISFIED"
    assert goal.child_run_ids == []


def test_goal_pause_stores_events_without_spawning_and_event_ids_dedupe(tmp_path):
    goals, _ = controller(tmp_path)
    goal = goals.create({
        "objective": "Wait for an order update", "policies": {"attention_policy": {"event_types": ["ORDER_UPDATED"]}},
        "requirements": [{"id": "delivered", "target": {"path": "order.delivered", "operator": "equals", "value": True}}],
    })
    assert goal.status == "WAITING_FOR_EVENT"
    goal.status = "ACTIVE"; goals._persist(goal)
    goals.pause(goal.id)
    event = {"event_id": "evt_one", "type": "ORDER_UPDATED", "source": "webhook", "payload": {"delivered": True}}
    first = goals.publish_event(event, goal.id); second = goals.publish_event(event, goal.id)
    assert first["accepted_by"] == [goal.id]
    assert second["duplicates"] == [goal.id]
    assert goals.get(goal.id).status == "PAUSED"
    assert goals.get(goal.id).child_run_ids == []
    assert goals.store.events(goal.id)[0]["trust"] == "UNVERIFIED"


def test_stale_child_result_is_not_merged_after_revision(tmp_path):
    goals, runtime = controller(tmp_path)
    goal = goals.create(order_request(execution_mode="BYO_EXECUTOR"))
    run = runtime.get(goal.active_run_id)
    assert run.status == "WAITING_FOR_EXECUTOR"
    goal.objective = "A revised objective"; goal.revision += 1; goals._persist(goal)
    run.result = {"order.status": "SHIPPED"}; run.status = "VERIFIED_SUCCESS"
    refreshed = goals.get(goal.id)
    assert "order.status" not in refreshed.state
    assert any(item.type == "STALE_CHILD_RUN_IGNORED" for item in refreshed.trace)


def test_goal_snapshot_survives_controller_restart(tmp_path):
    goals, runtime = controller(tmp_path)
    goal = goals.create({
        "objective": "Observe future change", "policies": {"attention_policy": {"event_types": ["CHANGE"]}},
        "requirements": [{"id": "changed", "target": {"path": "changed", "operator": "truthy"}}],
    })
    restored = GoalController(GoalStore(str(tmp_path / "goals.sqlite3")), runtime).get(goal.id)
    assert restored.id == goal.id
    assert restored.status == "WAITING_FOR_EVENT"
    assert restored.requirements[0].id == "changed"


def test_maintenance_event_invalidates_applicability_and_spawns_verification_run(tmp_path):
    goals, runtime = controller(tmp_path)
    goal = goals.create({
        "objective": "Keep order state known", "kind": "MAINTENANCE", "state": {"order.status": "PROCESSING"},
        "attention_policy": {"event_types": ["ORDER_UPDATED"]}, "capabilities": ["orders.get"],
        "context": {"capability_arguments": {"orders.get": {"order_id": 1842}}},
    })
    assert goal.status == "WAITING_FOR_EVENT" and not goal.child_run_ids
    result = goals.publish_event({"event_id": "changed", "type": "ORDER_UPDATED", "payload": {"order.status": "FAKE"}}, goal.id)
    refreshed = goals.get(goal.id)
    assert result["accepted_by"] == [goal.id]
    assert refreshed.child_run_ids
    assert refreshed.state["order.status"] == "PROCESSING"
    assert all(runtime.get(run_id).trigger_event_id == "changed" for run_id in refreshed.child_run_ids)


def test_goal_trace_is_separate_from_child_action_trace(tmp_path):
    goals, runtime = controller(tmp_path)
    goal = goals.create(order_request())
    goal_types = {item.type for item in goal.trace}
    child_types = {item.type for run_id in goal.child_run_ids for item in runtime.get(run_id).trace}
    assert "CHILD_RUN_CREATED" in goal_types
    assert "ACTION_EXECUTION_COMPLETED" not in goal_types
    assert "ACTION_EXECUTION_COMPLETED" in child_types
