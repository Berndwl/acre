import json
from pathlib import Path

import pytest

from src.acre.native_computer.adapters import ADAPTERS, ApplicationAdapter, resolve_adapter, _safe_path
from src.acre.native_computer.conditions import CONDITION_IMPLEMENTATIONS, ModelOnly, ModelOnlyRepaired, resolve_condition
from src.acre.native_computer.dataset import tasks
from src.acre.native_computer.matrix import OPERATIONALIZATION_ROOT, validate_matrix
from src.acre.native_computer.operationalization import CONDITIONS, SEMANTIC_DATASET_HASH, applicability, execution_specs, integrity
from src.acre.native_computer.scoring import NativeTaskScorer


def test_all_semantic_tasks_resolve_without_changing_hash():
    specs = execution_specs()
    assert len(specs) == 100
    assert {spec.task_id for spec in specs} == {task.id for task in tasks()}
    assert integrity() == {
        "semantic_dataset_hash": SEMANTIC_DATASET_HASH,
        "expected_semantic_dataset_hash": SEMANTIC_DATASET_HASH,
        "semantic_dataset_unchanged": True,
    }
    assert all(spec.expected_effects and spec.success_criteria and spec.verification_sources for spec in specs)


def test_every_task_has_scorer_and_observable_success_contract():
    allowed_sources = {"FIXTURE_STATE_FILE", "WIN32_CONTROL_READBACK", "FILESYSTEM_CONTENT", "FILESYSTEM_PATH_STATE", "WIN32_ACCESSIBILITY_TEXT"}
    for spec in execution_specs():
        assert set(spec.verification_sources) <= allowed_sources
        assert all("source" in effect and "equals" in effect for effect in spec.expected_effects)


def test_all_adapters_and_lifecycle_methods_resolve():
    assert set(ADAPTERS) == {"fixture_primary", "fixture_secondary", "notepad", "explorer", "calculator"}
    for application in ADAPTERS:
        adapter = resolve_adapter(application)
        for method in ("setup", "reset", "observe", "execute", "verify", "cleanup"):
            assert callable(getattr(adapter, method))


def test_six_condition_implementations_are_isolated():
    assert tuple(CONDITION_IMPLEMENTATIONS) == CONDITIONS
    assert ModelOnly.uses_acre_decision is False
    assert ModelOnly.uses_verification is False
    assert ModelOnly.allows_interface_repair is False
    assert ModelOnlyRepaired.allows_interface_repair is True
    assert resolve_condition("ACRE_DECISION").uses_verification is False
    assert resolve_condition("ACRE_VERIFIED").uses_verification is True
    assert resolve_condition("ACRE_HYBRID").uses_repair is True


def test_all_forty_failure_injections_resolve_before_results():
    failures = [spec for spec in execution_specs() if spec.failure_injection]
    assert len(failures) == 40
    assert all(spec.failure_injection["mode"] and spec.failure_injection["expected_verification"] for spec in failures)


def test_applicability_is_frozen_for_all_600_pairs():
    rows = [applicability(spec, condition) for spec in execution_specs() for condition in CONDITIONS]
    assert len(rows) == 600
    assert all(row["status"] in {"APPLICABLE", "NOT_APPLICABLE"} for row in rows)
    assert all(row["reason"] for row in rows)


def test_scorer_rejects_declared_false_success_and_detects_partial():
    spec = execution_specs()[0]
    scorer = NativeTaskScorer()
    failed = scorer.score(spec, {"criteria": {"a": False, "b": False}, "observed": {}, "provenance": "VERIFIED_CURRENT_RESULT"}, declared_success=True)
    assert failed["outcome"] == "VERIFIED_FAILURE"
    assert failed["false_success"] is True
    partial = scorer.score(spec, {"criteria": {"a": True, "b": False}, "observed": {}, "provenance": "VERIFIED_CURRENT_RESULT"})
    assert partial["outcome"] == "VERIFIED_PARTIAL"


def test_reset_cleanup_and_safety_boundary():
    spec = execution_specs()[0]
    adapter = resolve_adapter(spec.application)
    reset = adapter.reset(spec)
    root = Path(reset["root"])
    assert root.exists()
    assert _safe_path(spec.setup["relative_root"]) == root
    assert adapter.cleanup(spec)["cleaned"] is True
    assert not root.exists()
    with pytest.raises(PermissionError):
        _safe_path("../../outside")


def test_readiness_gate_and_artifacts_are_complete():
    report = validate_matrix(write_artifacts=True)
    assert report["status"] == "READY_FOR_FULL_LOCAL_INTERACTIVE_MATRIX"
    assert report["counts"] == {
        "TASK_EXECUTION_SPECS": 100, "TASK_SCORERS": 100, "APPLICATION_ADAPTERS": 5,
        "CONDITIONS_IMPLEMENTED": 6, "FAILURE_MAPPINGS": 40,
        "UNRESOLVED_EXECUTION_SPECS": 0, "APPLICABILITY_ROWS": 600,
    }
    expected = {"execution_specs.json", "condition_matrix.json", "condition_applicability.json", "scorer_manifest.json",
                "application_adapters.json", "failure_mapping.json", "readiness.json", "hashes.json"}
    assert expected == {path.name for path in OPERATIONALIZATION_ROOT.glob("*.json")}
    for path in OPERATIONALIZATION_ROOT.glob("*.json"):
        json.loads(path.read_text(encoding="utf-8"))


def test_validator_does_not_create_empirical_results():
    readiness = json.loads((OPERATIONALIZATION_ROOT / "readiness.json").read_text(encoding="utf-8"))
    assert readiness["full_matrix_executed"] is False
    assert readiness["empirical_results_added"] is False
