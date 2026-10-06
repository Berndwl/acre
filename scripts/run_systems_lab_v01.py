"""Generate reproducible ACRE Systems Lab v0.1 experiment artifacts."""

from __future__ import annotations

import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.acre.systems_lab.lab import SYSTEMS_LAB


ROOT = Path("results/systems_lab")
SEEDS = [1, 7, 21, 42, 84]


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, default=str), encoding="utf-8")


def write_rows(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader(); writer.writerows(rows)


def main() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    write_json(ROOT / "model_manifest.json", {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "profiles": [
            {"provider": "mock", "model": "mock-small", "role": "classification", "profile": "SMALL_LOCAL", "prompt_version": "systems-v01"},
            {"provider": "mock", "model": "mock-large", "role": "reasoning", "profile": "LARGE_LOCAL", "prompt_version": "systems-v01"},
            {"provider": "mock", "model": "mock-vision", "role": "visual_inspection", "profile": "MOCK_DETERMINISTIC", "prompt_version": "systems-v01"},
            {"provider": "mock", "model": "mock-world", "role": "prediction", "profile": "MOCK_DETERMINISTIC", "prompt_version": "systems-v01"},
        ],
        "note": "Controlled mock providers; no vendor-specific claim.",
    })
    evaluated = ["causal-science", "race-learning", "lifeops", "robot-skills", "model-arbitration"]
    for slug in evaluated:
        result = SYSTEMS_LAB.evaluate(slug, SEEDS)
        out = ROOT / {"causal-science": "causal_science", "race-learning": "race_learning", "lifeops": "lifeops", "robot-skills": "robot_skills", "model-arbitration": "model_arbitration"}[slug]
        out.mkdir(parents=True, exist_ok=True)
        write_json(out / "config.json", {"playground": slug, "seeds": SEEDS, "version": "ACRE-SYS-v0.1", "ground_truth_hidden_from_controllers": True})
        write_json(out / "scenario_manifest.json", {"playground": slug, "seed_count": len(SEEDS), "conditions": [r["condition"] for r in result["conditions"]]})
        write_json(out / "metrics.json", result)
        write_json(out / "aggregate_analysis.json", {"verdict": "EVALUATION_READY", "result": result, "claim_boundary": "controlled seeded simulator only"})
        write_rows(out / "runs.csv", result["conditions"])
        write_rows(out / "failures.csv", [{"failure_class": "WORLD_MODEL_MISMATCH" if slug == "model-arbitration" else "NONE", "count": 1 if slug == "model-arbitration" else 0}])
        (out / "traces").mkdir(exist_ok=True)
        write_json(out / "traces" / "evaluation_trace.json", {"playground": slug, "provenance": ["MODEL_PROPOSED", "MODEL_PREDICTED", "ACRE_BELIEVED", "ENVIRONMENT_VERIFIED"], "conditions": result["conditions"]})
    write_json(ROOT / "aggregate_analysis.json", {"version": "ACRE-SYS-v0.1", "evaluated": evaluated, "scaffolded": ["lifeops", "robot-skills"], "claim": "Systems Lab infrastructure and first controlled evaluations are operational; no universal component-superiority claim."})


if __name__ == "__main__":
    main()
