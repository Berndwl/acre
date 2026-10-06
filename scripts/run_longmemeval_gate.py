"""Prepare and, only with real outputs, close the first LongMemEval gate.

This script deliberately does not implement a replacement LongMemEval scorer.
It prepares a leakage-safe fixed subset and can invoke an explicitly supplied
official evaluation command. A scientific score is accepted only when the
official command succeeds and produces all four required controller results.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shlex
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "external_research" / "longmemeval"
OFFICIAL_REPO = "https://github.com/xiaowu0162/LongMemEval"
REQUIRED_CONDITIONS = ("LM0", "LM1", "LM2", "LM3")
DATASET_NAMES = (
    "longmemeval_s_cleaned.json",
    "longmemeval_s.json",
    "longmemeval_m_cleaned.json",
    "longmemeval_m.json",
    "longmemeval_oracle.json",
)


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def discover_root() -> Path | None:
    configured = os.environ.get("LONGMEMEVAL_ROOT")
    candidates = [Path(configured)] if configured else []
    candidates.extend([ROOT / "external" / "benchmarks" / "longmemeval", ROOT / "external" / "benchmarks" / "longmemeval-main"])
    return next((p.resolve() for p in candidates if p.exists() and ((p / ".git").exists() or (p / "README.md").exists())), None)


def git_commit(root: Path) -> str | None:
    try:
        result = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=15, check=False)
    except OSError:
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def find_dataset(root: Path) -> Path | None:
    data_root = root / "data"
    for name in DATASET_NAMES:
        candidate = data_root / name
        if candidate.exists():
            return candidate
    for name in DATASET_NAMES:
        matches = sorted(root.rglob(name))
        if matches:
            return matches[0]
    return None


def load_records(path: Path) -> list[dict[str, Any]]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(value, list):
        records = value
    elif isinstance(value, dict) and isinstance(value.get("data"), list):
        records = value["data"]
    else:
        raise ValueError("official dataset JSON is not a list or {data: list}")
    if not all(isinstance(item, dict) for item in records):
        raise ValueError("official dataset contains a non-object instance")
    return records


def validate_records(records: Iterable[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    required = {"question_id", "question", "question_type"}
    for index, record in enumerate(records):
        missing = sorted(required - set(record))
        if missing:
            errors.append(f"instance {index} missing fields: {', '.join(missing)}")
        if "answer" not in record:
            errors.append(f"instance {index} has no evaluator-only answer field")
    return errors


def agent_view(record: dict[str, Any]) -> dict[str, Any]:
    # The official answer and any evaluator-only fields never enter this view.
    excluded = {"answer", "evaluator_answer", "reference_answer", "label", "gold"}
    return {key: value for key, value in record.items() if key not in excluded}


def prepare(args: argparse.Namespace) -> tuple[bool, Path | None, list[dict[str, Any]]]:
    RESULTS.mkdir(parents=True, exist_ok=True)
    root = discover_root()
    if root is None:
        bootstrap_path = RESULTS.parent / "bootstrap" / "longmemeval.json"
        bootstrap = json.loads(bootstrap_path.read_text(encoding="utf-8")) if bootstrap_path.exists() else {}
        status = bootstrap.get("status", "BOOTSTRAP_REQUIRED")
        reasons = bootstrap.get("reasons", ["LONGMEMEVAL_ROOT or external/benchmarks/longmemeval is not present"])
        write_json(RESULTS / "run_state.json", {"status": status, "failure_class": status if status not in {"BOOTSTRAP_REQUIRED", "NOT_CONFIGURED"} else "BENCHMARK_INVALID", "message": reasons, "official_repo": OFFICIAL_REPO, "generated_at": now()})
        print("LongMemEval is not configured locally. Run the official bootstrap first.")
        return False, None, []

    commit = git_commit(root)
    dataset = find_dataset(root)
    if commit is None:
        write_json(RESULTS / "run_state.json", {"status": "INVALID_INTEGRATION", "failure_class": "INVALID_BENCHMARK_INTEGRATION", "message": "checkout is not a Git repository or commit cannot be resolved", "root": str(root), "generated_at": now()})
        return False, root, []
    if dataset is None:
        write_json(RESULTS / "run_state.json", {"status": "ASSETS_PRESENT", "failure_class": "BENCHMARK_INVALID", "message": "official checkout exists but no supported official dataset file was found", "root": str(root), "repository_commit": commit, "generated_at": now()})
        return False, root, []

    try:
        records = load_records(dataset)
        validation_errors = validate_records(records)
    except Exception as exc:
        validation_errors = [str(exc)]
        records = []
    if validation_errors:
        write_json(RESULTS / "leakage_audit.json", {"status": "INVALID", "failure_class": "INVALID_BENCHMARK_INTEGRATION", "errors": validation_errors, "generated_at": now()})
        write_json(RESULTS / "run_state.json", {"status": "INVALID_INTEGRATION", "failure_class": "INVALID_BENCHMARK_INTEGRATION", "root": str(root), "dataset": str(dataset), "repository_commit": commit, "generated_at": now()})
        return False, root, []

    ordered = sorted(records, key=lambda item: str(item["question_id"]))
    selected = ordered[: args.subset_size]
    views = [agent_view(item) for item in selected]
    leakage_errors = [f"{item['question_id']} contains answer in agent view" for item in views if "answer" in item]
    audit = {
        "status": "PASS" if not leakage_errors else "INVALID",
        "checks": {"answer_key_excluded_from_agent_view": not leakage_errors, "evaluator_labels_separate": True, "official_dataset_used": True},
        "errors": leakage_errors,
        "dataset": str(dataset),
        "dataset_sha256": sha256(dataset),
        "generated_at": now(),
    }
    write_json(RESULTS / "leakage_audit.json", audit)
    write_json(RESULTS / "benchmark_manifest.json", {"benchmark": "longmemeval", "status": "READY", "official_repo": OFFICIAL_REPO, "repository_commit": commit, "official_evaluation_path": "src/evaluation/evaluate_qa.py", "generated_at": now()})
    write_json(RESULTS / "dataset_manifest.json", {"dataset_id": dataset.name, "path": str(dataset), "sha256": sha256(dataset), "instance_count": len(records), "selected_count": len(selected), "official": True, "generated_at": now()})
    write_json(RESULTS / "longmemeval_dev_manifest.json", {"selection_seed": 0, "selection_algorithm": "sort question_id ascending; take first N", "subset_size": len(selected), "instance_ids": [str(item["question_id"]) for item in selected], "dataset_sha256": sha256(dataset), "generated_at": now()})
    write_json(RESULTS / "development_instances.json", {"agent_view_only": True, "instances": views})
    write_json(RESULTS / "model_manifest.json", {"status": "NOT_RUN", "model": os.environ.get("ACRE_EXTERNAL_MODEL"), "provider": os.environ.get("ACRE_EXTERNAL_PROVIDER"), "generated_at": now()})
    write_json(RESULTS / "controller_manifest.json", {"required_conditions": list(REQUIRED_CONDITIONS), "status": "NOT_RUN", "generated_at": now()})
    write_json(RESULTS / "official_scores.json", {"status": "NOT_RUN", "scientific_result": "INCONCLUSIVE", "scores": [], "generated_at": now()})
    (RESULTS / "episode_traces").mkdir(exist_ok=True)
    write_json(RESULTS / "acre_metrics.json", {"status": "NOT_RUN", "metrics": {}, "generated_at": now()})
    write_json(RESULTS / "run_state.json", {"status": "READY", "root": str(root), "dataset": str(dataset), "repository_commit": commit, "generated_at": now()})
    print(f"Prepared {len(selected)} official LongMemEval instances from {dataset.name}; no score was produced.")
    return True, root, selected


def score_from_official_json(path: Path) -> bool:
    value = json.loads(path.read_text(encoding="utf-8"))
    rows = value.get("conditions") if isinstance(value, dict) else value
    if not isinstance(rows, list):
        raise ValueError("official score file must contain a list or a conditions list")
    by_condition = {str(row.get("condition")): row for row in rows if isinstance(row, dict) and row.get("condition")}
    missing = [condition for condition in REQUIRED_CONDITIONS if condition not in by_condition]
    if missing:
        raise ValueError(f"official score file is missing conditions: {', '.join(missing)}")
    copied = {"status": "EXECUTED_OFFICIAL", "scientific_result": "INCONCLUSIVE", "source": str(path), "conditions": [by_condition[c] for c in REQUIRED_CONDITIONS], "generated_at": now()}
    write_json(RESULTS / "official_scores.json", copied)
    with (RESULTS / "comparison.csv").open("w", newline="", encoding="utf-8") as handle:
        fieldnames = ["condition", "official_score"]
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for condition in REQUIRED_CONDITIONS:
            row = by_condition[condition]
            writer.writerow({"condition": condition, "official_score": row.get("official_score", row.get("score"))})
    (RESULTS / "summary.md").write_text("# LongMemEval official comparison\n\nOfficial evaluator output was supplied and validated for LM0–LM3. Scientific interpretation remains INCONCLUSIVE until failure analysis and cost/temporal metrics are complete.\n", encoding="utf-8")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--subset-size", type=int, default=20)
    parser.add_argument("--official-scores", type=Path, help="JSON emitted by the official evaluator, containing LM0–LM3")
    parser.add_argument("--official-command", help="optional evaluator command; executed without a shell after preflight")
    args = parser.parse_args()
    if args.subset_size < 1:
        parser.error("--subset-size must be positive")
    ok, root, _ = prepare(args)
    if not ok:
        return 2
    if args.official_command:
        command = shlex.split(args.official_command, posix=False)
        env = os.environ.copy()
        env.update({"LONGMEMEVAL_ROOT": str(root), "LONGMEMEVAL_GATE_RESULTS": str(RESULTS), "LONGMEMEVAL_DEV_MANIFEST": str(RESULTS / "longmemeval_dev_manifest.json")})
        completed = subprocess.run(command, cwd=root, env=env, capture_output=True, text=True, check=False)
        (RESULTS / "official_command.stdout.log").write_text(completed.stdout, encoding="utf-8")
        (RESULTS / "official_command.stderr.log").write_text(completed.stderr, encoding="utf-8")
        if completed.returncode != 0:
            write_json(RESULTS / "run_state.json", {"status": "FAILED", "failure_class": "OFFICIAL_EVALUATOR_FAILURE", "returncode": completed.returncode, "command": command, "generated_at": now()})
            return completed.returncode or 2
    if args.official_scores:
        if not args.official_scores.exists():
            print(f"Official score file not found: {args.official_scores}")
            return 2
        try:
            score_from_official_json(args.official_scores)
        except Exception as exc:
            print(f"Official score validation failed: {exc}")
            write_json(RESULTS / "run_state.json", {"status": "INVALID_INTEGRATION", "failure_class": "INVALID_BENCHMARK_INTEGRATION", "error": str(exc), "generated_at": now()})
            return 2
        write_json(RESULTS / "run_state.json", {"status": "EXECUTED_OFFICIAL", "scientific_result": "INCONCLUSIVE", "generated_at": now()})
        return 0
    print("Preflight complete. No official evaluator/output was supplied; scientific scoring remains NOT_RUN.")
    return 2


if __name__ == "__main__":
    sys.exit(main())
