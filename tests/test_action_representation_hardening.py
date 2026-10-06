"""
ACRE Hardening Test Suite: Multi-Operation Action Representation & Loop Escape.
Verifies generic architectural invariants:
1. Multi-operation target representation
2. Operation-specific belief identity in Belnap lattice
3. Independent VOI scoring (recipe shadowing elimination)
4. Operation-specific skill contracts
5. Immediate FAST failure escalation
6. Identical-state loop suppression
7. State-change retry reactivation
8. Synthetic hardening gate
"""

import pytest
from src.acre.core.types import ActionCandidate, Action
from src.acre.core.statuses import FailureClass, EpistemicStatus
from src.acre.benchmarks.agents.qwen_plan_executor import AdaptiveACREAgent


def test_multi_operation_representation():
    """Verify distinct operations on the same target have unique candidate_ids."""
    cand_a = ActionCandidate(
        action_type="USE_STATION",
        target="station_01",
        operation_id="transform_01",
        parameters={"recipe_id": "transform_01"},
        cost=1
    )
    cand_b = ActionCandidate(
        action_type="USE_STATION",
        target="station_01",
        operation_id="craft_tool_01",
        parameters={"recipe_id": "craft_tool_01"},
        cost=1
    )
    assert cand_a.candidate_id == "USE_STATION:station_01:transform_01"
    assert cand_b.candidate_id == "USE_STATION:station_01:craft_tool_01"
    assert cand_a.candidate_id != cand_b.candidate_id


def test_belnap_independence():
    """Verify validating operation A does not mark operation B on the same target as TRUE."""
    agent = AdaptiveACREAgent(llm_call_budget=10)
    obs = {"inventory": {"item_01": 2}, "region": "REGION_A"}
    
    # Simulate success for transform_01 on station_01
    cid_a = "USE_STATION:station_01:transform_01"
    cid_b = "USE_STATION:station_01:craft_tool_01"
    
    agent._update_epistemic_state(
        candidate_id=cid_a,
        action="USE_STATION",
        target="station_01",
        operation_id="transform_01",
        outcome={"success": True, "details": "Transformed item_01 -> item_02"},
        observation=obs
    )
    
    assert agent.hypotheses[cid_a]["belnap"] == "TRUE"
    # Operation B must remain UNKNOWN
    assert agent.hypotheses.get(cid_b, {}).get("belnap", "UNKNOWN") == "UNKNOWN"
    assert cid_b not in agent.known_mechanics


def test_voi_separation_no_recipe_shadowing():
    """Verify operation A becoming known does not suppress VOI of untested operation B."""
    agent = AdaptiveACREAgent(llm_call_budget=10)
    scenario_info = {
        "goal_item": "item_03",
        "blocks": [],
        "stations": [{
            "alias": "station_01",
            "recipes": ["transform_01", "craft_tool_01"]
        }]
    }
    obs = {"inventory": {"item_01": 2, "item_02": 1}, "region": "REGION_A"}
    
    # Step 1: Validate transform_01
    cid_a = "USE_STATION:station_01:transform_01"
    agent._update_epistemic_state(
        candidate_id=cid_a,
        action="USE_STATION",
        target="station_01",
        operation_id="transform_01",
        outcome={"success": True},
        observation=obs
    )
    
    cand_a = ActionCandidate(action_type="USE_STATION", target="station_01", operation_id="transform_01")
    cand_b = ActionCandidate(action_type="USE_STATION", target="station_01", operation_id="craft_tool_01")
    
    voi_a = agent._compute_voi(cand_a, obs, scenario_info)
    voi_b = agent._compute_voi(cand_b, obs, scenario_info)
    
    # Untested craft_tool_01 must have high discovery VOI, strictly higher than already-known transform_01
    assert voi_b >= 0.90, f"Expected high VOI for untested operation B, got {voi_b}"
    assert voi_b > voi_a, f"Expected untested operation B ({voi_b}) to have higher VOI than known operation A ({voi_a})"


def test_multi_operation_skill_separation():
    """Verify compiled skill for operation A does not falsely satisfy operation B."""
    agent = AdaptiveACREAgent(llm_call_budget=10)
    obs = {"inventory": {"item_01": 2}, "region": "REGION_A"}
    
    cid_a = "USE_STATION:station_01:transform_01"
    cid_b = "USE_STATION:station_01:craft_tool_01"
    
    # Record success and compile skill for A
    agent._update_epistemic_state(
        candidate_id=cid_a,
        action="USE_STATION",
        target="station_01",
        operation_id="transform_01",
        outcome={"success": True},
        observation=obs
    )
    
    assert cid_a in agent.skill_store
    assert cid_b not in agent.skill_store
    
    cand_b = ActionCandidate(action_type="USE_STATION", target="station_01", operation_id="craft_tool_01")
    # Routing for candidate B must NOT route to FAST via skill A
    route_b = agent._get_route(cand_b, obs, last_outcome=None)
    assert route_b != "FAST", f"Candidate B should not be routed to FAST via skill A, got {route_b}"


def test_fast_failure_escalation():
    """Verify failure of a FAST action immediately escalates to MEDIUM/SLOW and does not loop on FAST."""
    agent = AdaptiveACREAgent(llm_call_budget=10)
    obs = {"inventory": {"item_01": 2}, "region": "REGION_A"}
    cid = "USE_STATION:station_01:transform_01"
    
    # Pre-compile high-confidence skill for FAST execution
    agent.skill_store[cid] = {
        "target": "station_01",
        "operation_id": "transform_01",
        "preconditions": {},
        "confidence": 0.95
    }
    agent.known_mechanics.add(cid)
    
    cand = ActionCandidate(action_type="USE_STATION", target="station_01", operation_id="transform_01")
    
    # First decision should be FAST
    route_1 = agent._get_route(cand, obs, last_outcome=None)
    assert route_1 == "FAST"
    agent.last_action_route = "FAST"
    
    # Simulate FAST action execution failure
    failed_outcome = {"action": "USE_STATION", "target": "station_01", "success": False, "details": "missing ingredients"}
    agent.last_prediction_matched = False
    agent.consecutive_mismatches = 1
    
    # Next decision must NOT be FAST
    route_2 = agent._get_route(cand, obs, last_outcome=failed_outcome)
    assert route_2 in ("MEDIUM", "SLOW"), f"Expected escalation to MEDIUM or SLOW, got {route_2}"
    assert agent.escalation_count >= 1


def test_identical_state_loop_suppression():
    """Verify that repeating the same action in an unchanged state after failure is suppressed."""
    agent = AdaptiveACREAgent(llm_call_budget=10)
    scenario_info = {
        "goal_item": "item_03",
        "blocks": [{"alias": "block_01", "requires_tool": None}],
        "stations": [{"alias": "station_01", "recipes": ["transform_01"]}]
    }
    obs = {"inventory": {"item_01": 1}, "region": "REGION_A"}
    cid = "USE_STATION:station_01:transform_01"
    cand = ActionCandidate(action_type="USE_STATION", target="station_01", operation_id="transform_01")
    
    # Execute and fail
    agent._update_epistemic_state(
        candidate_id=cid,
        action="USE_STATION",
        target="station_01",
        operation_id="transform_01",
        outcome={"success": False, "details": "failed"},
        observation=obs
    )
    
    # Under identical state obs, VOI for cand must be 0.0 (uninformative retry suppressed)
    voi = agent._compute_voi(cand, obs, scenario_info)
    assert voi == 0.0, f"Expected VOI 0.0 for identical-state uninformative retry, got {voi}"
    assert agent.last_failure_class in (FailureClass.ACTION_EXECUTION_FAILURE, FailureClass.MISSING_PRECONDITION)


def test_state_change_retry_reactivation():
    """Verify that after state changes (new inventory item acquired), a previously failing candidate becomes eligible again."""
    agent = AdaptiveACREAgent(llm_call_budget=10)
    scenario_info = {
        "goal_item": "item_03",
        "blocks": [{"alias": "block_01", "requires_tool": None}],
        "stations": [{"alias": "station_01", "recipes": ["transform_01"]}]
    }
    obs_initial = {"inventory": {"item_01": 1}, "region": "REGION_A"}
    cid = "USE_STATION:station_01:transform_01"
    cand = ActionCandidate(action_type="USE_STATION", target="station_01", operation_id="transform_01")
    
    # 1. Fail in initial state
    agent._update_epistemic_state(
        candidate_id=cid,
        action="USE_STATION",
        target="station_01",
        operation_id="transform_01",
        outcome={"success": False, "details": "missing items"},
        observation=obs_initial
    )
    # Suppressed in initial state
    assert agent._compute_voi(cand, obs_initial, scenario_info) == 0.0
    
    # 2. State changes: agent mines another item
    obs_new = {"inventory": {"item_01": 2}, "region": "REGION_A"}
    
    # In new state, fingerprint is distinct -> candidate is reactivated!
    voi_new = agent._compute_voi(cand, obs_new, scenario_info)
    assert voi_new > 0.0, f"Candidate should be eligible after state change, got VOI {voi_new}"


def test_synthetic_hardening_gate():
    """Synthetic Unit/Integration Gate (Section 37/38).
    
    Environment exposes:
      station_X:
        - op_A: requires 1 item_1, produces 1 item_2
        - op_B: requires 1 item_2, produces 1 item_3 (goal)
    
    Verifies:
      MULTI_OPERATION_REPRESENTATION: PASS
      RECIPE_SHADOWING: ELIMINATED
      FAST_LOOP_ESCAPE: PASS
      STATE_CHANGE_RETRY: PASS
    """
    agent = AdaptiveACREAgent(llm_call_budget=10)
    scenario_info = {
        "goal_item": "item_3",
        "blocks": [{"alias": "block_A", "drop_item": "item_1", "requires_tool": None}],
        "stations": [{
            "alias": "station_X",
            "recipes": [
                {"recipe_id": "op_A", "inputs": {"item_1": 1}, "outputs": {"item_2": 1}},
                {"recipe_id": "op_B", "inputs": {"item_2": 1}, "outputs": {"item_3": 1}},
            ]
        }]
    }
    
    # 1. Check Multi-Operation Representation
    candidates = agent._generate_candidates({"inventory": {}, "region": "REGION_A"}, scenario_info)
    station_cands = [c for c in candidates if c.action_type == "USE_STATION"]
    assert len(station_cands) == 2
    cand_ids = {c.candidate_id for c in station_cands}
    assert "USE_STATION:station_X:op_A" in cand_ids
    assert "USE_STATION:station_X:op_B" in cand_ids
    print("\nMULTI_OPERATION_REPRESENTATION: PASS")
    
    # 2. Check Recipe Shadowing Elimination
    # Agent learns op_A
    obs_with_item1 = {"inventory": {"item_1": 2}, "region": "REGION_A"}
    agent._update_epistemic_state(
        candidate_id="USE_STATION:station_X:op_A",
        action="USE_STATION",
        target="station_X",
        operation_id="op_A",
        outcome={"success": True},
        observation=obs_with_item1
    )
    
    # Score candidates: op_B (untested) must have high VOI and not be shadowed by op_A
    cand_a = next(c for c in station_cands if c.operation_id == "op_A")
    cand_b = next(c for c in station_cands if c.operation_id == "op_B")
    
    voi_a = agent._compute_voi(cand_a, obs_with_item1, scenario_info)
    voi_b = agent._compute_voi(cand_b, obs_with_item1, scenario_info)
    assert voi_b > voi_a, "op_B must receive higher exploratory VOI than known op_A"
    print("RECIPE_SHADOWING: ELIMINATED")
    
    # 3. Check FAST Loop Escape
    # Execute op_B when preconditions unmet (fails)
    agent.last_action_route = "FAST"
    agent._update_epistemic_state(
        candidate_id="USE_STATION:station_X:op_B",
        action="USE_STATION",
        target="station_X",
        operation_id="op_B",
        outcome={"success": False, "details": "missing item_2"},
        observation=obs_with_item1
    )
    assert agent.consecutive_failed_fast_actions <= 1
    # Next route must escalate
    escalated_route = agent._get_route(cand_b, obs_with_item1, last_outcome={"success": False})
    assert escalated_route != "FAST"
    print("FAST_LOOP_ESCAPE: PASS")
    
    # 4. Check State Change Retry
    # Agent acquires item_2
    obs_with_item2 = {"inventory": {"item_2": 1}, "region": "REGION_A"}
    voi_b_reactivated = agent._compute_voi(cand_b, obs_with_item2, scenario_info)
    assert voi_b_reactivated > 0.0, "op_B must be reactivated upon acquiring required ingredient"
    print("STATE_CHANGE_RETRY: PASS")
