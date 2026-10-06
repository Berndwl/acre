from __future__ import annotations

import inspect
import json
from pathlib import Path

from src.acre.api.discovery_lab_routes import drig_detail, drig_v04_latest
from src.acre.discovery_lab.drig import selector_hash
from src.acre.discovery_lab.drig_v04 import RealModelClient


ROOT = Path("results/drig_v04")


def latest(track: str) -> Path:
    return sorted(x for x in (ROOT / track).iterdir() if x.is_dir())[-1]


def test_v03_selector_hash_remains_frozen():
    manifest = json.loads((ROOT / "frozen_selector_manifest.json").read_text())
    assert selector_hash() == manifest["sha256"] == "8f24ffd53c0753c38924dcb551503d494c59ff892295b1f6a51132a468b4f779"


def test_primary_results_are_actual_neural_inference():
    for track, expected in (("small", "12B"), ("large", "27B")):
        run = latest(track)
        model = json.loads((run / "model_manifest.json").read_text())
        metrics = json.loads((run / "metrics.json").read_text())
        assert model["actual_neural_inference"] is True
        assert model["parameter_class"] == expected
        assert metrics["status"] == "EXECUTED_REAL_MODEL"


def test_real_prompt_does_not_expose_hidden_truth_or_acre_score():
    source = inspect.getsource(RealModelClient.select)
    assert "episode.hidden_truth" not in source
    assert "selected_score" not in source
    assert "oracle" not in source.lower()


def test_real_acre_reduces_calls_and_preserves_success():
    for track in ("small", "large"):
        metrics = json.loads((latest(track) / "metrics.json").read_text())
        only = [x for x in metrics["conditions"] if x["condition"].endswith("_ONLY")]
        acre = [x for x in metrics["conditions"] if x["condition"].endswith("_PLUS_ACRE")]
        assert sum(x["task_success"]["mean"] for x in acre) / len(acre) == 1.0
        assert sum(x["model_calls"]["mean"] for x in acre) < sum(x["model_calls"]["mean"] for x in only)


def test_v04_artifact_contracts():
    required = {"config.json", "seed_manifest.json", "environment_manifest.json", "model_manifest.json", "prompt_manifest.json", "selector_manifest.json", "cost_manifest.json", "metrics.json", "failures.csv", "first_causal_errors.csv", "episode_traces", "plots", "summary.md"}
    for track in ("model_readiness", "small", "medium", "large", "routing", "cost_sensitivity", "held_out_transfer", "prompt_robustness", "remote_optional"):
        assert required <= {x.name for x in latest(track).iterdir()}


def test_real_model_dashboard_and_api():
    response = drig_detail("real-models")
    assert response.status_code == 200
    assert "REAL NEURAL INFERENCE" in response.body.decode()
    payload = drig_v04_latest()
    assert payload["verdict"] == "SUPPORTED"
    assert len(payload["matrix"]) == 4
    assert payload["selector_frozen"] and payload["core_frozen"]

