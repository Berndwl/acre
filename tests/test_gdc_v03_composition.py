"""Synthetic and integration-level tests for the v0.3 plan skeleton."""

from src.acre.benchmarks.agents.qwen_plan_executor import AdaptiveACREAgent
from src.acre.benchmarks.domains.mineflayer.slb_scenarios import SLBScenario
from src.acre.core.goal_relevance import CausalOperation, GoalRelevanceEngine, GoalSpec
from scripts.run_gdc_validation import generate_validation_scenarios


def op(cid, operation_id, inputs, outputs, confidence=0.9):
    return CausalOperation(
        candidate_id=cid,
        action_type="USE_STATION",
        target="station_01",
        operation_id=operation_id,
        inputs=inputs,
        outputs=outputs,
        confidence=confidence,
        belief_state="TRUE",
    )


def skeleton(goal_item, operations, inventory=None, execution_counts=None):
    engine = GoalRelevanceEngine()
    return engine.build_plan_skeleton(
        GoalSpec(target_entity=goal_item, target_quantity=1),
        operations,
        {"inventory": inventory or {}},
        execution_counts=execution_counts or {},
    )


def test_linear_chain_exposes_only_first_node_as_ready():
    result = skeleton("goal", [
        op("A", "A", {}, {"a": 1}),
        op("B", "B", {"a": 1}, {"b": 1}),
        op("C", "C", {"b": 1}, {"goal": 1}),
    ])

    assert result["ready_candidates"] == {"A"}
    assert result["nodes"]["B"].status == "BLOCKED"
    assert result["nodes"]["C"].status == "BLOCKED"


def test_partial_order_keeps_independent_prerequisites_ready():
    result = skeleton("goal", [
        op("A", "A", {}, {"a": 1}),
        op("B", "B", {}, {"b": 1}),
        op("C", "C", {"a": 1, "b": 1}, {"goal": 1}),
    ])

    assert result["ready_candidates"] == {"A", "B"}
    assert result["nodes"]["C"].blocked_by == {"a", "b"}


def test_relevant_but_blocked_candidate_is_not_ready():
    result = skeleton("goal", [
        op("B", "B", {"a": 1}, {"b": 1}),
        op("C", "C", {"b": 1}, {"goal": 1}),
    ])

    assert result["nodes"]["C"].status == "BLOCKED"
    assert result["ready_candidates"] == set()
    assert result["path_gaps"] == {"a"}


def test_quantity_scheduling_expands_shared_producer_runs():
    result = skeleton("goal", [
        op("mine_a", "mine_a", {}, {"a": 1}),
        op("make_b", "make_b", {"a": 2}, {"b": 1}),
        op("finish", "finish", {"b": 1, "a": 1}, {"goal": 1}),
    ])

    assert result["nodes"]["mine_a"].required_runs == 3
    assert result["required_resources"]["a"] == 3


def test_executed_runs_turn_a_node_satisfied_without_forcing_replay():
    result = skeleton(
        "goal",
        [op("A", "A", {}, {"goal": 1})],
        execution_counts={"A": 1},
    )

    assert result["nodes"]["A"].status == "SATISFIED"
    assert result["ready_candidates"] == set()


def test_test_c_agent_prefers_prerequisite_acquisition_over_blocked_goal_operation():
    scenario, warm_memory, _ = generate_validation_scenarios()["TEST_C_L4_s401_ep2_Y"]
    agent = AdaptiveACREAgent(
        enable_gdc=True,
        enable_dynamic_repair=True,
        enable_plan_skeleton=True,
        identity_map=scenario.alias_map,
    )
    agent.load_persistent_memory(warm_memory)
    info = {
        "goal_item": scenario.goal_item,
        "goal_alias": scenario.goal_alias,
        "blocks": [
            {"alias": b.alias, "drop_item": b.drop_item, "drop_alias": b.drop_alias, "requires_tool": b.requires_tool}
            for b in scenario.blocks
        ],
        "stations": [
            {"alias": s.alias, "recipes": [{"recipe_id": r.recipe_id, "inputs": r.inputs, "outputs": r.outputs} for r in s.recipes]}
            for s in scenario.stations
        ],
        "alias_map": scenario.alias_map,
    }
    action, telemetry = agent.decide_action(
        {
            "region": "REGION_A",
            "inventory": {"stone_pickaxe": 1, "clay_ball": 1, "amethyst_shard": 1},
            "visible_blocks": [],
            "visible_stations": [],
        },
        None,
        info,
    )

    assert action["operation_id"] in {"mine_block_01", "mine_block_02"}
    assert action["operation_id"] not in {"assemble_01", "synth_01", "fuse_01"}
    assert telemetry["composition_enabled"] is True
    assert telemetry["decision_reason"] == "PLAN_PREREQUISITE_ACQUISITION"
