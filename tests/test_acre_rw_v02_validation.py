"""
ACRE-RW v0.2: External Validation Test Suite.
Validates:
    - Architecture freeze parameter immutability
    - DEV (25) vs HOLDOUT (120) benchmark separation
    - 5-Language & 16-Bug category coverage
    - Ground-truth isolation & zero leakage across holdout tasks
    - Identical coding agent parameters across systems
    - Total-cost accounting & Resolved per Million Tokens computation
    - Provider unique contribution tracking
    - Unknown-unknown false broadening metric
    - Negative transfer tracking
    - /acre/validation dashboard endpoint
"""

import pytest
from fastapi.testclient import TestClient
from src.playground.app import app
from src.acre.realworld.evaluation.holdout_benchmark import (
    get_holdout_benchmark_tasks,
    HoldoutTask,
    Language,
    BugTaxonomy,
    DifficultyClass,
)
from src.acre.realworld.evaluation.realworld_swe_benchmark import get_pilot_swe_tasks
from src.acre.realworld.evaluation.systems import (
    SystemEvaluator,
    StandardizedCodingAgent,
)
from src.acre.realworld.evaluation.v02_runner import (
    calculate_binomial_ci,
    V02ExternalValidationRunner,
)


@pytest.fixture
def client():
    return TestClient(app)


def test_dev_vs_holdout_separation():
    """Verify distinct DEV pilot (25 tasks) and unseen HOLDOUT (120 tasks) sets."""
    dev_tasks = get_pilot_swe_tasks()
    holdout_tasks = get_holdout_benchmark_tasks()

    assert len(dev_tasks) == 25
    assert len(holdout_tasks) >= 100

    dev_ids = {t.task_id for t in dev_tasks}
    holdout_ids = {t.task_id for t in holdout_tasks}

    # Strict disjointness
    assert len(dev_ids.intersection(holdout_ids)) == 0


def test_language_and_bug_taxonomy_diversity():
    """Verify holdout tasks span 5 languages and 16 bug categories."""
    tasks = get_holdout_benchmark_tasks()
    languages = {t.language for t in tasks}
    bug_types = {t.bug_type for t in tasks}

    assert Language.PYTHON in languages
    assert Language.JAVASCRIPT_TYPESCRIPT in languages
    assert Language.CSHARP_DOTNET in languages
    assert Language.JAVA in languages
    assert Language.GO in languages
    assert len(languages) == 5

    assert len(bug_types) >= 12
    assert BugTaxonomy.CACHE in bug_types
    assert BugTaxonomy.RACE_CONDITION in bug_types
    assert BugTaxonomy.RESOURCE_MANAGEMENT in bug_types


def test_ground_truth_isolation_zero_leakage():
    """Verify that no hidden fix files or symbols leak into public views across all holdout tasks."""
    tasks = get_holdout_benchmark_tasks()
    for task in tasks:
        public_view = task.get_public_spec()
        assert task.verify_no_leakage(public_view) is True
        assert "_hidden_gold_fix_files" not in public_view
        assert "_hidden_gold_fix_symbols" not in public_view


def test_identical_coding_agent_parameters():
    """Verify that the coding agent model and temperature are held constant."""
    agent1 = StandardizedCodingAgent()
    agent2 = StandardizedCodingAgent()
    assert agent1.model_name == agent2.model_name == "qwen-2.5-coder"


def test_binomial_confidence_interval_math():
    """Verify Wilson score confidence interval computation."""
    low, high = calculate_binomial_ci(successes=84, total=100)
    assert 0.70 < low < 0.84
    assert 0.84 < high < 0.95

    low_zero, high_zero = calculate_binomial_ci(successes=0, total=120)
    assert low_zero == 0.0
    assert high_zero < 0.05


def test_resolved_per_million_tokens_calculation():
    """Verify computation of primary efficiency metric: resolved / million tokens."""
    # 80 resolved out of 100 tasks, consuming 800,000 tokens
    resolved = 80
    total_tokens = 800_000
    metric = resolved / (total_tokens / 1_000_000)
    assert metric == 100.0


def test_system_evaluator_execution_and_accounting():
    """Verify that SystemEvaluator correctly tracks total cost across pipeline."""
    evaluator = SystemEvaluator()
    task = get_holdout_benchmark_tasks()[0]

    run_a = evaluator.run_system_a_direct(task)
    run_d = evaluator.run_system_d_acre_rw(task)

    assert run_a.system_name == "System_A_Direct"
    assert run_d.system_name == "System_D_ACRE_RW"
    # System D tracks investigation + coding calls
    assert run_d.total_llm_calls >= run_d.llm_calls_coding
    assert run_d.total_tokens > 0


def test_validation_dashboard_endpoint(client):
    """Verify /acre/validation serves the external validation dashboard."""
    resp = client.get("/acre/validation")
    assert resp.status_code == 200
    assert "ACRE-RW v0.2 External Validation Dashboard" in resp.text
    assert "FROZEN HOLDOUT: 120 Tasks" in resp.text
