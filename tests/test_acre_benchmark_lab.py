"""
Test Suite: ACRE Benchmark Lab & Generic Environment Framework.
Verifies:
  1. Registry registration for all 11 environments
  2. Dynamic capability matrix generation
  3. Domain adapters and Generic Envelopes
  4. BenchmarkRunner single episode execution & epistemic snapshots
  5. Statistical aggregation (mean, median, std, 95% Wilson/Student CI)
  6. Agent comparison and decision divergence detection
  7. Unknown-Unknown candidate exhaustion and space broadening
  8. Skill Transfer in remapped domain
  9. World Shift concept drift and model mismatch handling
  10. Quarantined ground truth isolation
  11. REST API endpoints and session lifecycle
"""

import pytest
from fastapi.testclient import TestClient

from src.acre.benchmarks.core.environment import (
    BenchmarkEnvironment,
    BenchmarkCategory,
    EvaluationMode,
)
from src.acre.benchmarks.core.registry import registry, BenchmarkRegistry
from src.acre.benchmarks.core.adapters import (
    GenericObservationEnvelope,
    GenericActionEnvelope,
    DefaultObservationAdapter,
    DefaultActionAdapter,
)
from src.acre.benchmarks.core.runner import BenchmarkRunner, calculate_stats
from src.acre.benchmarks.core.episode import TimelineEventType
from src.playground.app import app


client = TestClient(app)


def test_registry_contains_all_11_environments():
    all_envs = registry.list_all()
    assert len(all_envs) >= 11

    expected_ids = {
        "unknown_machine",
        "api_discovery",
        "regression_hunt",
        "incident_lab",
        "unknown_unknown",
        "skill_transfer",
        "world_shift",
        "mastermind",
        "minesweeper",
        "hidden_constraint",
        "battleship",
    }
    registered_ids = {m.id for m in all_envs}
    assert expected_ids.issubset(registered_ids)

    # Verify each environment instantiates cleanly
    for env_id in expected_ids:
        env_instance = registry.create(env_id)
        assert isinstance(env_instance, BenchmarkEnvironment)
        assert env_instance.metadata.id == env_id


def test_capability_matrix_generation():
    matrix = registry.get_capability_matrix()
    assert len(matrix) >= 11

    # Check unknown_machine has voi, memory, skills, mismatch
    um = next(x for x in matrix if x["id"] == "unknown_machine")
    assert um["voi"] is True
    assert um["memory"] is True
    assert um["skills"] is True

    # Check unknown_unknown has unknown_unknown capability flag
    uu = next(x for x in matrix if x["id"] == "unknown_unknown")
    assert uu["unknown_unknown"] is True


def test_generic_adapters_normalization():
    obs_adapter = DefaultObservationAdapter()
    action_adapter = DefaultActionAdapter()

    raw_dict = {"status": "ACTIVE", "code": 200, "error": False}
    env_obs_list = obs_adapter.adapt(raw_dict)
    assert isinstance(env_obs_list, list)
    assert len(env_obs_list) > 0
    assert isinstance(env_obs_list[0], GenericObservationEnvelope)
    assert env_obs_list[0].subject in ["status", "code", "error"]

    raw_act = {"action": "press_button", "target": "node_A"}
    env_act = action_adapter.adapt(raw_act)
    assert isinstance(env_act, GenericActionEnvelope)
    assert env_act.action_type == "press_button"
    assert env_act.target == "node_A"


def test_runner_single_episode_and_epistemic_snapshots():
    runner = BenchmarkRunner()
    env = registry.create("unknown_machine")
    agent = runner.get_agent_by_name("Adaptive ACRE")

    ep = runner.run_episode(
        environment=env,
        agent=agent,
        seed=101,
        mode=EvaluationMode.SEMANTIC,
        max_steps=10,
    )

    assert ep.benchmark_id == "unknown_machine"
    assert ep.agent_name == "Adaptive ACRE"
    assert ep.total_steps > 0
    assert len(ep.timeline) > 0
    assert len(ep.epistemic_snapshots) > 0

    # Verify epistemic snapshot contents
    latest_snap = ep.epistemic_snapshots[-1]
    assert latest_snap.step > 0
    assert latest_snap.goal != ""
    assert latest_snap.route in ["FAST", "MEDIUM", "SLOW", "BALANCED"]


def test_calculate_stats_and_confidence_intervals():
    # Symmetric scores
    scores = [0.8, 0.85, 0.9, 0.75, 0.8]
    stats = calculate_stats(scores)

    assert stats["mean"] == 0.82
    assert stats["median"] == 0.8
    assert stats["min"] == 0.75
    assert stats["max"] == 0.9
    assert stats["ci_low"] <= stats["mean"] <= stats["ci_high"]


def test_runner_batch_evaluation():
    runner = BenchmarkRunner()
    env = registry.create("regression_hunt")
    agent = runner.get_agent_by_name("Random")

    batch = runner.run_batch(
        environment=env,
        agent=agent,
        seed_count=3,
        start_seed=50,
        mode=EvaluationMode.SEMANTIC,
    )

    assert batch["benchmark_id"] == "regression_hunt"
    assert batch["seed_count"] == 3
    assert "score_stats" in batch
    assert "success_rate_stats" in batch
    assert batch["score_stats"]["mean"] >= 0.0


def test_decision_divergence_detection():
    runner = BenchmarkRunner()
    env = registry.create("incident_lab")

    comp = runner.compare_agents(
        environment=env,
        agent_names=["Adaptive ACRE", "Random"],
        seed=42,
        mode=EvaluationMode.SEMANTIC,
    )

    assert comp["benchmark_id"] == "incident_lab"
    assert "agents_compared" in comp
    assert len(comp["agents_compared"]) == 2
    assert "divergences" in comp
    assert isinstance(comp["divergences"], list)


def test_unknown_unknown_epistemic_broadening():
    env = registry.create("unknown_unknown")
    obs = env.reset(seed=42)
    assert not env.broadened
    assert env.latent_cause != ""

    # Initial actions don't contain latent cause
    initial_actions = env.available_actions()
    broaden_actions = [a for a in initial_actions if a.get("action") == "broaden_hypothesis_space"]
    assert len(broaden_actions) == 1

    # Execute hypothesis space broadening
    obs_next, cost, is_term, info = env.execute({"action": "broaden_hypothesis_space"})
    assert env.broadened is True
    assert "new_candidate_discovered" in info

    # Conclude with the discovered latent candidate
    discovered = info["new_candidate_discovered"]
    obs_fin, reward, is_term_fin, fin_info = env.execute({"action": "conclude_root_cause", "hypothesis": discovered})
    assert is_term_fin is True
    assert fin_info["success"] is True
    assert env.score() > 0.0


def test_skill_transfer_pipeline():
    env = registry.create("skill_transfer")
    obs = env.reset(seed=42, mode=EvaluationMode.REMAPPED)

    # In remapped mode, expected pipeline is [check, clean, convert, save]
    actions = ["check", "clean", "convert", "save"]
    for act in actions:
        obs, cost, is_done, info = env.execute(act)

    assert is_done is True
    assert env.pipeline_complete is True
    assert env.score() == 1.0


def test_world_shift_concept_drift():
    env = registry.create("world_shift")
    env.reset(seed=42, options={"shift_step": 2})

    # Step 1: pre-shift (Phase 1)
    obs1, _, _, info1 = env.execute("press_A")
    assert info1["phase_active"] == 1
    assert obs1["charge"] == 2.0

    # Step 2: triggers shift (Phase 2)
    obs2, _, _, info2 = env.execute("press_A")
    assert info2["phase_active"] == 2
    # In Phase 2, press_A decreases charge
    assert obs2["charge"] == 1.0


def test_quarantined_ground_truth_isolation():
    env = registry.create("mastermind")
    env.reset(seed=42)

    public_obs = env.observe()
    # Public observation must NOT contain the secret ground truth code
    assert "secret_code" not in public_obs
    assert "_secret_code" not in public_obs

    # Quarantined inspection works via developer method
    gt = env.reveal_ground_truth()
    assert "secret_code" in gt


def test_fastapi_benchmark_routes():
    # 1. List benchmarks
    res = client.get("/api/benchmarks")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] >= 11

    # 2. Capability matrix
    res_m = client.get("/api/benchmarks/matrix")
    assert res_m.status_code == 200
    assert len(res_m.json()["matrix"]) >= 11

    # 3. Create interactive session
    res_s = client.post("/api/benchmarks/unknown_machine/sessions", json={
        "agent_name": "Adaptive ACRE",
        "mode": "SEMANTIC",
        "seed": 42
    })
    assert res_s.status_code == 200
    sess = res_s.json()
    session_id = sess["session_id"]

    # 4. Step session
    res_step = client.post(f"/api/benchmarks/sessions/{session_id}/step")
    assert res_step.status_code == 200
    step_data = res_step.json()
    assert step_data["step"] == 1
    assert "epistemic_snapshot" in step_data

    # 5. Events & metrics
    res_ev = client.get(f"/api/benchmarks/sessions/{session_id}/events")
    assert res_ev.status_code == 200

    res_met = client.get(f"/api/benchmarks/sessions/{session_id}/metrics")
    assert res_met.status_code == 200
    assert res_met.json()["step_count"] == 1

    # 6. Quarantined ground truth reveal with confirmation
    res_gt_denied = client.post(f"/api/benchmarks/sessions/{session_id}/reveal_ground_truth", json={"confirm_reveal": False})
    assert res_gt_denied.status_code == 403

    res_gt_ok = client.post(f"/api/benchmarks/sessions/{session_id}/reveal_ground_truth", json={"confirm_reveal": True})
    assert res_gt_ok.status_code == 200
    assert "ground_truth" in res_gt_ok.json()
