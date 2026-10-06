"""
Unit tests for ACRE-MF Phase C (MF-PERSIST) persistence lifecycle and anti-leakage invariants.
"""

import pytest
from src.acre.benchmarks.agents.qwen_plan_executor import AdaptiveACREAgent, QwenPlanExecutor
from src.acre.core.types import ActionCandidate


def test_acre_persistent_memory_lifecycle():
    agent = AdaptiveACREAgent(llm_call_budget=16, token_budget=24000)
    
    # Simulate Episode 1 discovery: validate transform_01 on station_01
    cand_id = "USE_STATION:station_01:transform_01"
    agent._update_epistemic_state(
        candidate_id=cand_id,
        action="USE_STATION",
        target="station_01",
        operation_id="transform_01",
        outcome={"success": True, "details": "Created item_03"},
        observation={"region": "REGION_A", "inventory": {"item_01": 2}}
    )
    
    # Simulate a failed candidate that was not validated
    failed_id = "USE_STATION:station_02:synth_01"
    agent._update_epistemic_state(
        candidate_id=failed_id,
        action="USE_STATION",
        target="station_02",
        operation_id="synth_01",
        outcome={"success": False, "details": "Missing ingredients"},
        observation={"region": "REGION_B", "inventory": {}}
    )
    
    # 1. Export persistent memory
    memory = agent.export_persistent_memory()
    
    # Invariant: No absolute coordinates or seed IDs in memory
    mem_str = str(memory)
    assert "position" not in mem_str
    assert "seed" not in mem_str
    assert "scenario_id" not in mem_str
    
    # Validated mechanic is preserved
    assert cand_id in memory["hypotheses"]
    assert memory["hypotheses"][cand_id]["belnap"] == "TRUE"
    assert cand_id in memory["skill_store"]
    assert memory["skill_store"][cand_id]["confidence"] >= 0.7
    
    # Failed / unverified skill is NOT exported as a reusable skill
    assert failed_id not in memory["skill_store"]
    
    # 2. Reset agent as in a warm start, then load memory
    warm_agent = AdaptiveACREAgent(llm_call_budget=16, token_budget=24000)
    assert len(warm_agent.known_mechanics) == 0
    assert len(warm_agent.skill_store) == 0
    
    warm_agent.load_persistent_memory(memory)
    assert cand_id in warm_agent.known_mechanics
    assert cand_id in warm_agent.skill_store
    assert warm_agent.hypotheses[cand_id]["belnap"] == "TRUE"
    
    # 3. Test Selective Invalidation (World Shift in Episode 3)
    # The world changes: transform_01 unexpectedly fails on server
    warm_agent.last_action_route = "FAST"
    warm_agent._update_epistemic_state(
        candidate_id=cand_id,
        action="USE_STATION",
        target="station_01",
        operation_id="transform_01",
        outcome={"success": False, "details": "Requirement changed"},
        observation={"region": "REGION_A", "inventory": {"item_01": 2}}
    )
    
    # Skill is demoted to INVALIDATED and Belnap to CONTRADICTION
    assert warm_agent.skill_store[cand_id]["status"] == "INVALIDATED"
    assert warm_agent.skill_store[cand_id]["confidence"] == 0.0
    assert warm_agent.hypotheses[cand_id]["belnap"] == "CONTRADICTION"


def test_qwen_baseline_persistent_memory():
    qwen = QwenPlanExecutor(llm_call_budget=16, token_budget=24000)
    qwen.known_items.add("item_01")
    qwen.known_stations.add("station_01")
    qwen.text_summary = "Mined block_01 succeeded. Transformed at station_01 succeeded."
    
    memory = qwen.export_persistent_memory()
    assert "station_01" in memory["known_stations"]
    assert "Transformed at station_01" in memory["text_summary"]
    
    warm_qwen = QwenPlanExecutor(llm_call_budget=16, token_budget=24000)
    warm_qwen.load_persistent_memory(memory)
    assert "station_01" in warm_qwen.known_stations
    assert "item_01" in warm_qwen.known_items
    assert warm_qwen.text_summary == qwen.text_summary
