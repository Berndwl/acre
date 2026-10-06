"""Regression tests for the ACRE-GDC canonical identity boundary."""

from src.acre.benchmarks.agents.qwen_plan_executor import AdaptiveACREAgent
from src.acre.core.goal_relevance import GoalRelevanceEngine, GoalSpec
from src.acre.core.identity import CanonicalIdentityService
from src.acre.core.types import ActionCandidate


def _identity():
    return CanonicalIdentityService({
        "item_A": "minecraft:raw_a",
        "item_B": "minecraft:refined_b",
        "item_C": "minecraft:component_c",
        "goal": "minecraft:goal_physical",
        "tool": "minecraft:tool_physical",
    })


def test_physical_alias_canonical_equivalence():
    identity = _identity()
    assert identity.canonicalize_entity("item_B") == "item_B"
    assert identity.canonicalize_entity("minecraft:refined_b") == "item_B"
    assert identity.canonicalize_entity("refined_b") == "item_B"
    assert identity.canonicalize_count_map({"item_B": 1, "minecraft:refined_b": 2}) == {"item_B": 3}


def test_goal_frontier_cross_namespace_chain():
    identity = _identity()
    engine = GoalRelevanceEngine()
    engine.set_identity_service(identity)
    goal = GoalSpec(target_entity="minecraft:goal_physical", identity_service=identity)
    candidates = [
        ActionCandidate("MINE", "block_a", operation_id="mine_a", expected_effect={"drop": "minecraft:raw_a"}),
        ActionCandidate(
            "USE_STATION", "station_01", operation_id="craft_b",
            proposed_inputs={"item_A": 1}, expected_effect={"minecraft:refined_b": 1}
        ),
        ActionCandidate(
            "USE_STATION", "station_02", operation_id="craft_goal",
            proposed_inputs={"minecraft:refined_b": 1}, expected_effect={"goal": 1}
        ),
    ]
    ops = engine.build_causal_operations(candidates, {}, {})
    frontier = engine.compute_backward_relevance(goal, ops, {"inventory": {}})
    assert "MINE:block_a:mine_a" in frontier["frontier_candidates"]
    assert frontier["regime"] == "REGIME_A_KNOWN_PATH"


def test_persisted_skill_identity_normalization():
    agent = AdaptiveACREAgent(identity_map=_identity().alias_to_physical)
    agent.load_persistent_memory({
        "hypotheses": {
            "USE_STATION:station_01:craft_b": {
                "belnap": "TRUE", "target": "station_01"
            }
        },
        "skill_store": {
            "USE_STATION:station_01:craft_b": {
                "target": "station_01",
                "preconditions": {"minecraft:raw_a": 1, "requires_tool": "minecraft:tool_physical"},
                "postconditions": {"minecraft:refined_b": 1},
                "confidence": 0.9,
            }
        },
        "known_mechanics": ["USE_STATION:station_01:craft_b"],
        "operations_validated": ["craft_b"],
    })
    skill = agent.skill_store["USE_STATION:station_01:craft_b"]
    assert skill["preconditions"]["item_A"] == 1
    assert skill["preconditions"]["requires_tool"] == "tool"
    assert skill["postconditions"] == {"item_B": 1}


def test_no_duplicate_causal_nodes_for_alias():
    identity = _identity()
    engine = GoalRelevanceEngine()
    engine.set_identity_service(identity)
    candidates = [
        ActionCandidate("MINE", "block_a", operation_id="mine_alias", expected_effect={"drop": "item_B"}),
        ActionCandidate("MINE", "block_b", operation_id="mine_physical", expected_effect={"drop": "minecraft:refined_b"}),
    ]
    ops = engine.build_causal_operations(candidates, {}, {})
    produced = {output for op in ops for output in op.outputs}
    assert produced == {"item_B"}


def test_goal_completion_physical_to_canonical():
    identity = _identity()
    goal = GoalSpec(target_entity="goal", identity_service=identity)
    assert goal.is_satisfied({"inventory": {"minecraft:goal_physical": 1}})


def test_world_shift_recomputes_canonical_frontier():
    identity = _identity()
    engine = GoalRelevanceEngine()
    engine.set_identity_service(identity)
    goal = GoalSpec(target_entity="goal", identity_service=identity)
    candidates = [
        ActionCandidate("MINE", "block_a", operation_id="mine_a", expected_effect={"drop": "item_A"}),
        ActionCandidate(
            "USE_STATION", "station_01", operation_id="craft_goal",
            proposed_inputs={"item_A": 1}, expected_effect={"minecraft:goal_physical": 1}
        ),
    ]
    valid = engine.build_causal_operations(
        candidates, {"USE_STATION:station_01:craft_goal": {"belnap": "TRUE"}}, {}
    )
    assert "USE_STATION:station_01:craft_goal" in engine.compute_backward_relevance(
        goal, valid, {"inventory": {"item_A": 1}}
    )["frontier_candidates"]

    invalidated = engine.build_causal_operations(
        candidates, {"USE_STATION:station_01:craft_goal": {"belnap": "FALSE"}}, {}
    )
    repaired = engine.compute_backward_relevance(
        goal, invalidated, {"inventory": {"item_A": 1}}
    )
    assert "USE_STATION:station_01:craft_goal" not in repaired["frontier_candidates"]
    assert repaired["regime"] == "REGIME_C_NO_PATH"
