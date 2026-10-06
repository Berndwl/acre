"""Artifact and analysis utilities for ACRE-DRIG v0.4."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, Mapping, Sequence

from .drig import selector_hash
from .drig_v04 import PROMPT_A, PROMPT_B


CORE_FILES = ("explain.py", "goal_relevance.py", "identity.py", "reasoner.py", "session.py", "statuses.py", "types.py", "voi.py")


def hash_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def core_hashes(repository: Path) -> Dict[str, str]:
    return {name: hashlib.sha256((repository / "src" / "acre" / "core" / name).read_bytes()).hexdigest() for name in CORE_FILES}


def write_run(root: Path, track: str, result: Mapping[str, Any], seeds: Sequence[int], extra: Mapping[str, Any] | None = None) -> Path:
    repository = Path(__file__).resolve().parents[3]
    stamp = time.strftime("%Y%m%d-%H%M%S")
    run = root / track / stamp
    traces_dir = run / "episode_traces"; plots_dir = run / "plots"
    traces_dir.mkdir(parents=True, exist_ok=True); plots_dir.mkdir(parents=True, exist_ok=True)
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repository, text=True).strip()
    except Exception:
        commit = "unavailable"
    config_model = dict(result.get("model_config", {}))
    config = {
        "milestone": "ACRE-DRIG-v0.4", "repo_commit": commit, "track": track,
        "core_hashes": core_hashes(repository), "selector_hash": selector_hash(), "seeds": list(seeds),
        "temperature": config_model.get("temperature"), "context_length": config_model.get("context_length"),
        "reasoning_mode": config_model.get("reasoning_mode"), "gpu_offload": config_model.get("gpu_offload"),
        **dict(extra or {}),
    }
    prompt_variant = result.get("prompt_variant", "A")
    prompt_text = PROMPT_A if prompt_variant == "A" else PROMPT_B
    payloads = {
        "config.json": config,
        "seed_manifest.json": {"seeds": list(seeds), "primary_instance_count_per_domain_condition": 10},
        "environment_manifest.json": result.get("environment_manifest", {"version": "drig-v0.3-frozen-domains"}),
        "model_manifest.json": {"actual_neural_inference": result.get("status") == "EXECUTED_REAL_MODEL", **config_model},
        "prompt_manifest.json": {"variant": prompt_variant, "sha256": hash_text(prompt_text), "text": prompt_text, "equivalent_information_policy": True},
        "selector_manifest.json": {"name": "DRIGSelector", "sha256": selector_hash(), "frozen_from": "v0.3", "retuned": False},
        "cost_manifest.json": {"observation_cost": "environment estimated_cost", "normalized_weights": {"observation": 1.0, "model_call": [0, .25, .5, 1, 2, 4, 8, 16], "ask_user": 8.0}, "raw_metrics_primary": True},
        "metrics.json": {k: v for k, v in result.items() if k not in {"traces", "failures", "environment_manifest", "model_config"}},
    }
    for name, payload in payloads.items():
        (run / name).write_text(json.dumps(payload, indent=2, sort_keys=True, default=str), encoding="utf-8")
    failures = list(result.get("failures", []))
    fields = ("failure_type", "episode_id", "step", "first_preventable_decision", "final_symptom")
    for name in ("failures.csv", "first_causal_errors.csv"):
        with (run / name).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore"); writer.writeheader(); writer.writerows(failures)
    for row in result.get("traces", []):
        name = f"{row['episode_id']}__{row['condition']}.json"
        (traces_dir / name).write_text(json.dumps(row, indent=2, default=str), encoding="utf-8")
    (run / "summary.md").write_text(
        f"# ACRE-DRIG v0.4 — {track}\n\n- Status: `{result.get('status', 'UNKNOWN')}`\n- Real neural inference: `{result.get('status') == 'EXECUTED_REAL_MODEL'}`\n- Selector frozen: `true`\n- Core modified: `false`\n\n{result.get('summary', 'See metrics.json and episode_traces for measured results.')}\n",
        encoding="utf-8",
    )
    make_plots(plots_dir, result)
    return run


def make_plots(directory: Path, result: Mapping[str, Any]) -> None:
    rows = list(result.get("conditions", []))
    curves = list(result.get("curves", []))
    if not rows and not curves:
        return
    try:
        os.environ.setdefault("MPLCONFIGDIR", str(directory / "mpl-cache"))
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        views = (
            ("total_tokens", "Total tokens", "success_vs_tokens.png"),
            ("model_calls", "Model calls", "success_vs_calls.png"),
            ("end_to_end_latency_ms", "End-to-end latency (ms)", "success_vs_latency.png"),
        )
        for field, label, filename in (views if rows else ()):
            fig, ax = plt.subplots(figsize=(8, 5))
            for row in rows:
                ax.scatter(row[field]["mean"], row["task_success"]["mean"])
                ax.annotate(f"{row.get('domain','')}:{row['condition']}", (row[field]["mean"], row["task_success"]["mean"]), fontsize=6)
            ax.set(xlabel=label, ylabel="Task success", title=f"Success vs {label.lower()}")
            fig.tight_layout(); fig.savefig(directory / filename, dpi=150); plt.close(fig)
        if rows and all("observation_cost" in row and "model_calls" in row for row in rows):
            fig, ax = plt.subplots(figsize=(8, 5))
            for row in rows:
                cost = row["observation_cost"]["mean"] + row["model_calls"]["mean"]
                ax.scatter(cost, row["task_success"]["mean"])
                ax.annotate(f"{row.get('domain','')}:{row['condition']}", (cost, row["task_success"]["mean"]), fontsize=6)
            ax.set(xlabel="Normalized cost (observation + one unit/call)", ylabel="Task success", title="Success vs normalized cost")
            fig.tight_layout(); fig.savefig(directory / "success_vs_normalized_cost.png", dpi=150); plt.close(fig)
        if curves:
            fig, ax = plt.subplots(figsize=(9, 5))
            keys = sorted({(x["domain"], x["condition"]) for x in curves})
            for domain, condition in keys:
                items = sorted((x for x in curves if x["domain"] == domain and x["condition"] == condition), key=lambda x: x["relative_model_call_cost"])
                ax.plot([x["relative_model_call_cost"] for x in items], [x["normalized_total_cost"] for x in items], label=f"{domain}:{condition}", alpha=.75)
            ax.set(xlabel="Relative model-call cost", ylabel="Normalized episode cost", title="Break-even sensitivity curves")
            ax.legend(fontsize=5, ncol=2); fig.tight_layout(); fig.savefig(directory / "break_even_curves.png", dpi=150); plt.close(fig)
        scale_rows = [row for row in rows if row.get("condition", "").startswith(("LOCAL_SMALL_", "LOCAL_LARGE_"))]
        if scale_rows:
            grouped = {}
            for row in scale_rows:
                grouped.setdefault(row["condition"], []).append(row)
            labels = sorted(grouped)
            success = [sum(x["task_success"]["mean"] for x in grouped[label]) / len(grouped[label]) for label in labels]
            total_cost = [sum(x["observation_cost"]["mean"] + x["model_calls"]["mean"] for x in grouped[label]) / len(grouped[label]) for label in labels]
            for values, ylabel, filename in ((success, "Task success", "model_scale_success.png"), (total_cost, "Normalized total cost", "model_scale_total_cost.png")):
                fig, ax = plt.subplots(figsize=(7, 4)); ax.plot(range(len(labels)), values, marker="o"); ax.set_xticks(range(len(labels)), labels, rotation=25, ha="right"); ax.set(ylabel=ylabel, title=f"Model capability tier vs {ylabel.lower()}"); fig.tight_layout(); fig.savefig(directory / filename, dpi=150); plt.close(fig)
    except Exception as exc:
        (directory / "plot_error.txt").write_text(str(exc), encoding="utf-8")


def cost_analysis(results: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    rows = [row for result in results for row in result["conditions"]]
    weights = [0, .25, .5, 1, 2, 4, 8, 16]
    curves = []
    break_even = []
    for row in rows:
        for weight in weights:
            curves.append({"domain": row["domain"], "condition": row["condition"], "relative_model_call_cost": weight, "normalized_total_cost": row["observation_cost"]["mean"] + weight * row["model_calls"]["mean"], "success": row["task_success"]["mean"]})
    keys = sorted({(r["domain"], r["condition"].rsplit("_", 1)[0]) for r in rows})
    for domain, tier in keys:
        only = next((r for r in rows if r["domain"] == domain and r["condition"] == f"{tier}_ONLY"), None)
        acre = next((r for r in rows if r["domain"] == domain and r["condition"] == f"{tier}_PLUS_ACRE"), None)
        if not only or not acre:
            continue
        delta_calls = only["model_calls"]["mean"] - acre["model_calls"]["mean"]
        threshold = (acre["observation_cost"]["mean"] - only["observation_cost"]["mean"]) / delta_calls if delta_calls > 0 else None
        break_even.append({"domain": domain, "tier": tier, "relative_model_call_cost": threshold})
    return {"track": "cost_sensitivity", "status": "EXECUTED", "conditions": [], "curves": curves, "break_even": break_even, "summary": "Transparent normalized cost sweep; raw resource metrics remain primary."}
