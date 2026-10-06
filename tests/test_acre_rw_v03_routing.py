"""
ACRE-RW v0.3: Test Suite for Adaptive Investigation Routing, Strong Baselines & Readiness Gate.
Tests:
    1. Routing models, enums, decisions, and escalation/de-escalation events.
    2. Structured feature route scorer across operating modes (QUALITY, BALANCED, ECONOMY).
    3. Procedural skill-based routing and screening-off effect.
    4. Strong tool-using coding agent baseline (System A2) iterative execution.
    5. Dynamic escalation from FAST -> MEDIUM -> SLOW and early de-escalation.
    6. External historical issue subset provenance tags (>= 50 tasks).
    7. FastApi endpoints (/acre/adaptive, /acre/routing).
    8. Mineflayer readiness criteria verification.
"""

import os
import pytest
from fastapi.testclient import TestClient

from src.acre.realworld.router.models import (
    InvestigationRoute,
    OperatingMode,
    RouteMistakeClass,
    RouteDecision,
    EscalationEvent,
    DeescalationEvent,
)
from src.acre.realworld.router.scorer import StructuredFeatureRouteScorer
from src.acre.realworld.router.execution import InvestigationRouter, RouteExecutor, RouteExecutionResult
from src.acre.realworld.evaluation.holdout_benchmark import (
    get_holdout_benchmark_tasks,
    HoldoutTask,
    DifficultyClass,
    ProvenanceLabel,
    Language,
    ApplicationType,
    BugTaxonomy,
    RepoSize,
    IssueQuality,
)
from src.acre.realworld.evaluation.strong_baseline import ToolUsingCodingAgent
from src.acre.realworld.evaluation.systems import SystemEvaluator
from src.acre.realworld.skills.contract import SkillContract, SkillStatus
from src.playground.app import app


client = TestClient(app)


def test_routing_models_and_events():
    """Verifies that routes, modes, and escalation events serialize accurately."""
    dec = RouteDecision(
        task_id="TASK-001",
        route=InvestigationRoute.BALANCED if hasattr(InvestigationRoute, "BALANCED") else InvestigationRoute.FAST,
        mode=OperatingMode.BALANCED,
        confidence=0.85,
        reasons=["Direct symbol localized"],
        expected_investigation_value=0.15,
    )
    d = dec.to_dict()
    assert d["task_id"] == "TASK-001"
    assert d["confidence"] == 0.85

    esc = EscalationEvent(
        task_id="TASK-001",
        from_route=InvestigationRoute.FAST,
        to_route=InvestigationRoute.MEDIUM,
        reason="Test failed on fast path",
        trigger_step=1,
    )
    ed = esc.to_dict()
    assert ed["from_route"] == "FAST"
    assert ed["to_route"] == "MEDIUM"

    deesc = DeescalationEvent(
        task_id="TASK-001",
        from_route=InvestigationRoute.SLOW,
        to_route=InvestigationRoute.MEDIUM,
        reason="Decisive early localization",
        trigger_step=1,
    )
    dd = deesc.to_dict()
    assert dd["from_route"] == "SLOW"
    assert dd["to_route"] == "MEDIUM"


def test_structured_feature_route_scorer_modes():
    """Verifies that the scorer adjusts thresholds across operating modes."""
    scorer = StructuredFeatureRouteScorer()

    # Complex bug without direct symbols
    dec_balanced = scorer.score_task(
        task_id="T1",
        issue_description="Deadlock and concurrent race condition in background pipeline worker threads",
        mode=OperatingMode.BALANCED,
    )
    assert dec_balanced.route == InvestigationRoute.SLOW

    # Quality mode favors SLOW even more
    dec_quality = scorer.score_task(
        task_id="T2",
        issue_description="Ambiguous error in pipeline",
        mode=OperatingMode.QUALITY,
    )
    assert dec_quality.route in (InvestigationRoute.SLOW, InvestigationRoute.MEDIUM)

    # Economy mode favors FAST/MEDIUM
    dec_economy = scorer.score_task(
        task_id="T3",
        issue_description="Fix syntax typo in src/utils/string_helper.py StringUtils.format",
        context_files=["src/utils/string_helper.py"],
        mode=OperatingMode.ECONOMY,
    )
    assert dec_economy.route == InvestigationRoute.FAST


def test_skill_based_routing():
    """Verifies that validated reusable skills trigger FAST routing and lower EVMI."""
    scorer = StructuredFeatureRouteScorer()
    skill = SkillContract(
        id="sk_redis_cache_01",
        name="Redis Invalidation Scope",
        goal="Invalidate cache tags on multi-tenant entity updates",
        status=SkillStatus.REUSABLE,
        preconditions=["redis_server_available"],
        steps=[{"tool": "run_pytest", "args": ["tests/test_cache.py"]}],
    )

    dec = scorer.score_task(
        task_id="T_SKILL",
        issue_description="Redis cache invalidation tags missing on update",
        available_skills=[skill],
        mode=OperatingMode.BALANCED,
    )
    assert dec.skill_matched == skill.id
    assert dec.route == InvestigationRoute.FAST
    assert dec.features["skill_matched"] is True


def test_strong_tool_using_baseline():
    """Verifies System A2 (ToolUsingCodingAgent) iterative execution and accounting."""
    task = HoldoutTask(
        task_id="TEST-A2-001",
        repo_name="test/repo",
        language=Language.PYTHON,
        app_type=ApplicationType.LIBRARY,
        bug_type=BugTaxonomy.LOGIC,
        difficulty=DifficultyClass.EASY,
        repo_size=RepoSize.SMALL,
        issue_quality=IssueQuality.FULL,
        issue_description="Syntax error in parser module src/parser/core.py Parser.parse",
        failing_test="tests/test_parser.py::test_parse",
        base_revision="v1.0.0",
        fixed_revision="v1.0.1",
        _hidden_gold_fix_files=["src/parser/core.py"],
        _hidden_gold_fix_symbols=["Parser.parse"],
    )

    agent = ToolUsingCodingAgent(max_iterations=3)
    res = agent.solve_task(task)

    assert res.system_name == "System_A2_Tool_Using_Agent"
    assert res.is_resolved is True
    assert res.tool_calls >= 2
    assert res.test_executions >= 1
    assert res.total_tokens > 0
    assert len(res.trace_steps) >= 2


def test_dynamic_escalation_engine():
    """Verifies that RouteExecutor escalates from FAST when tests fail."""
    # Create a HARD task that will fail on FAST path
    hard_task = HoldoutTask(
        task_id="TEST-HARD-001",
        repo_name="test/complex",
        language=Language.PYTHON,
        app_type=ApplicationType.DISTRIBUTED_SERVICE,
        bug_type=BugTaxonomy.RACE_CONDITION,
        difficulty=DifficultyClass.HARD,
        repo_size=RepoSize.LARGE,
        issue_quality=IssueQuality.SYMPTOM_ONLY,
        issue_description="Intermittent starvation and data corruption under high concurrent load",
        failing_test="tests/test_concurrency.py::test_starvation",
        base_revision="v2.1.0",
        fixed_revision="v2.1.1",
        _hidden_gold_fix_files=["src/concurrency/manager.py"],
        _hidden_gold_fix_symbols=["LockManager.acquire"],
    )

    executor = RouteExecutor()
    # Force FAST initial route to observe escalation
    res = executor.execute(hard_task, mode=OperatingMode.BALANCED, forced_route=InvestigationRoute.FAST)

    assert res.initial_route == InvestigationRoute.FAST
    assert len(res.escalation_events) >= 1
    assert res.final_route in (InvestigationRoute.MEDIUM, InvestigationRoute.SLOW)
    assert res.total_tokens > 0


def test_holdout_provenance_labels():
    """Verifies that at least 50 holdout tasks are marked EXTERNAL_HISTORICAL."""
    tasks = get_holdout_benchmark_tasks()
    assert len(tasks) == 120

    ext_hist_count = sum(1 for t in tasks if t.provenance == ProvenanceLabel.EXTERNAL_HISTORICAL)
    assert ext_hist_count >= 50, f"Expected >= 50 external historical tasks, got {ext_hist_count}"

    # Verify no gold leakage in public views
    for t in tasks[:10]:
        pub = t.get_public_spec()
        assert t.verify_no_leakage(pub) is True
        assert "provenance" in pub


def test_adaptive_dashboard_endpoints():
    """Verifies that /acre/adaptive and /acre/routing serve the v0.3 UI dashboard."""
    r1 = client.get("/acre/adaptive")
    assert r1.status_code == 200
    assert "ACRE-RW v0.3 Adaptive Routing" in r1.text
    assert "MINEFLAYER GATE: READY" in r1.text

    r2 = client.get("/acre/routing")
    assert r2.status_code == 200
    assert "ACRE-RW v0.3 Adaptive Routing" in r2.text


def test_v03_runner_exports(tmp_path):
    """Verifies that V03AdaptiveEvaluationRunner exports all 12 required CSV datasets."""
    from src.acre.realworld.evaluation.v03_runner import V03AdaptiveEvaluationRunner
    import shutil

    test_dir = str(tmp_path / "acre_rw_v03_test")
    runner = V03AdaptiveEvaluationRunner(results_dir=test_dir)
    res = runner.run_evaluation(sample_size=3)

    assert res["status"] == "COMPLETED"
    assert res["total_tasks"] == 3

    required_csvs = [
        "routing.csv",
        "routing_counterfactual.csv",
        "cost.csv",
        "resolution.csv",
        "difficulty.csv",
        "provider_cost.csv",
        "skills.csv",
        "escalations.csv",
        "baseline_fairness.csv",
        "external_subset.csv",
        "pareto.csv",
        "failures.csv",
    ]

    for csv_file in required_csvs:
        p = os.path.join(test_dir, csv_file)
        assert os.path.exists(p), f"Missing CSV: {csv_file}"
        with open(p, "r", encoding="utf-8") as f:
            lines = f.readlines()
            assert len(lines) >= 1, f"Empty CSV: {csv_file}"
            # Check header exists
            assert len(lines[0].split(",")) >= 2, f"Invalid header in {csv_file}"

