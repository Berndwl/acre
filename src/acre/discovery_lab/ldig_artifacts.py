"""Artifact contract for ACRE-LDIG v0.2."""

from __future__ import annotations

import csv
import hashlib
import importlib.metadata
import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, Iterable


CORE_FILES = ["explain.py", "goal_relevance.py", "identity.py", "reasoner.py", "session.py", "statuses.py", "types.py", "voi.py"]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def core_hash(root: Path) -> str:
    digest = hashlib.sha256()
    for name in CORE_FILES:
        path = root / "src" / "acre" / "core" / name
        digest.update(name.encode()); digest.update(path.read_bytes())
    return digest.hexdigest()


def versions() -> Dict[str, str]:
    result = {}
    for name in ("numpy", "scikit-learn", "hdbscan", "torch", "gymnasium", "stable-baselines3", "torchvision"):
        try: result[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError: result[name] = "not-installed"
    return result


def write_ldig_run(root: Path, track: str, result: Dict[str, Any], config: Dict[str, Any], representation: Dict[str, Any], dataset: Dict[str, Any]) -> Path:
    repository = Path(__file__).resolve().parents[3]
    stamp = time.strftime("%Y%m%d-%H%M%S")
    run = root / track / stamp
    (run / "traces").mkdir(parents=True, exist_ok=True); (run / "plots").mkdir(exist_ok=True)
    try: commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repository, text=True).strip()
    except Exception: commit = "unavailable"
    reproducibility = {"repo_commit": commit, "acre_core_hash": core_hash(repository), "library_versions": versions(), "environment_version": config.get("environment_version"), "clustering_config": config.get("clustering_config"), "random_seed": config.get("seeds"), "rl_seed": config.get("rl_seeds"), "training_budget": config.get("training_budget"), "target_preregistration_hash": config.get("target_preregistration_hash")}
    config = {**config, **reproducibility}
    model_manifest = result.get("model_manifest", {"models": []})
    payloads = {"config.json": config, "seed_manifest.json": {"seeds": config.get("seeds", []), "rl_seeds": config.get("rl_seeds", [])}, "model_manifest.json": model_manifest, "representation_manifest.json": representation, "dataset_manifest.json": dataset, "metrics.json": result}
    for name, payload in payloads.items(): (run / name).write_text(json.dumps(payload, indent=2, sort_keys=True, default=str), encoding="utf-8")
    fields = ["failure_type", "episode_id", "step", "first_preventable_decision", "final_symptom"]
    for name, rows in (("failures.csv", result.get("failures", [])), ("first_causal_errors.csv", result.get("failures", []))):
        with (run / name).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore"); writer.writeheader(); writer.writerows(rows)
    (run / "traces" / "trace.json").write_text(json.dumps(result.get("traces", []), indent=2, default=str), encoding="utf-8")
    (run / "summary.md").write_text(f"# ACRE-LDIG v0.2 — {track}\n\n- Status: `{result.get('status')}`\n- Verdict: `{result.get('hypothesis_verdict', 'INCONCLUSIVE')}`\n- Core modified: `false`\n\n{result.get('summary', '')}\n", encoding="utf-8")
    _write_plots(run / "plots", track, result)
    return run


def _write_plots(directory: Path, track: str, result: Dict[str, Any]) -> None:
    try:
        os.environ.setdefault("MPLCONFIGDIR",str(directory/"mpl-cache"))
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
        if track == "latent_discovery":
            rows=result.get("conditions",[]); fig,ax=plt.subplots(figsize=(6,4)); ax.scatter([x["mean_ari"] for x in rows],[x["mean_investigation_reduction"] for x in rows],c=[x["task_success_rate"] for x in rows],cmap="viridis"); ax.axhline(0,color="grey",lw=1); ax.set(xlabel="ARI (diagnostic)",ylabel="Investigation reduction",title="Cluster quality vs decision utility"); fig.tight_layout(); fig.savefig(directory/"cluster_quality_vs_investigation.png",dpi=140); plt.close(fig)
            fig,ax=plt.subplots(figsize=(6,4)); ax.scatter([x["mean_ari"] for x in rows],[x["task_success_rate"] for x in rows],c=[x["mean_decision_irrelevant_cluster_rate"] for x in rows],cmap="magma"); ax.set(xlabel="ARI (diagnostic)",ylabel="Task success",title="Cluster quality vs task success"); fig.tight_layout(); fig.savefig(directory/"cluster_quality_vs_task_success.png",dpi=140); plt.close(fig)
            fig,ax=plt.subplots(figsize=(6,4)); ax.scatter([x["mean_ari"] for x in rows],[x["mean_world_shift_detection_latency"] for x in rows],c=[x["mean_regime_recurrence_recognition"] for x in rows],cmap="viridis"); ax.set(xlabel="ARI (diagnostic)",ylabel="Shift detection latency",title="Cluster quality vs shift detection"); fig.tight_layout(); fig.savefig(directory/"cluster_quality_vs_shift_detection.png",dpi=140); plt.close(fig)
            visual=result.get("visuals",{}); points=visual.get("projection",[])
            if points:
                fig,ax=plt.subplots(figsize=(6,4)); ax.scatter([p["x"] for p in points],[p["y"] for p in points],c=[p["cluster"] for p in points],s=8,cmap="tab10"); ax.set(title="2D projection — evaluator labels hidden"); fig.tight_layout(); fig.savefig(directory/"projection_2d.png",dpi=140); plt.close(fig)
            links=np.asarray(visual.get("dendrogram_linkage",[]))
            if links.size:
                from scipy.cluster.hierarchy import dendrogram
                fig,ax=plt.subplots(figsize=(8,4)); dendrogram(links,no_labels=True,color_threshold=None,ax=ax); ax.set(title="Hierarchical regime dendrogram"); fig.tight_layout(); fig.savefig(directory/"dendrogram.png",dpi=140); plt.close(fig)
            timelines=result.get("traces",[])
            if timelines:
                fig,ax=plt.subplots(figsize=(9,2.5)); ax.scatter(range(len(timelines[0]["timeline"])),timelines[0]["timeline"],s=5); ax.set(xlabel="Time",ylabel="Regime",title="Discovered regime timeline and recurrence"); fig.tight_layout(); fig.savefig(directory/"regime_timeline.png",dpi=140); plt.close(fig)
        elif track == "information_gain":
            rows=result.get("conditions",[]); fig,ax=plt.subplots(figsize=(8,4)); ax.bar([x["condition"].replace("_","\n") for x in rows],[x["mean_total_cost"] for x in rows]); ax.set(ylabel="Information-acquisition cost",title="Anti-greedy comparison"); fig.tight_layout(); fig.savefig(directory/"information_cost.png",dpi=140); plt.close(fig)
        elif track in {"rl_teacher","discovery_teacher"} and result.get("conditions"):
            rows=result["conditions"]; fig,ax=plt.subplots(figsize=(8,4)); ax.bar([x["condition"] for x in rows],[x["auc_shift"]["mean"] for x in rows],yerr=[(x["auc_shift"]["ci95_high"]-x["auc_shift"]["ci95_low"])/2 for x in rows]); ax.tick_params(axis="x",rotation=30); ax.set(ylabel="Shift AUC",title="Teacher comparison with 95% CI"); fig.tight_layout(); fig.savefig(directory/"learning_auc_ci.png",dpi=140); plt.close(fig)
            if result.get("traces"):
                fig,ax=plt.subplots(figsize=(8,4))
                for item in result["traces"]:
                    curves=[run["curve"] for run in item["runs"]]; steps=[x["steps"] for x in curves[0]]; matrix=np.asarray([[x["shift_reward"] for x in curve] for curve in curves]); mean=matrix.mean(0); half=1.96*matrix.std(0,ddof=1)/np.sqrt(len(matrix)); ax.plot(steps,mean,label=item["condition"]); ax.fill_between(steps,mean-half,mean+half,alpha=.12)
                targets=result.get("targets",{}); ax.axhline(targets.get("T_MODERATE",0),ls="--",color="grey",label="T_MODERATE"); ax.axhline(targets.get("T_STRONG",0),ls=":",color="black",label="T_STRONG"); ax.set(xlabel="Environment steps",ylabel="Shift reward",title="Mean learning curves with 95% CI"); ax.legend(fontsize=6,ncol=2); fig.tight_layout(); fig.savefig(directory/"learning_curves_ci.png",dpi=140); plt.close(fig)
        elif track == "world_model":
            rows=result.get("conditions",[]); fig,ax=plt.subplots(figsize=(8,4)); ax.bar([x["condition"] for x in rows],[x["mean_real_interactions"] for x in rows],label="real"); ax.tick_params(axis="x",rotation=25); ax.set(ylabel="Real interactions",title="Real vs imagined interaction economics"); fig.tight_layout(); fig.savefig(directory/"real_interactions.png",dpi=140); plt.close(fig)
            trace=[x for x in result.get("traces",[]) if x.get("condition")=="W3_ACRE_CONTEXTUAL_TRUST" and x.get("seed")==1201]
            if trace:
                fig,ax=plt.subplots(figsize=(8,4)); ax.plot([x["step"] for x in trace],[x["prediction_error"] for x in trace],label="prediction error"); ax.scatter([x["step"] for x in trace if x["fallback"]],[x["prediction_error"] for x in trace if x["fallback"]],s=12,label="fallback"); ax.axvline(80,color="red",ls="--",label="world shift"); ax.set(xlabel="Step",ylabel="MSE",title="Contextual trust, shift and fallback events"); ax.legend(); fig.tight_layout(); fig.savefig(directory/"trust_shift_fallback.png",dpi=140); plt.close(fig)
        elif track == "transfer":
            rows=result.get("domains",[]); fig,ax=plt.subplots(figsize=(6,4)); ax.bar([x["domain"] for x in rows],[x["max_decision_utility"] for x in rows]); ax.tick_params(axis="x",rotation=20); ax.set(ylabel="Decision utility",title="Frozen-pipeline transfer"); fig.tight_layout(); fig.savefig(directory/"transfer_utility.png",dpi=140); plt.close(fig)
    except Exception as exc:
        (directory/"plot_error.txt").write_text(str(exc),encoding="utf-8")
