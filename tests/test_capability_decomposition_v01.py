import hashlib
import json
from pathlib import Path

from fastapi import HTTPException

from src.acre.api.capability_routes import BindRequest, ExecuteRequest, PrepareRequest, bind, execute, prepare
from src.acre.capability_lab.benchmark import ROOT
from src.acre.capability_lab.dataset import manifest, tasks
from src.acre.capability_lab.registry import CAPABILITY_REGISTRY


def read(relative: str):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def test_frozen_dataset_has_required_domain_split_and_failure_coverage():
    rows = tasks()
    assert manifest() == {
        "version": "capability-decomposition-dataset-v0.1",
        "tasks": 120,
        "domains": ["browser", "calculator", "calendar", "database", "email", "files", "rag", "search"],
        "split_counts": {"CALIBRATION": 40, "TEST": 64, "HOLDOUT": 16},
        "sha256": "ea43d443204d3fda536d05a0968ca1eeb2fb81d211d24dbc88da18a246a2ae39",
    }
    failures = [row for row in rows if row.failure_injected]
    assert len(failures) == 20
    assert {domain: sum(row.domain == domain for row in failures) for domain in {row.domain for row in failures}} == {
        "browser": 5, "calendar": 5, "email": 5, "files": 5
    }


def test_profiles_use_calibration_only_and_are_frozen_before_test():
    task_by_id = {row.id: row for row in tasks()}
    for name in ("gemma_profile.json", "qwen_profile.json"):
        profile = read(f"calibration/{name}")
        assert profile["frozen_from_split"] == "CALIBRATION"
        assert profile["profile_version"] == "profile-v0.1-frozen"
        assert profile["source_task_ids"]
        assert all(task_by_id[task_id].split == "CALIBRATION" for task_id in profile["source_task_ids"])


def test_real_local_runs_and_required_modes_are_preserved():
    gemma = read("gemma_12b/raw.json")
    qwen = read("qwen_27b/raw.json")
    assert len(gemma) == 120
    assert len(qwen) == 32
    assert {output["provider"] for row in gemma for output in row["outputs"].values()} == {"LM_STUDIO"}
    assert {output["provider"] for row in qwen for output in row["outputs"].values()} == {"LM_STUDIO"}
    assert {"CONTROL_FULL_MODEL", "CONTROL_ARGUMENT_ONLY", "CONTROL_SEMANTIC_ACTION", "CONTROL_MODEL_SELECT"}.issubset(
        {mode for row in gemma for mode in row["outputs"]}
    )


def test_falsifying_results_and_required_verdicts_are_explicit():
    result = read("summary/full_results.json")
    metrics = result["models"]["gemma_12b"]["metrics"]
    assert metrics["DIRECT_WHERE_POSSIBLE"]["success"] > metrics["DYNAMIC_ACRE"]["success"]
    assert metrics["DYNAMIC_ACRE"]["success"] <= metrics["STATIC_DOMAIN_POLICY"]["success"] + 0.02
    assert result["verdicts"] == {
        "decomposition": "CAPABILITY_DECOMPOSITION_PARTIALLY_SUPPORTED",
        "argument_only": "ARGUMENT_ONLY_DOMAIN_DEPENDENT",
        "dynamic_control": "STATIC_CONTROL_EQUALLY_GOOD",
        "model_scaling": "ACRE_HELPS_ALL_TIERS_BUT_SCALE_GAP_REMAINS",
        "tool_control": "ACRE_TOOL_CONTROL_PRIMARILY_ROUTING",
    }


def test_verification_scaling_holdout_and_novel_capability_artifacts():
    result = read("summary/full_results.json")
    assert result["verification"]["verified"]["false_success_rate"] == 0
    assert result["verification"]["without_verification"]["false_success_rate"] == 1
    assert result["toolset_scaling"]["20"]["full_model_success"] == 0
    assert result["toolset_scaling"]["50"]["acre_preselected_success"] > result["toolset_scaling"]["50"]["full_model_success"]
    assert result["novel_capability"]["placement_correct"] is True
    assert result["interface_robustness"]["native_function_schema_valid"] == 0.75
    assert result["interface_robustness"]["native_function_success"] == 0.125


def test_core_hashes_still_match_frozen_manifest():
    frozen = read("readiness/frozen_manifest.json")
    repository = Path(__file__).resolve().parents[1]
    for relative, expected in frozen["acre_core_hashes"].items():
        path = repository / "src" / "acre" / "core" / relative
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected


def test_bind_prepare_execute_contract_does_not_duplicate_selection_logic():
    bound = bind(BindRequest(goal="What is the status of order 1842?", capability_id="db.lookup_order"))
    assert bound == {"capability": "db.lookup_order", "arguments": {"order_id": 1842}, "missing": [], "needs_user": False, "executed": False}
    prepared = prepare(PrepareRequest(goal="What is the status of order 1842?", capabilities=["db.lookup_order", "email.search_messages"], model="unknown-model"))
    assert prepared["capability"] == "db.lookup_order"
    assert prepared["control_mode"] == "CONTROL_DIRECT"
    result = execute(ExecuteRequest(capability_id="db.lookup_order", arguments={"order_id": 1842}))
    assert result["executed"] is True
    assert result["verification"]["verified"] is True


def test_capability_registry_is_provider_neutral_and_rejects_unknown_bind():
    assert all("gemma" not in json.dumps(capability.to_dict()).lower() for capability in CAPABILITY_REGISTRY.list())
    try:
        bind(BindRequest(goal="x", capability_id="missing.capability"))
    except HTTPException as error:
        assert error.status_code == 404
    else:
        raise AssertionError("unknown capability should fail")
