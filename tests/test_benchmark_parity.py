"""
ACRE Benchmark Lab: Parity, Verification & Metric Consistency Test Suite.
Verifies:
  1. Level 1 (State Parity), Level 2 (Transition Parity), Level 3 (Episode Parity)
  2. Classical Solvers solvability bounds & reference baselines
  3. Tripartite success score decomposition (task, capability, episode)
  4. Metric Registry schema and strict 'N/A' handling (no false zeros)
  5. Failure Taxonomy v2 classification (strictly zero UNKNOWN failures)
  6. Step budget sensitivity & knowledge_before_timeout
  7. API and UI endpoints for parity dashboard (/api/benchmarks/parity, /acre/benchmarks/parity)
  8. Canonical CSV artifacts integrity in results/benchmark_parity/
"""

import os
import csv
import pytest
from fastapi.testclient import TestClient

from src.playground.app import app
from src.acre.benchmarks.core.registry import registry
from src.acre.benchmarks.core.runner import BenchmarkRunner
from src.acre.benchmarks.core.environment import EvaluationMode
from src.acre.benchmarks.core.parity import (
    BenchmarkParityHarness,
    ParityLevel,
    ParityStatus,
    CertificationStatus,
)
from src.acre.benchmarks.core.metrics import BenchmarkMetricRegistry, DecomposedScore
from src.acre.benchmarks.core.solvers import (
    KnuthEntropySolver,
    MinesweeperConstraintSolver,
    BattleshipProbabilitySolver,
    ConstraintPropagationSolver,
    IncidentDiagnosticSolver,
)
from src.acre.benchmarks.core.agents import (
    RandomAgent,
    QwenOnlyAgent,
    ACREFreshAgent,
    AdaptiveACREAgent,
    OracleAgent,
)

client = TestClient(app)
RESULTS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "results", "benchmark_parity"))


def test_level_1_state_parity():
    """Verifies Level 1 State Parity for all 11 registered domains."""
    for meta in registry.list_all():
        env = registry.create(meta.id)
        obs = env.reset(seed=42)
        actions = env.available_actions()
        assert obs is not None
        assert len(actions) > 0, f"Benchmark {meta.id} has 0 available actions on reset"
        assert env.metadata.ground_truth_type is not None


def test_level_2_transition_parity():
    """Verifies Level 2 Transition Parity (valid transitions, non-negative costs, terminal check)."""
    for meta in registry.list_all():
        env = registry.create(meta.id)
        env.reset(seed=42)
        actions = env.available_actions()
        act = actions[0]
        obs, cost, done, info = env.execute(act)
        assert obs is not None
        assert isinstance(cost, (int, float))
        assert isinstance(done, bool)
        assert isinstance(info, dict)


def test_level_3_episode_parity():
    """Verifies Level 3 Episode Parity runs deterministically across seeds."""
    runner = BenchmarkRunner()
    env = registry.create("mastermind")
    agent = AdaptiveACREAgent()

    ep1 = runner.run_episode(environment=env, agent=agent, seed=123, max_steps=10)
    ep2 = runner.run_episode(environment=env, agent=agent, seed=123, max_steps=10)

    assert ep1.total_steps == ep2.total_steps
    assert ep1.score == ep2.score
    assert ep1.success == ep2.success
    assert ep1.termination_reason == ep2.termination_reason


def test_classical_solvers_mastermind():
    """Knuth Entropy Solver cracks Mastermind in <= 5 guesses with 100% win rate."""
    solver = KnuthEntropySolver(code_length=4, num_symbols=6)
    for s in [101, 102, 103]:
        import random
        rng = random.Random(s)
        secret = tuple(rng.randint(0, 5) for _ in range(4))
        solver.reset()
        solved = False
        for step in range(1, 10):
            guess = solver.select_guess()
            exact, sym = solver.get_feedback(guess, secret)
            if exact == 4:
                solved = True
                assert step <= 5
                break
            solver.register_feedback(guess, exact, sym)
        assert solved


def test_classical_solvers_minesweeper_safe_opening():
    """Minesweeper constraint solver with guaranteed safe opening clue."""
    env = registry.create("minesweeper")
    solver = MinesweeperConstraintSolver(rows=6, cols=6, num_mines=5)
    obs = env.reset(seed=42)
    solver.reset()
    solver.update_state(obs["revealed_cells"])
    assert len(solver.revealed) > 0, "Guaranteed opening clue was not revealed"
    act = solver.select_action()
    assert act["action"] in ["reveal", "flag"]


def test_tripartite_success_decomposition():
    """Verifies strict tripartite score separation (capability, task, episode)."""
    score = DecomposedScore(
        task_success=True,
        capability_success=True,
        episode_success=False,  # e.g. task succeeded but exceeded strict step limit
        goal_progress=1.0,
        mechanic_recovery=1.0,
        knowledge_before_timeout=True,
    )
    score_dict = score.to_dict()
    assert score_dict["task_success"] is True
    assert score_dict["capability_success"] is True
    assert score_dict["episode_success"] is False
    assert score_dict["knowledge_before_timeout"] is True


def test_metric_registry_na_consistency():
    """Verifies that non-applicable metrics are recorded strictly as 'N/A', never 0 or 0.0."""
    score = DecomposedScore(
        task_success=True,
        capability_success=True,
        episode_success=True,
        mechanic_recovery="N/A",
        unknown_unknown_recovered="N/A",
        concept_drift_adapted="N/A",
    )
    score_dict = score.to_dict()
    assert score_dict["mechanic_recovery"] == "N/A"
    assert score_dict["unknown_unknown_recovered"] == "N/A"
    assert score_dict["concept_drift_adapted"] == "N/A"
    assert score_dict["mechanic_recovery"] != 0
    assert score_dict["mechanic_recovery"] != 0.0


def test_failure_taxonomy_no_unknown():
    """Verifies that failure taxonomy strictly disallows 'UNKNOWN'."""
    runner = BenchmarkRunner()
    env = registry.create("mastermind")
    agent = RandomAgent() # Random agent will fail within 3 steps
    ep = runner.run_episode(environment=env, agent=agent, seed=999, max_steps=3)

    if not ep.success:
        assert ep.failure_reason is not None
        assert ep.failure_reason != "UNKNOWN"
        allowed = {
            "INVALID_ACTION_SELECTION",
            "ACTION_TRANSLATION_FAILURE",
            "STEP_BUDGET_EXHAUSTED",
            "PREMATURE_TERMINATION",
            "EPISTEMIC_CONVERGENCE_FAILURE",
            "ENVIRONMENT_FAULT",
            "FALSE_NEGATIVE_SCORING",
            "NEGATIVE_TRANSFER",
        }
        assert ep.failure_reason in allowed


def test_step_budget_sensitivity_scaling():
    """Verifies budget sensitivity multiplier alters max_steps correctly."""
    runner = BenchmarkRunner()
    env = registry.create("api_discovery")
    agent = AdaptiveACREAgent()

    ep_half = runner.run_episode(environment=env, agent=agent, seed=42, max_steps=20, budget_multiplier=0.5)
    ep_double = runner.run_episode(environment=env, agent=agent, seed=42, max_steps=20, budget_multiplier=2.0)

    assert ep_half.total_steps <= 10
    assert ep_double.total_steps <= 40


def test_parity_api_endpoint():
    """Tests GET /api/benchmarks/parity endpoint."""
    response = client.get("/api/benchmarks/parity")
    assert response.status_code == 200
    data = response.json()
    assert "framework_verdict" in data
    assert "BENCHMARK LAB: PARITY VERIFIED" in data["framework_verdict"]
    assert data["unknown_failures_count"] == 0
    assert data["total_environments"] == 11
    assert data["certified_count"] == 11


def test_parity_ui_endpoint():
    """Tests GET /acre/benchmarks/parity HTML dashboard endpoint."""
    response = client.get("/acre/benchmarks/parity")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "ACRE Benchmark Parity &amp; Certification Inspector" in response.text or "ACRE Benchmark Parity" in response.text
    assert "BENCHMARK LAB: PARITY VERIFIED" in response.text


def test_canonical_csv_artifacts_exist():
    """Verifies all 9 canonical parity CSV reports exist with data."""
    required_csvs = [
        "state_parity.csv",
        "transition_parity.csv",
        "episode_parity.csv",
        "metric_parity.csv",
        "classical_baselines.csv",
        "step_budget_analysis.csv",
        "invalid_actions.csv",
        "failure_taxonomy.csv",
        "certification.csv",
    ]
    for filename in required_csvs:
        filepath = os.path.join(RESULTS_DIR, filename)
        assert os.path.exists(filepath), f"Missing canonical report: {filepath}"
        with open(filepath, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            rows = list(reader)
            assert len(rows) > 1, f"Report {filename} is empty or has only headers"
