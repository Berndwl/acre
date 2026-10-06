"""Focused ACRE-GLM v0.1 tests.

These tests exercise the generic lifecycle boundary directly.  They do not
add temporal aging, forgetting, RL, or domain-specific planning logic.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.acre.benchmarks.domains.supply_chain.transfer_gate import SupplyChainACREAgent  # noqa: E402
from src.acre.core.goal_relevance import CausalOperation, GoalSpec  # noqa: E402


class _Case:
    """Tiny stdlib-free assertion base for the embedded benchmark runtime."""

    def assertTrue(self, value):
        assert value is True, value

    def assertFalse(self, value):
        assert value is False, value

    def assertEqual(self, left, right):
        assert left == right, (left, right)

    def assertNotEqual(self, left, right):
        assert left != right, (left, right)

    def assertIsNone(self, value):
        assert value is None, value

    def assertIn(self, item, collection):
        assert item in collection, item


def make_agent() -> SupplyChainACREAgent:
    return SupplyChainACREAgent(
        llm_call_budget=0,
        token_budget=0,
        enable_gdc=True,
        enable_dynamic_repair=True,
        enable_plan_skeleton=True,
        enable_stochastic_outcomes=True,
        max_stochastic_resamples=2,
    )


def make_operation() -> CausalOperation:
    return CausalOperation(
        candidate_id="ASSEMBLE:finished",
        action_type="ASSEMBLE",
        target="line_01",
        operation_id="assemble_finished",
        inputs={"component_A": 1},
        preconditions={},
        expected_effects={"finished_item": 1},
        outputs={"finished_item": 1},
        confidence=0.9,
        belief_state="TRUE",
    )


class GoalLifecycleScopeTests(_Case):
    def test_new_goal_gets_new_identity_and_plan_instance(self):
        agent = make_agent()
        self.assertTrue(agent.begin_goal_instance("order_001", 1))
        first_plan = agent.plan_instance_id
        self.assertTrue(agent.begin_goal_instance("order_002", 1))
        self.assertNotEqual(first_plan, agent.plan_instance_id)
        self.assertEqual(agent.goal_instance_id, "order_002")
        self.assertEqual(agent.goal_lifecycle_state, "ACTIVE")

    def test_same_goal_same_version_does_not_reset(self):
        agent = make_agent()
        agent.begin_goal_instance("order_001", 1)
        agent.plan_execution_counts["reserve"] = 1
        self.assertFalse(agent.begin_goal_instance("order_001", 1))
        self.assertEqual(agent.plan_execution_counts["reserve"], 1)

    def test_goal_version_change_creates_new_scope(self):
        agent = make_agent()
        agent.begin_goal_instance("order_001", 1)
        agent.plan_execution_counts["reserve"] = 1
        self.assertTrue(agent.begin_goal_instance("order_001", 2))
        self.assertEqual(agent.plan_execution_counts, {})
        self.assertEqual(agent.goal_version, 2)

    def test_plan_counts_do_not_cross_goal_boundary(self):
        agent = make_agent()
        agent.begin_goal_instance("order_001")
        agent.plan_execution_counts["assemble_finished"] = 1
        agent.begin_goal_instance("order_002")
        self.assertEqual(agent.plan_execution_counts, {})
        self.assertEqual(agent.plan_skeleton, {})

    def test_repair_state_does_not_cross_goal_boundary(self):
        agent = make_agent()
        agent.begin_goal_instance("order_001")
        agent.repair_active = True
        agent.repair_target = "component_A"
        agent.repair_actions = 4
        agent.stochastic_resample_operation = "order_A"
        agent.stochastic_resample_count = 2
        agent.begin_goal_instance("order_002")
        self.assertFalse(agent.repair_active)
        self.assertIsNone(agent.repair_target)
        self.assertEqual(agent.repair_actions, 0)
        self.assertIsNone(agent.stochastic_resample_operation)
        self.assertEqual(agent.stochastic_resample_count, 0)

    def test_durable_knowledge_survives_goal_transition(self):
        agent = make_agent()
        agent.hypotheses["ORDER:supplier_A:order_A"] = {"belnap": "TRUE", "operation_id": "order_A"}
        agent.skill_store["ORDER:supplier_A:order_A"] = {"confidence": 0.9, "operation_id": "order_A"}
        agent.known_mechanics.add("ORDER:supplier_A:order_A")
        agent.begin_goal_instance("order_001")
        agent.begin_goal_instance("order_002")
        self.assertIn("ORDER:supplier_A:order_A", agent.hypotheses)
        self.assertIn("ORDER:supplier_A:order_A", agent.skill_store)
        self.assertIn("ORDER:supplier_A:order_A", agent.known_mechanics)

    def test_current_world_state_can_satisfy_plan_node(self):
        agent = make_agent()
        agent.begin_goal_instance("order_001")
        goal = GoalSpec(target_entity="finished_item", target_quantity=1)
        plan = agent.goal_engine.build_plan_skeleton(
            goal,
            [make_operation()],
            {"inventory": {"finished_item": 1}},
            execution_counts={},
        )
        node = plan["nodes"]["ASSEMBLE:finished"]
        self.assertEqual(node.status, "SATISFIED")
        self.assertEqual(node.executed_runs, 0)

    def test_goal_local_execution_can_satisfy_only_current_goal(self):
        agent = make_agent()
        agent.begin_goal_instance("order_001")
        agent.plan_execution_counts["assemble_finished"] = 1
        goal = GoalSpec(target_entity="finished_item", target_quantity=1)
        old_plan = agent.goal_engine.build_plan_skeleton(goal, [make_operation()], {"inventory": {}}, agent.plan_execution_counts)
        self.assertEqual(old_plan["nodes"]["ASSEMBLE:finished"].status, "SATISFIED")
        agent.begin_goal_instance("order_002")
        new_plan = agent.goal_engine.build_plan_skeleton(goal, [make_operation()], {"inventory": {}}, agent.plan_execution_counts)
        self.assertNotEqual(new_plan["nodes"]["ASSEMBLE:finished"].status, "SATISFIED")

    def test_goal_end_is_lifecycle_only(self):
        agent = make_agent()
        agent.begin_goal_instance("order_001")
        agent.hypotheses["x"] = {"belnap": "TRUE"}
        agent.end_goal_instance("COMPLETED", "goal_state_verified")
        self.assertEqual(agent.goal_lifecycle_state, "COMPLETED")
        self.assertIn("x", agent.hypotheses)

    def test_next_goal_can_reactivate_after_close(self):
        agent = make_agent()
        agent.begin_goal_instance("order_001")
        agent.end_goal_instance("EXPIRED", "deadline")
        self.assertTrue(agent.begin_goal_instance("order_002"))
        self.assertEqual(agent.goal_lifecycle_state, "ACTIVE")
        self.assertEqual(agent.goal_instance_id, "order_002")

    def test_lifecycle_events_are_provenanced(self):
        agent = make_agent()
        agent.begin_goal_instance("order_001", 3)
        agent.end_goal_instance("CANCELLED", "external_cancel")
        events = agent.goal_lifecycle_events
        self.assertEqual(events[0]["event"], "GOAL_SCOPE_STARTED")
        self.assertEqual(events[0]["goal_version"], 3)
        self.assertEqual(events[-1]["state"], "CANCELLED")
        self.assertEqual(events[-1]["plan_instance_id"], agent.plan_instance_id)

    def test_reset_remains_full_episode_reset(self):
        agent = make_agent()
        agent.begin_goal_instance("order_001")
        agent.hypotheses["durable"] = {"belnap": "TRUE"}
        agent.reset()
        self.assertEqual(agent.goal_instance_id, None)
        self.assertEqual(agent.hypotheses, {})
        self.assertEqual(agent.plan_execution_counts, {})

    def test_scope_switch_does_not_reuse_old_last_candidate(self):
        agent = make_agent()
        agent.begin_goal_instance("order_001")
        agent.last_candidate_id = "old_candidate"
        agent.begin_goal_instance("order_002")
        self.assertIsNone(agent.last_candidate_id)


def run_focused_tests() -> list[dict]:
    rows = []
    instance = GoalLifecycleScopeTests()
    for name in sorted(dir(instance)):
        if not name.startswith("test_"):
            continue
        try:
            getattr(instance, name)()
            rows.append({"test": name, "status": "PASS"})
        except Exception as exc:  # pragma: no cover - rendered in gate artifact
            rows.append({"test": name, "status": "FAIL", "error": repr(exc)})
    return rows


if __name__ == "__main__":
    results = run_focused_tests()
    for row in results:
        print(row["status"], row["test"], row.get("error", ""))
    if any(row["status"] != "PASS" for row in results):
        raise SystemExit(1)
