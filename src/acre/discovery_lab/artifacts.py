"""Reproducible ACRE-DP artifact writer."""

from __future__ import annotations

import csv
import json
import platform
import time
from pathlib import Path
from typing import Any, Dict


def write_run(root: str | Path, playground: str, result: Dict[str, Any], config: Dict[str, Any]) -> Path:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    run = Path(root) / playground.replace("-", "_") / stamp
    (run / "traces").mkdir(parents=True, exist_ok=True); (run / "plots").mkdir(exist_ok=True)
    payloads = {
        "config.json": config,
        "seed.json": {"seeds": config.get("seeds", [])},
        "model_manifest.json": result.get("model_manifest", {"models": [], "note": "No learned model used."}),
        "dataset_manifest.json": result.get("dataset_manifest", {"source": "generated_or_adapter", "evaluator_labels_hidden_during_discovery": True}),
        "metrics.json": result,
    }
    for name, payload in payloads.items():
        (run / name).write_text(json.dumps(payload, indent=2, sort_keys=True, default=str), encoding="utf-8")
    failures = result.get("failures", [])
    with (run / "failures.csv").open("w", newline="", encoding="utf-8") as handle:
        fields = ["failure_type", "episode_id", "step", "first_preventable_decision", "final_symptom"]
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore"); writer.writeheader(); writer.writerows(failures)
    (run / "summary.md").write_text(f"# {playground}\n\n- Status: `{result.get('status')}`\n- Hypothesis verdict: `{result.get('hypothesis_verdict', 'INCONCLUSIVE')}`\n- Core modified: `false`\n\nEnvironment remains authoritative; proposals and clusters are not truth.\n", encoding="utf-8")
    return run
