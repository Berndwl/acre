"""
Initial Synthetic Gate tests for ACRE Goal-Directed Causal Composition (ACRE-GDC v0.1).
Tests the 6 required invariants:
1. KNOWN_CHAIN_COMPOSITION
2. DISTRACTOR_SKILL_SUPPRESSION
3. PARTIAL_CHAIN_GAP_TARGETING
4. QUANTITY_STOP_CONDITION
5. PERSISTENT_SKILL_TRAP
6. WORLD_SHIFT_FRONTIER_REPAIR
"""

import pytest
from src.acre.core.types import ActionCandidate
from src.acre.core.goal_relevance import GoalSpec, GoalRelevanceEngine, CausalOperation


def test_known_chain_composition():
    """Test 1: Known Chain Composition (A -> B -> C -> GOAL)."""
    engine = GoalRelevanceEngine()
    goal = GoalSpec(target_entity="item_goal", target_quantity=1)

    # 3 operations: MINE A -> item_a; CRAFT at s1: item_a -> item_b; CRAFT at s2: item_b -> item_goal
    candidates = [
        ActionCandidate("MINE", "block_a", operation_id="mine_a", expected_effect={"drop": "item_a"}),
        ActionCandidate("USE_STATION", "station_01", operation_id="craft_b", proposed_inputs={"item_a": 1}, expected_effect={"item_b": 1}),
        ActionCandidate("USE_STATION", "station_02", operation_id="craft_goal", proposed_inputs={"item_b": 1}, expected_effect={"item_goal": 1}),
    ]
    hypotheses = {
        "MINE:block_a:mine_a": {"belnap": "TRUE"},
        "USE_STATION:station_01:craft_b": {"belnap": "TRUE"},
        "USE_STATION:station_02:craft_goal": {"belnap": "TRUE"},
    }
    skill_store = {
        "MINE:block_a:mine_a": {"confidence": 0.95},
        "USE_STATION:station_01:craft_b": {"confidence": 0.90},
        "USE_STATION:station_02:craft_goal": {"confidence": 0.90},
    }

    # Step 1: Inventory empty -> Frontier must be MINE A
    ops = engine.build_causal_operations(candidates, hypotheses, skill_store)
    bw = engine.compute_backward_relevance(goal, ops, {"inventory": {}})
    assert "MINE:block_a:mine_a" in bw["frontier_candidates"]

    score_mine, r_mine = engine.evaluate_candidate_goal_relevance(candidates[0], bw, {"inventory": {}})
    score_craft_b, _ = engine.evaluate_candidate_goal_relevance(candidates[1], bw, {"inventory": {}})
    assert score_mine > score_craft_b
    assert r_mine == "GOAL_FRONTIER_EXECUTION"

    # Step 2: Inventory holds item_a -> Frontier MUST transition to craft_b, NOT mine_a!
    bw2 = engine.compute_backward_relevance(goal, ops, {"inventory": {"item_a": 1}})
    assert "USE_STATION:station_01:craft_b" in bw2["frontier_candidates"]
    score_mine2, r_mine2 = engine.evaluate_candidate_goal_relevance(candidates[0], bw2, {"inventory": {"item_a": 1}})
    score_craft_b2, r_b2 = engine.evaluate_candidate_goal_relevance(candidates[1], bw2, {"inventory": {"item_a": 1}})
    
    assert score_craft_b2 > score_mine2
    assert r_mine2 == "SURPLUS_SUPPRESSED" # MINE A is suppressed because we already have enough item_a!
    assert r_b2 == "GOAL_FRONTIER_EXECUTION"


def test_distractor_skill_suppression():
    """Test 2: Distractor Skill Suppression (X -> X_reward must not dominate goal path)."""
    engine = GoalRelevanceEngine()
    goal = GoalSpec(target_entity="item_goal", target_quantity=1)

    candidates = [
        ActionCandidate("MINE", "block_target", operation_id="mine_target", expected_effect={"drop": "item_target"}),
        ActionCandidate("MINE", "block_distractor", operation_id="mine_distractor", expected_effect={"drop": "item_distractor"}),
        ActionCandidate("USE_STATION", "station_goal", operation_id="craft_goal", proposed_inputs={"item_target": 1}, expected_effect={"item_goal": 1}),
    ]
    hypotheses = {
        "MINE:block_distractor:mine_distractor": {"belnap": "TRUE"},
        "MINE:block_target:mine_target": {"belnap": "TRUE"},
        "USE_STATION:station_goal:craft_goal": {"belnap": "TRUE"},
    }
    # Distractor skill has maximum 0.99 confidence
    skill_store = {
        "MINE:block_distractor:mine_distractor": {"confidence": 0.99},
        "MINE:block_target:mine_target": {"confidence": 0.70},
    }

    ops = engine.build_causal_operations(candidates, hypotheses, skill_store)
    bw = engine.compute_backward_relevance(goal, ops, {"inventory": {}})
    
    score_distractor, r_dist = engine.evaluate_candidate_goal_relevance(candidates[1], bw, {"inventory": {}})
    score_target, r_target = engine.evaluate_candidate_goal_relevance(candidates[0], bw, {"inventory": {}})

    # High-confidence distractor is recognized as irrelevant to goal!
    assert score_distractor == 0.0
    assert r_dist == "IRRELEVANT_RESOURCE"
    assert score_target > 0.8
    assert r_target == "GOAL_FRONTIER_EXECUTION"


def test_partial_chain_gap_targeting():
    """Test 3: Partial Chain Gap Targeting (A -> B, ? -> C, B + C -> Goal)."""
    engine = GoalRelevanceEngine()
    goal = GoalSpec(target_entity="item_goal", target_quantity=1)

    candidates = [
        ActionCandidate("MINE", "block_a", operation_id="mine_a", expected_effect={"drop": "item_a"}),
        ActionCandidate("USE_STATION", "station_goal", operation_id="craft_goal", proposed_inputs={"item_a": 1, "item_c": 1}, expected_effect={"item_goal": 1}),
    ]
    # No candidate currently produces item_c!
    ops = engine.build_causal_operations(candidates, {}, {})
    bw = engine.compute_backward_relevance(goal, ops, {"inventory": {"item_a": 1}})

    # Must detect item_c as a path gap
    assert "item_c" in bw["path_gaps"]
    assert bw["regime"] == "REGIME_B_PARTIAL_PATH"


def test_quantity_stop_condition():
    """Test 4: Quantity Stop Condition (2 A -> B; stops acquiring A once held)."""
    engine = GoalRelevanceEngine()
    goal = GoalSpec(target_entity="item_b", target_quantity=1)

    candidates = [
        ActionCandidate("MINE", "block_a", operation_id="mine_a", expected_effect={"drop": "item_a"}),
        ActionCandidate("USE_STATION", "station_01", operation_id="craft_b", proposed_inputs={"item_a": 2}, expected_effect={"item_b": 1}),
    ]
    ops = engine.build_causal_operations(candidates, {}, {})

    # When 0 A held: MINE A is on frontier
    bw0 = engine.compute_backward_relevance(goal, ops, {"inventory": {"item_a": 0}})
    score0, r0 = engine.evaluate_candidate_goal_relevance(candidates[0], bw0, {"inventory": {"item_a": 0}})
    assert score0 > 0.5
    assert r0 == "GOAL_FRONTIER_EXECUTION"

    # When 1 A held: MINE A is still needed
    bw1 = engine.compute_backward_relevance(goal, ops, {"inventory": {"item_a": 1}})
    score1, r1 = engine.evaluate_candidate_goal_relevance(candidates[0], bw1, {"inventory": {"item_a": 1}})
    assert score1 > 0.5

    # When 2 A held: MINE A is SURPLUS and suppressed!
    bw2 = engine.compute_backward_relevance(goal, ops, {"inventory": {"item_a": 2}})
    score2, r2 = engine.evaluate_candidate_goal_relevance(candidates[0], bw2, {"inventory": {"item_a": 2}})
    score_craft, r_craft = engine.evaluate_candidate_goal_relevance(candidates[1], bw2, {"inventory": {"item_a": 2}})
    
    assert score2 == 0.0
    assert r2 == "SURPLUS_SUPPRESSED"
    assert score_craft > 0.8
    assert r_craft == "GOAL_FRONTIER_EXECUTION"


def test_persistent_skill_trap():
    """Test 5: Persistent Skill Trap (High confidence skill on A must not dominate B)."""
    engine = GoalRelevanceEngine()
    goal = GoalSpec(target_entity="item_b", target_quantity=1)

    candidates = [
        ActionCandidate("MINE", "block_a", operation_id="mine_a", expected_effect={"drop": "item_a"}),
        ActionCandidate("MINE", "block_b", operation_id="mine_b", expected_effect={"drop": "item_b"}),
    ]
    # MINE A has 0.99 persistent skill, but goal is B!
    hypotheses = {"MINE:block_a:mine_a": {"belnap": "TRUE"}, "MINE:block_b:mine_b": {"belnap": "UNKNOWN"}}
    skill_store = {"MINE:block_a:mine_a": {"confidence": 0.99}}

    ops = engine.build_causal_operations(candidates, hypotheses, skill_store)
    bw = engine.compute_backward_relevance(goal, ops, {"inventory": {}})

    score_a, r_a = engine.evaluate_candidate_goal_relevance(candidates[0], bw, {"inventory": {}})
    score_b, r_b = engine.evaluate_candidate_goal_relevance(candidates[1], bw, {"inventory": {}})

    assert score_a == 0.0
    assert r_a == "IRRELEVANT_RESOURCE"
    assert score_b > 0.8
    assert r_b == "GOAL_FRONTIER_EXECUTION"


def test_world_shift_frontier_repair():
    """Test 6: World Shift Frontier Repair (Invalidated edge recomputes frontier)."""
    engine = GoalRelevanceEngine()
    goal = GoalSpec(target_entity="item_goal", target_quantity=1)

    candidates = [
        ActionCandidate("MINE", "block_a", operation_id="mine_a", expected_effect={"drop": "item_a"}),
        ActionCandidate("USE_STATION", "station_01", operation_id="transform_01", proposed_inputs={"item_a": 2}, expected_effect={"item_goal": 1}),
    ]

    # Pre-shift: transform_01 has Belnap TRUE
    hypotheses = {"USE_STATION:station_01:transform_01": {"belnap": "TRUE"}}
    ops = engine.build_causal_operations(candidates, hypotheses, {})
    bw = engine.compute_backward_relevance(goal, ops, {"inventory": {"item_a": 2}})
    assert "USE_STATION:station_01:transform_01" in bw["frontier_candidates"]

    # Post-shift: transform_01 fails and becomes FALSE
    hypotheses_shifted = {"USE_STATION:station_01:transform_01": {"belnap": "FALSE"}}
    ops_shifted = engine.build_causal_operations(candidates, hypotheses_shifted, {})
    bw_shifted = engine.compute_backward_relevance(goal, ops_shifted, {"inventory": {"item_a": 2}})
    
    # False edge is pruned from the backward goal path
    assert "USE_STATION:station_01:transform_01" not in bw_shifted["frontier_candidates"]
    assert bw_shifted["regime"] == "REGIME_C_NO_PATH"
