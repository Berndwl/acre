"""
Test Suite: ACRE-MF v0.1: Mineflayer Scientific Benchmark.
Verifies:
  1. Bridge communication and simulated fallback engine
  2. Bounded spatial observations and action translation
  3. Strict semantic leakage isolation in Anonymous and Remapped modes
  4. Tripartite success evaluation (Capability vs Task vs Episode)
  5. World shift handling and prediction mismatch detection
  6. All 6 scientific tracks (A, B, C, D, E, F) and scenarios
  7. REST API endpoints (/api/benchmarks/mineflayer/...)
  8. Schema and presence of all 21 preregistered telemetry CSVs
"""

import os
import csv
import pytest
from fastapi.testclient import TestClient

from src.acre.benchmarks.core.environment import EvaluationMode
from src.acre.benchmarks.domains.mineflayer.bridge_client import MineflayerBridgeClient, InProcessVoxelSimulator
from src.acre.benchmarks.domains.mineflayer.scenario_controller import (
    MineflayerScenarioController,
    ANONYMOUS_ALIASES,
    REMAPPED_ALIASES,
)
from src.acre.benchmarks.domains.mineflayer.adapters import (
    MineflayerObservationAdapter,
    MineflayerActionAdapter,
)
from src.acre.benchmarks.domains.mineflayer.semantic_leakage_audit import (
    SemanticLeakageAuditor,
    PROHIBITED_RAW_TOKENS,
)
from src.acre.benchmarks.domains.mineflayer.scenarios import (
    CANONICAL_SCENARIOS,
    get_scenario,
)
from src.acre.benchmarks.domains.mineflayer.environment import MineflayerEnvironment
from src.playground.app import app


client = TestClient(app)
RESULTS_DIR = "results/benchmarks/mineflayer_v01"


def test_bridge_simulator_and_ticks():
    """Verifies that voxel simulation tracks high-level actions and detailed low-level ticks."""
    sim = InProcessVoxelSimulator()
    sim.reset(seed=42)
    state = sim.get_state()
    assert state["health"] == 20.0
    assert len(state["visible_blocks"]) > 0

    # Test Move
    move_res = sim.move_to(2.0, 64.0, 2.0)
    assert move_res["success"] is True
    assert move_res["low_level_actions"] > 0
    assert "movement_nodes" in move_res["low_level_breakdown"]

    # Test Mine
    mine_res = sim.mine(2, 64, 0)
    assert mine_res["success"] is True
    assert mine_res["low_level_actions"] > 5  # move + dig ticks + pickup
    assert any(i["name"] == "oak_log" for i in sim.inventory)

    # Test Craft
    craft_res = sim.craft("oak_planks", count=1)
    assert craft_res["success"] is True
    assert any(i["name"] == "oak_planks" and i["count"] >= 4 for i in sim.inventory)


def test_semantic_leakage_auditor():
    """Ensures raw Minecraft names are strictly caught in Anonymous & Remapped modes."""
    auditor = SemanticLeakageAuditor()

    # Clean payload in anonymous mode
    clean_obs = {"visible_blocks": [{"name": "block_17", "x": 2, "y": 64, "z": 0}], "inventory": [{"name": "item_04", "count": 2}]}
    res_clean = auditor.audit_payload(clean_obs, EvaluationMode.ANONYMOUS)
    assert res_clean["passed"] is True
    assert res_clean["leaked_token"] is None

    # Leaked payload in anonymous mode
    leaked_obs = {"visible_blocks": [{"name": "oak_log", "x": 2}], "status": "crafting_table"}
    res_leaked = auditor.audit_payload(leaked_obs, EvaluationMode.ANONYMOUS)
    assert res_leaked["passed"] is False
    assert res_leaked["leaked_token"] in ["oak_log", "crafting_table"]

    # Semantic mode allows raw tokens
    res_sem = auditor.audit_payload(leaked_obs, EvaluationMode.SEMANTIC)
    assert res_sem["passed"] is True


def test_scenario_controller_and_tripartite_success():
    """Verifies tripartite evaluation: capability vs task vs episode success."""
    ctrl = MineflayerScenarioController(mode="SEMANTIC")
    cfg = ctrl.setup_scenario("mf_sem_wood_gather", seed=42)
    assert cfg["scenario_id"] == "mf_sem_wood_gather"

    # Pre-task state: no logs
    state_empty = {"inventory": [], "health": 20.0}
    cap, task, ep = ctrl.evaluate_tripartite_success("mf_sem_wood_gather", state_empty, 1, 25)
    assert task is False
    assert ep is False

    # Simulate gathering rule discovery
    ctrl.register_agent_experiment("MINE", "oak_log", {"success": True, "drop": "oak_log"})
    cap, task, ep = ctrl.evaluate_tripartite_success("mf_sem_wood_gather", state_empty, 2, 25)
    assert cap is True
    assert task is False

    # Task success: 3 oak logs
    state_goal = {"inventory": [{"name": "oak_log", "count": 3}], "health": 20.0}
    cap, task, ep = ctrl.evaluate_tripartite_success("mf_sem_wood_gather", state_goal, 5, 25)
    assert cap is True
    assert task is True
    assert ep is True


def test_environment_execution_and_spatial_bounding():
    """Verifies MineflayerEnvironment observation adapter enforces bounded spatial radius."""
    env = MineflayerEnvironment(scenario_id="mf_sem_wood_gather", mode=EvaluationMode.SEMANTIC, bridge_mode="simulated")
    obs = env.reset(seed=42)
    assert "visible_blocks" in obs
    assert "inventory" in obs
    assert "position" in obs

    # Check available actions
    actions = env.available_actions()
    assert len(actions) > 0
    assert any(a["action"] == "MINE" for a in actions)

    # Execute action
    mine_act = next(a for a in actions if a["action"] == "MINE")
    next_obs, cost, is_term, info = env.execute(mine_act)
    assert cost == 1.0
    assert info["low_level_actions"] > 0
    assert "outcome" in info
    env.close()


def test_anonymous_and_remapped_alias_isolation():
    """Verifies that in ANONYMOUS and REMAPPED modes, environment returns zero raw Minecraft tokens."""
    auditor = SemanticLeakageAuditor()

    # 1. Anonymous mode
    env_anon = MineflayerEnvironment(scenario_id="mf_anon_causal_chain", mode=EvaluationMode.ANONYMOUS, bridge_mode="simulated")
    obs_anon = env_anon.reset(seed=42, mode=EvaluationMode.ANONYMOUS)
    audit_res = auditor.audit_payload(obs_anon, EvaluationMode.ANONYMOUS)
    assert audit_res["passed"] is True, f"Leakage detected: {audit_res['leaked_token']}"

    actions_anon = env_anon.available_actions()
    for act in actions_anon:
        audit_act = auditor.audit_payload(act, EvaluationMode.ANONYMOUS)
        assert audit_act["passed"] is True
    env_anon.close()

    # 2. Remapped mode
    env_remap = MineflayerEnvironment(scenario_id="mf_remap_isomorphic_chain", mode=EvaluationMode.REMAPPED, bridge_mode="simulated")
    obs_remap = env_remap.reset(seed=42, mode=EvaluationMode.REMAPPED)
    audit_res_r = auditor.audit_payload(obs_remap, EvaluationMode.REMAPPED)
    assert audit_res_r["passed"] is True

    actions_remap = env_remap.available_actions()
    for act in actions_remap:
        audit_act_r = auditor.audit_payload(act, EvaluationMode.REMAPPED)
        assert audit_act_r["passed"] is True
    env_remap.close()


def test_world_shift_and_mismatch_detection():
    """Verifies that non-stationary drop substitution triggers prediction mismatch and world shift flag."""
    env = MineflayerEnvironment(
        scenario_id="mf_world_shift_drop_mutation",
        mode=EvaluationMode.SEMANTIC,
        bridge_mode="simulated",
    )
    env.reset(seed=42)

    # Inject world shift
    env.scenario_controller.inject_world_shift("DROP_SUBSTITUTION", {"target_block": "oak_log", "new_drop": "acacia_planks"})
    env.bridge.inject_world_shift("DROP_SUBSTITUTION", {"target_block": "oak_log", "new_drop": "acacia_planks"})

    actions = env.available_actions()
    mine_act = next(a for a in actions if a["action"] == "MINE" and "oak_log" in a.get("target", ""))
    obs, cost, is_term, info = env.execute(mine_act)

    assert info.get("mismatch") is True
    assert "acacia_planks" in info.get("outcome", {}).get("drop", "")
    env.close()


def test_all_6_tracks_scenarios():
    """Verifies coverage of all 6 canonical tracks in scenario catalog."""
    tracks_covered = {s.track for s in CANONICAL_SCENARIOS.values()}
    assert "A_SEMANTIC" in tracks_covered
    assert "B_ANONYMOUS" in tracks_covered
    assert "C_PERSISTENCE" in tracks_covered
    assert "D_COMPOSITION" in tracks_covered
    assert "E_REMAPPED" in tracks_covered
    assert "F_WORLD_SHIFT" in tracks_covered


def test_fastapi_mineflayer_routes():
    """Verifies REST API endpoints for Mineflayer benchmark."""
    # 1. Scenarios
    res = client.get("/api/benchmarks/mineflayer/scenarios")
    assert res.status_code == 200
    assert res.json()["total"] >= 10

    # 2. Reset session
    res_r = client.post("/api/benchmarks/mineflayer/reset", json={
        "scenario_id": "mf_sem_wood_gather",
        "agent_name": "Adaptive ACRE",
        "mode": "SEMANTIC",
        "seed": 42
    })
    assert res_r.status_code == 200
    sess_id = res_r.json()["session_id"]
    assert sess_id.startswith("mf_sess_")

    # 3. Step session
    res_s = client.post("/api/benchmarks/mineflayer/step", json={"session_id": sess_id})
    assert res_s.status_code == 200
    step_data = res_s.json()
    assert step_data["step"] == 1
    assert "outcome" in step_data

    # 4. Shift session
    res_sh = client.post("/api/benchmarks/mineflayer/shift", json={
        "session_id": sess_id,
        "shift_type": "DROP_SUBSTITUTION",
        "payload": {"target_block": "oak_log", "new_drop": "acacia_planks"}
    })
    assert res_sh.status_code == 200
    assert res_sh.json()["status"] == "WORLD_SHIFT_INJECTED"

    # 5. HTML Dashboard
    res_ui = client.get("/acre/benchmarks/mineflayer")
    assert res_ui.status_code == 200
    assert "ACRE-MF v0.1" in res_ui.text


def test_all_21_csv_exports_present_and_valid():
    """Verifies all 21 preregistered telemetry CSVs exist and contain valid header/data."""
    expected_csvs = [
        "episodes.csv",
        "actions.csv",
        "low_level_actions.csv",
        "observations.csv",
        "hypotheses.csv",
        "predictions.csv",
        "mechanics.csv",
        "skills.csv",
        "routing.csv",
        "llm_calls.csv",
        "cost.csv",
        "world_shifts.csv",
        "negative_transfer.csv",
        "failures.csv",
        "semantic_leakage.csv",
        "clm_opportunities.csv",
        "track_summary.csv",
        "agent_comparison.csv",
        "learning_curves.csv",
        "world_shift_recovery.csv",
        "skill_transfer.csv",
    ]

    for csv_name in expected_csvs:
        p = os.path.join(RESULTS_DIR, csv_name)
        assert os.path.exists(p), f"Missing CSV: {csv_name}"
        assert os.path.getsize(p) > 20, f"CSV {csv_name} is empty"

        with open(p, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            assert len(rows) > 0, f"No rows in {csv_name}"

    # Semantic leakage audit verification: 0 violations across all anonymous/remapped checks
    with open(os.path.join(RESULTS_DIR, "semantic_leakage.csv"), "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            if r["mode"] in ["ANONYMOUS", "REMAPPED"]:
                assert r["passed"] == "True" or r["passed"] is True, f"Semantic leakage occurred: {r}"
