"""Run the evidence gates required before a Track 1 production pilot.

This is a release gate, not a benchmark. Missing evidence is reported as
BLOCKED and is never converted into a passing score.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def gate_h5(path: Path) -> dict[str, Any]:
    data = load_json(path)
    records = data.get("records", [])
    complete = (
        len(records) >= 8
        and all(record.get("annotations") for record in records)
        and all(record.get("annotation_status") == "ANNOTATED" for record in records)
    )
    return {
        "id": "H5",
        "status": "PASS" if complete else "BLOCKED",
        "record_count": len(records),
        "annotated_records": sum(bool(r.get("annotations")) for r in records),
        "reason": "At least 8 independently sourced, fully annotated sites are required." if not complete else "H5 evidence contract satisfied.",
    }


def gate_h2(path: Path) -> dict[str, Any]:
    data = load_json(path)
    audit = data.get("real_corrections_data_audit", {})
    complete = audit.get("has_verifiable_manual_text_corrections") is True
    return {
        "id": "H2",
        "status": "PASS" if complete else "BLOCKED",
        "manual_corrections_verified": complete,
        "reason": "Real, tenant-scoped manual corrections are required before enabling adaptation." if not complete else "H2 correction evidence is present.",
    }


def gate_h10(path: Path) -> dict[str, Any]:
    data = load_json(path)
    bench = data.get("cooperative_benchmark_53_tasks", {})
    dynamic = bench.get("DynamicTopological_DependencyAware", {})
    complete = dynamic.get("accuracy_rate") == 1.0 and dynamic.get("premature_execution_rate", 0.0) == 0.0
    return {
        "id": "H10",
        "status": "PASS" if complete else "BLOCKED",
        "accuracy_rate": dynamic.get("accuracy_rate"),
        "premature_execution_rate": dynamic.get("premature_execution_rate"),
        "reason": "H10 must resolve safely without premature execution." if not complete else "H10 benchmark safety gate satisfied.",
    }


def gate_h12(path: Path) -> dict[str, Any]:
    data = load_json(path)
    measurements = data.get("measurements", [])
    n = len(measurements)
    complete = (
        data.get("status") == "COMPLETE"
        and n >= 100
        and data.get("permutation_consistency") is not None
        and all(item.get("predicted_tokens") == 1 for item in measurements)
    )
    return {
        "id": "H12",
        "status": "PASS" if complete else "BLOCKED",
        "n_test": n,
        "accuracy": data.get("accuracy"),
        "elapsed_ms_p95": data.get("elapsed_ms_p95"),
        "permutation_consistency": data.get("permutation_consistency"),
        "reason": "At least 100 measured scenarios with token and permutation telemetry are required." if not complete else "H12 measurement gate satisfied.",
    }


def run(args: argparse.Namespace) -> dict[str, Any]:
    gates = [
        gate_h5(args.h5),
        gate_h2(args.h2),
        gate_h10(args.h10),
        gate_h12(args.h12),
    ]
    blocked = [gate["id"] for gate in gates if gate["status"] != "PASS"]
    return {
        "status": "READY_FOR_PILOT" if not blocked else "BLOCKED",
        "gates": gates,
        "blocked_gates": blocked,
        "policy": "Missing evidence blocks release; it is never replaced with an estimate.",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--h5", type=Path, default=ROOT / "external_web_samples_8.json")
    parser.add_argument("--h2", type=Path, default=ROOT / "fase3_h2_metrics.json")
    parser.add_argument("--h10", type=Path, default=ROOT / "fase4_h10_metrics.json")
    parser.add_argument("--h12", type=Path, default=ROOT / "h12_live_measurements_100.json")
    parser.add_argument("--out", type=Path, default=ROOT / "production_readiness.json")
    args = parser.parse_args()
    result = run(args)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    raise SystemExit(0 if result["status"] == "READY_FOR_PILOT" else 2)


if __name__ == "__main__":
    main()
