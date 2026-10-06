"""Reproducible artifact writer for ACRE-DRIG v0.3."""

from __future__ import annotations

import csv
import hashlib
import importlib.metadata
import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, Mapping

from .drig import prompt_hash, selector_hash


CORE_FILES = ("explain.py", "goal_relevance.py", "identity.py", "reasoner.py", "session.py", "statuses.py", "types.py", "voi.py")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def core_hashes(repository: Path) -> Dict[str, str]:
    return {name: sha256(repository / "src" / "acre" / "core" / name) for name in CORE_FILES}


def _versions() -> Dict[str, str]:
    result = {}
    for package in ("numpy", "matplotlib", "fastapi", "pytest"):
        try:
            result[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            result[package] = "not-installed"
    return result


def write_drig_run(root: Path, track: str, result: Mapping[str, Any], seeds: list[int], cost_config: Mapping[str, Any]) -> Path:
    repository = Path(__file__).resolve().parents[3]
    stamp = time.strftime("%Y%m%d-%H%M%S")
    run = root / track / stamp
    traces_dir = run / "episode_traces"
    plots_dir = run / "plots"
    traces_dir.mkdir(parents=True, exist_ok=True)
    plots_dir.mkdir(parents=True, exist_ok=True)
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repository, text=True).strip()
    except Exception:
        commit = "unavailable"

    models = {
        "providers": [
            {"model_id": "small-semantic-proxy-v1", "provider": "deterministic-local", "parameters": {"semantic_accuracy": .72, "tokens_per_call": 180}},
            {"model_id": "strong-semantic-proxy-v1", "provider": "deterministic-local", "parameters": {"semantic_accuracy": .90, "tokens_per_call": 420}},
        ],
        "prompt_hash": prompt_hash(),
        "claim_boundary": "Controlled deterministic semantic-provider profiles; not a hosted-model capability claim.",
    }
    environment = dict(result.get("environment_manifest", {"track": track, "version": "drig-synthetic-v0.3"}))
    selector = {
        "selector": "DRIGSelector",
        "sha256": selector_hash(),
        "formula": "expected_decision_impact * expected_resolution_power / information_cost",
        "domain_specific_weights": False,
        "frozen_before_held_out": True,
    }
    config = {
        "milestone": "ACRE-DRIG-v0.3", "track": track, "repo_commit": commit,
        "acre_core_hashes": core_hashes(repository), "drig_selector_hash": selector_hash(),
        "environment_version": environment.get("version"), "model_ids": [x["model_id"] for x in models["providers"]],
        "model_parameters": [x["parameters"] for x in models["providers"]], "prompt_hash": prompt_hash(),
        "seeds": seeds, "cost_configuration": dict(cost_config), "library_versions": _versions(),
        "benchmark_instance_ids": environment.get("benchmark_instance_ids", []),
    }
    metrics = {k: v for k, v in result.items() if k not in {"traces", "failures", "environment_manifest"}}
    payloads = {
        "config.json": config,
        "seed_manifest.json": {"seeds": seeds, "count": len(seeds)},
        "environment_manifest.json": environment,
        "model_manifest.json": models,
        "selector_manifest.json": selector,
        "metrics.json": metrics,
    }
    for name, payload in payloads.items():
        (run / name).write_text(json.dumps(payload, indent=2, sort_keys=True, default=str), encoding="utf-8")
    failures = list(result.get("failures", []))
    fields = ("failure_type", "episode_id", "step", "first_preventable_decision", "final_symptom")
    for name in ("failures.csv", "first_causal_errors.csv"):
        with (run / name).open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
            writer.writeheader(); writer.writerows(failures)
    for trace in result.get("traces", []):
        safe = str(trace.get("episode_id", "trace")).replace("/", "_") + "__" + str(trace.get("policy", "policy")) + ".json"
        (traces_dir / safe).write_text(json.dumps(trace, indent=2, default=str), encoding="utf-8")
    summary = result.get("summary") or f"{track} executed with a frozen, domain-neutral DRIG selector. Classification: {result.get('domain_classification', result.get('hypothesis_verdict', 'INCONCLUSIVE'))}."
    (run / "summary.md").write_text(f"# ACRE-DRIG v0.3 — {track}\n\n- Status: `{result.get('status', 'EXECUTED')}`\n- Verdict/classification: `{result.get('hypothesis_verdict', result.get('domain_classification', 'INCONCLUSIVE'))}`\n- Selector SHA-256: `{selector_hash()}`\n- Core modified: `false`\n\n{summary}\n", encoding="utf-8")
    _plots(plots_dir, result)
    return run


def _plots(directory: Path, result: Mapping[str, Any]) -> None:
    conditions = list(result.get("conditions", []))
    if not conditions and result.get("aggregate_conditions"):
        conditions = [{"condition": name, "task_success": {"mean": row["success"]}, "total_information_cost": {"mean": row["information_cost"]}, "llm_calls_per_success": row["llm_calls_per_success"], "latency": {"mean": row["latency"]}} for name, row in result["aggregate_conditions"].items()]
    if not conditions:
        return
    try:
        os.environ.setdefault("MPLCONFIGDIR", str(directory / "mpl-cache"))
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        names = [x["condition"].replace("B", "B\n", 1) for x in conditions]
        success = [x["task_success"]["mean"] for x in conditions]
        dimensions = (
            ("total_information_cost", [x["total_information_cost"]["mean"] for x in conditions], "Information cost", "success_vs_information_cost.png"),
            ("llm_calls", [x["llm_calls_per_success"] for x in conditions], "LLM calls / success", "success_vs_llm_calls.png"),
            ("latency", [x["latency"]["mean"] for x in conditions], "Latency", "success_vs_latency.png"),
        )
        for _, xs, label, filename in dimensions:
            fig, ax = plt.subplots(figsize=(8, 5))
            ax.scatter(xs, success)
            for x, y, name in zip(xs, success, names):
                ax.annotate(name, (x, y), fontsize=7, xytext=(3, 3), textcoords="offset points")
            ax.set(xlabel=label, ylabel="Task success", title=f"Pareto diagnostic: success vs {label.lower()}")
            fig.tight_layout(); fig.savefig(directory / filename, dpi=150); plt.close(fig)
    except Exception as exc:
        (directory / "plot_error.txt").write_text(str(exc), encoding="utf-8")

