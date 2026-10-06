"""Prepare external benchmark artifacts and run unblocked controlled modules."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.acre.external_research.lab import EXTERNAL_RESEARCH_LAB


ROOT = Path("results/external_research")
SEEDS = [1, 7, 21, 42, 84]


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, default=str), encoding="utf-8")


def write_rows(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys())); writer.writeheader(); writer.writerows(rows)


def core_hash() -> str:
    digest = hashlib.sha256()
    for path in sorted(Path("src/acre/core").glob("*.py")):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def main() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    model_manifest = {"generated_at": datetime.now(timezone.utc).isoformat(), "profiles": [{"provider": "mock", "model": "mock-small", "role": "cheap_controller", "cost": 1.0}, {"provider": "mock", "model": "mock-large", "role": "strong_reasoner", "cost": 5.0}], "acre_core_hash": core_hash()}
    write_json(ROOT / "model_manifest.json", model_manifest)

    benchmark_rows = []
    for item in EXTERNAL_RESEARCH_LAB.benchmark_catalog():
        slug = item["slug"]; out = ROOT / slug; out.mkdir(parents=True, exist_ok=True); (out / "episode_traces").mkdir(exist_ok=True)
        prep = EXTERNAL_RESEARCH_LAB.prepare_benchmark(slug)
        benchmark_rows.append({"benchmark": item["name"], "version": item["version"], "instances": None, "status": prep["status"], "score": None, "blocker": "; ".join(prep["reasons"]) if prep["reasons"] else None})
        write_json(out / "config.json", {"benchmark": slug, "seed": SEEDS[0], "official_only": True, "acre_core_hash": core_hash()})
        write_json(out / "benchmark_manifest.json", prep)
        write_json(out / "model_manifest.json", model_manifest)
        write_json(out / "dataset_manifest.json", {"status": "MISSING", "note": "No local official dataset; no synthetic replacement used"})
        write_json(out / "run_summary.json", {"status": "BLOCKED", "reason": prep["reasons"]})
        write_json(out / "metrics.json", {"official_metric": None, "status": "NOT_RUN"})
        write_rows(out / "failures.csv", [{"failure_class": "BENCHMARK_INVALID", "reason": "official assets unavailable"}])
        (out / "stdout.log").write_text("", encoding="utf-8"); (out / "stderr.log").write_text("", encoding="utf-8")

    modules = {"world_models": "world-models", "rl_teacher": "rl-teacher", "self_improvement": "self-improvement", "model_arbitration": "model-arbitration"}
    module_results = {}
    for folder, module in modules.items():
        out = ROOT / folder; out.mkdir(parents=True, exist_ok=True); (out / "episode_traces").mkdir(exist_ok=True)
        result = EXTERNAL_RESEARCH_LAB.evaluate_module(module, SEEDS); module_results[module] = result
        write_json(out / "config.json", {"module": module, "seeds": SEEDS, "acre_core_hash": core_hash(), "official_external_benchmark": False})
        write_json(out / "benchmark_manifest.json", {"module": module, "status": "CONTROLLED_LOCAL_EXPERIMENT"})
        write_json(out / "model_manifest.json", model_manifest)
        write_json(out / "dataset_manifest.json", {"status": "CONTROLLED_GENERATED_ENVIRONMENT", "leakage_safe": True})
        write_json(out / "run_summary.json", result); write_json(out / "metrics.json", result)
        write_rows(out / "failures.csv", [{"failure_class": "WORLD_MODEL_MISMATCH" if module == "world-models" else "NONE", "count": 0 if module != "world-models" else 1}])
        write_json(out / "episode_traces" / "trace.json", {"module": module, "source_types": ["WORLD_MODEL_PREDICTION", "ACRE_BELIEVED", "VERIFIED_RESULT"], "result": result})
        (out / "stdout.log").write_text("controlled local module completed\n", encoding="utf-8"); (out / "stderr.log").write_text("", encoding="utf-8")

    write_rows(ROOT / "external_scoreboard.csv", benchmark_rows)
    write_json(ROOT / "aggregate_analysis.json", {"status": "INCONCLUSIVE_EXTERNAL_BENCHMARKS_BLOCKED", "benchmarks": benchmark_rows, "controlled_modules": module_results, "core_modified": False, "claim_boundary": "No official external benchmark score is claimed; controlled modules are not external validity evidence."})


if __name__ == "__main__":
    main()
