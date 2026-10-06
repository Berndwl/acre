"""Focused regression for the post-TER plan-effect audit."""

from src.acre.core.goal_relevance import CausalOperation, GoalRelevanceEngine, GoalSpec


def operation(candidate_id, operation_id, inputs, outputs):
    return CausalOperation(
        candidate_id=candidate_id,
        action_type="ORDER",
        target="supplier",
        operation_id=operation_id,
        inputs=inputs,
        outputs=outputs,
        confidence=0.9,
        belief_state="TRUE",
    )


def test_authoritative_consumed_effect_reopens_plan_node():
    engine = GoalRelevanceEngine()
    goal = GoalSpec(target_entity="goal", target_quantity=1)
    ops = [
        operation("order_b", "order_b", {}, {"component_B": 1}),
        operation("finish", "finish", {"component_B": 1}, {"goal": 1}),
    ]

    plan = engine.build_plan_skeleton(
        goal,
        ops,
        {"inventory": {}, "pending_effects": {}, "effect_state_authoritative": True},
        execution_counts={"order_b": 1},
    )

    assert plan["nodes"]["order_b"].status == "READY"
    assert "order_b" in plan["ready_candidates"]


def test_authoritative_pending_effect_satisfies_without_duplicate_execution():
    engine = GoalRelevanceEngine()
    goal = GoalSpec(target_entity="component_B", target_quantity=1)
    ops = [operation("order_b", "order_b", {}, {"component_B": 1})]

    plan = engine.build_plan_skeleton(
        goal,
        ops,
        {
            "inventory": {},
            "pending_effects": {"component_B": 1},
            "effect_state_authoritative": True,
        },
        execution_counts={"order_b": 1},
    )

    assert plan["nodes"]["order_b"].status == "SATISFIED"
    assert plan["ready_candidates"] == set()
