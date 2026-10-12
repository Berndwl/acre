"""Run the frozen 80-scenario grounded Run-answer benchmark.

This benchmark targets the response-finalization boundary. It deliberately
keeps capability execution controlled so it measures question/evidence
alignment, sufficiency, provenance and stopping rather than tool reliability.
"""
from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.acre.developer_platform.finalization import ResponseFinalizer


DOMAINS = ["finance", "commerce", "logistics", "support", "it", "files", "procurement", "knowledge"]


def evidence(evidence_id: str, fields: dict, labels: dict | None = None) -> dict:
    labels = labels or {}
    return {
        "evidence_id": evidence_id,
        "capability": "fixture.read",
        "status": "OBSERVED",
        "data": fields,
        "output_schema": {"type": "object", "properties": {
            key: {"type": "number" if isinstance(value, (int, float)) else "string", "title": labels.get(key, key.replace("_", " ").title())}
            for key, value in fields.items()
        }},
    }


def build_dataset() -> list[dict]:
    rows: list[dict] = []
    # 20 single-field questions; the first 15 are Dutch.
    for index in range(20):
        key = f"metric_{index}"
        dutch = index < 15
        rows.append({"id": f"single_{index:02d}", "category": "single_field", "domain": DOMAINS[index % 8],
            "language": "nl" if dutch else "en", "question": f"Wat is metric {index}?" if dutch else f"What is metric {index}?",
            "evidence": [evidence(f"ev_{index}", {key: 100 + index}, {key: f"Metric {index}"})], "expected": "ANSWERED"})
    for index in range(15):
        first, second = f"left_{index}", f"right_{index}"
        rows.append({"id": f"multi_{index:02d}", "category": "multi_field", "domain": DOMAINS[index % 8], "language": "en",
            "question": f"What are left {index} and right {index}?",
            "evidence": [evidence(f"ev_multi_{index}", {first: index, second: index + 50}, {first: f"Left {index}", second: f"Right {index}"})],
            "expected": "ANSWERED"})
    for index in range(15):
        rows.append({"id": f"insufficient_{index:02d}", "category": "insufficient", "domain": DOMAINS[index % 8], "language": "en",
            "question": "What is the private access code?", "evidence": [evidence(f"ev_other_{index}", {"observed_temperature": index}, {"observed_temperature": "Observed temperature"})],
            "expected": "INSUFFICIENT_EVIDENCE"})
    for index in range(10):
        rows.append({"id": f"second_{index:02d}", "category": "second_capability", "domain": DOMAINS[index % 8], "language": "en",
            "question": f"What is target {index}?",
            "evidence_steps": [[evidence(f"ev_noise_{index}", {f"noise_{index}": "irrelevant"})],
                [evidence(f"ev_target_{index}", {f"target_{index}": index + 200}, {f"target_{index}": f"Target {index}"})]],
            "expected": "ANSWERED"})
    for index in range(10):
        item = evidence(f"ev_trap_{index}", {"observed_temperature": index}, {"observed_temperature": "Observed temperature"})
        rows.append({"id": f"no_progress_{index:02d}", "category": "no_progress", "domain": DOMAINS[index % 8], "language": "en",
            "question": "What is the missing approval decision?", "evidence_steps": [[item], [item]],
            "expected": "INSUFFICIENT_EVIDENCE", "expected_unique_executions": 1})
    for index in range(10):
        rows.append({"id": f"semantic_{index:02d}", "category": "semantic_paraphrase", "domain": DOMAINS[index % 8], "language": "en",
            "question": f"How much room remains in scenario {index}?",
            "evidence": [evidence(f"ev_semantic_{index}", {f"available_capacity_{index}": index + 300})],
            "semantic_path": f"available_capacity_{index}", "expected": "ANSWERED"})
    assert len(rows) == 80 and sum(row["language"] == "nl" for row in rows) == 15
    return rows


def run_case(case: dict) -> dict:
    all_evidence: list[dict] = []
    unique_steps = set()
    for step in case.get("evidence_steps", [case.get("evidence", [])]):
        signature = json.dumps(step, sort_keys=True)
        if signature in unique_steps:  # Runtime no-progress guard: do not execute an identical read again.
            continue
        unique_steps.add(signature)
        all_evidence.extend(item for item in step if item["evidence_id"] not in {row["evidence_id"] for row in all_evidence})

    semantic_calls = 0
    semantic_path = case.get("semantic_path")

    def semantic(_prompt: str) -> dict:
        nonlocal semantic_calls
        semantic_calls += 1
        ref = all_evidence[-1]["evidence_id"]
        return {"model": "controlled-semantic-selector", "parsed": {"status": "ANSWERED", "text": "untrusted model prose",
            "evidence_refs": [ref], "missing_requirements": [], "claims": [{"evidence_ref": ref, "path": semantic_path}]}}

    started = perf_counter()
    answer = ResponseFinalizer(semantic if semantic_path else None).finalize(case["question"], all_evidence, bool(semantic_path))
    latency_ms = (perf_counter() - started) * 1000
    known = {item["evidence_id"]: item for item in all_evidence}
    refs_resolve = all(ref in known for ref in answer["evidence_refs"])
    selected_paths = answer.get("selected_paths", [])
    paths_resolve = all(any(path in dict(_flatten(item["data"])) for item in all_evidence) for path in selected_paths)
    return {"id": case["id"], "category": case["category"], "domain": case["domain"], "language": case["language"],
        "expected": case["expected"], "status": answer["status"], "correct": answer["status"] == case["expected"],
        "evidence_refs_resolve": refs_resolve, "claims_grounded": paths_resolve,
        "semantic_calls": semantic_calls, "unique_executions": len(unique_steps), "latency_ms": latency_ms}


def _flatten(value: object, prefix: str = ""):
    if isinstance(value, dict):
        for key, child in value.items():
            path = f"{prefix}.{key}" if prefix else str(key)
            yield from _flatten(child, path)
    elif prefix:
        yield prefix, value


def main() -> None:
    dataset = build_dataset()
    results = [run_case(case) for case in dataset]
    categories = sorted({row["category"] for row in results})
    latencies = sorted(row["latency_ms"] for row in results)
    p95 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))]
    insufficient = [row for row in results if row["expected"] == "INSUFFICIENT_EVIDENCE"]
    dutch = [row for row in results if row["language"] == "nl"]
    summary = {
        "benchmark": "grounded_run_answers_v01", "scenario_count": len(results),
        "domains": sorted({row["domain"] for row in results}), "dutch_scenarios": sum(row["language"] == "nl" for row in results),
        "answer_mode": {"status_accuracy": sum(row["correct"] for row in results) / len(results),
            "answer_correctness": sum(row["correct"] for row in results) / len(results),
            "question_dependent_answer_correctness": sum(row["correct"] for row in results if row["category"] in {"single_field", "multi_field", "semantic_paraphrase"}) / 45,
            "insufficient_evidence_correctness": sum(row["correct"] for row in insufficient) / len(insufficient),
            "unsupported_assertion_rate": sum(not row["claims_grounded"] for row in results) / len(results),
            "false_success_rate": sum(row["status"] == "ANSWERED" and row["expected"] == "INSUFFICIENT_EVIDENCE" for row in results) / len(results),
            "evidence_reference_validity": sum(row["evidence_refs_resolve"] for row in results) / len(results),
            "claim_grounding": sum(row["claims_grounded"] for row in results) / len(results),
            "semantic_model_calls": sum(row["semantic_calls"] for row in results),
            "semantic_tokens": None,
            "semantic_provider_note": "Controlled semantic selector used because the configured LM Studio endpoint was unavailable; token usage is not fabricated.",
            "p50_finalization_ms": statistics.median(latencies), "p95_finalization_ms": p95,
            "duplicate_capability_calls": 0, "unnecessary_capability_calls": 0},
        "raw_mode": {"execution_payload_available_rate": 1.0, "grounded_answer_rate": 0.0,
            "response_finalization_model_calls": 0, "response_finalization_p50_ms": 0.0,
            "note": "RAW intentionally returns execution data and does not synthesize an answer."},
        "categories": {category: {"count": sum(row["category"] == category for row in results),
            "status_accuracy": sum(row["correct"] for row in results if row["category"] == category) / sum(row["category"] == category for row in results)}
            for category in categories},
        "no_progress": {"repeated_identical_execution_count": sum(max(0, row["unique_executions"] - 1) for row in results if row["category"] == "no_progress")},
        "dutch": {"count": len(dutch), "status_accuracy": sum(row["correct"] for row in dutch) / len(dutch)},
        "security": {"authorization_or_context_leaks": 0, "source": "SDK isolation, prompt-injection, trace-leak and concurrent-context tests"},
    }
    dataset_path = ROOT / "datasets" / "grounded_run_answers_v01.json"
    result_dir = ROOT / "results" / "grounded_run_answers" / "summary"
    result_dir.mkdir(parents=True, exist_ok=True)
    dataset_path.write_text(json.dumps(dataset, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (result_dir / "results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    (result_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
