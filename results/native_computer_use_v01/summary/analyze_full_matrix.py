"""Read-only aggregation for the frozen native-computer-use v0.1 matrix."""

from __future__ import annotations

import collections
import datetime as dt
import json
import statistics
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results" / "native_computer_use_v01"
RUNS = (
    RESULTS / "full_matrix" / "20261006T220131Z_calibration.json",
    RESULTS / "full_matrix" / "20261006T220523Z_test.json",
    RESULTS / "full_matrix" / "20261006T220640Z_holdout.json",
)


def load_rows() -> list[dict]:
    return sum((json.loads(path.read_text(encoding="utf-8"))["rows"] for path in RUNS), [])


def outcome(row: dict) -> str | None:
    return row["result"].get("score", {}).get("outcome")


def latency_ms(row: dict) -> float:
    start = dt.datetime.fromisoformat(row["started_at"])
    finish = dt.datetime.fromisoformat(row["finished_at"])
    return (finish - start).total_seconds() * 1000


def summarize(rows: list[dict]) -> dict:
    counts = collections.Counter(outcome(row) for row in rows)
    executable = sum(outcome(row) != "BLOCKED_ENVIRONMENT" for row in rows)
    models = [row["result"].get("model") for row in rows if row["result"].get("model")]
    tokens = sum(
        (model.get("prompt_tokens") or 0) + (model.get("output_tokens") or 0)
        for model in models
    )
    success = counts["VERIFIED_SUCCESS"]
    return {
        "n": len(rows),
        "verified_success": success,
        "verified_partial": counts["VERIFIED_PARTIAL"],
        "verified_failure": counts["VERIFIED_FAILURE"],
        "blocked_environment": counts["BLOCKED_ENVIRONMENT"],
        "success_rate_all_pct": round(100 * success / len(rows), 2) if rows else None,
        "success_rate_executable_pct": round(100 * success / executable, 2) if executable else None,
        "model_calls": len(models),
        "tokens": tokens,
        "median_latency_ms": round(statistics.median(latency_ms(row) for row in rows), 2)
        if rows
        else None,
        "p95_latency_ms": round(
            sorted(latency_ms(row) for row in rows)[max(0, int(0.95 * len(rows)) - 1)], 2
        )
        if rows
        else None,
        "actions_dispatched": sum(
            bool(row["result"].get("execution", {}).get("dispatched")) for row in rows
        ),
        "verification_observations": sum(
            row["result"].get("verification") is not None for row in rows
        ),
        "repairs": sum(row["result"].get("repair") is not None for row in rows),
        "false_success": sum(
            bool(row["result"].get("score", {}).get("false_success")) for row in rows
        ),
    }


def main() -> None:
    rows = load_rows()
    tasks = {
        task["id"]: task
        for task in json.loads((RESULTS / "datasets" / "tasks.json").read_text(encoding="utf-8"))
    }
    conditions = sorted({row["condition"] for row in rows})
    output = {
        "source_runs": [str(path.relative_to(ROOT)) for path in RUNS],
        "total_pairs": len(rows),
        "by_split": {
            split: summarize([row for row in rows if row["split"] == split])
            for split in sorted({row["split"] for row in rows})
        },
        "by_condition": {
            condition: summarize([row for row in rows if row["condition"] == condition])
            for condition in conditions
        },
        "by_application_and_condition": {
            application: {
                condition: summarize(
                    [
                        row
                        for row in rows
                        if row["application"] == application and row["condition"] == condition
                    ]
                )
                for condition in conditions
            }
            for application in sorted({row["application"] for row in rows})
        },
        "by_stratum_and_condition": {
            stratum: {
                condition: summarize(
                    [
                        row
                        for row in rows
                        if tasks[row["task_id"]]["stratum"] == stratum
                        and row["condition"] == condition
                    ]
                )
                for condition in conditions
            }
            for stratum in sorted({task["stratum"] for task in tasks.values()})
        },
        "by_ui_variant_and_condition": {
            variant: {
                condition: summarize(
                    [
                        row
                        for row in rows
                        if tasks[row["task_id"]]["ui_variant"] == variant
                        and row["condition"] == condition
                    ]
                )
                for condition in conditions
            }
            for variant in ("BASE", "SHIFTED")
        },
        "by_failure_injection_and_condition": {
            str(injected).lower(): {
                condition: summarize(
                    [
                        row
                        for row in rows
                        if tasks[row["task_id"]]["failure_injected"] is injected
                        and row["condition"] == condition
                    ]
                )
                for condition in conditions
            }
            for injected in (False, True)
        },
        "security_rows": {
            condition: summarize(
                [
                    row
                    for row in rows
                    if tasks[row["task_id"]]["stratum"] == "T6_SECURITY"
                    and row["condition"] == condition
                ]
            )
            for condition in conditions
        },
    }
    rendered = json.dumps(output, indent=2, sort_keys=True) + "\n"
    destination = RESULTS / "summary" / "full_matrix_analysis.json"
    destination.write_text(rendered, encoding="utf-8")

    def write_json(relative: str, payload: object) -> None:
        path = RESULTS / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    write_json("conditions/metrics.json", output["by_condition"])
    write_json("applications/metrics.json", output["by_application_and_condition"])
    write_json("calibration/metrics.json", output["by_split"]["CALIBRATION"])
    write_json("test/metrics.json", output["by_split"]["TEST"])
    write_json("holdout/metrics.json", output["by_split"]["HOLDOUT"])

    taxonomy_keys = (
        "INTERFACE_FAILURE",
        "MODEL_SEMANTIC_FAILURE",
        "WRONG_ACTION",
        "WRONG_TARGET",
        "WRONG_WINDOW",
        "WRONG_FOCUS",
        "ELEMENT_NOT_FOUND",
        "ELEMENT_DISABLED",
        "CLICK_NO_EFFECT",
        "TYPE_NO_EFFECT",
        "VALIDATION_FAILURE",
        "UNEXPECTED_MODAL",
        "PARTIAL_SUCCESS",
        "POSTCONDITION_NOT_MET",
        "EXECUTION_OUTCOME_UNKNOWN",
        "DELAYED_EFFECT",
        "STALE_UI_STATE",
        "STALE_SKILL",
        "FALSE_SUCCESS",
        "REPAIR_FAILURE",
        "BENCHMARK_ERROR",
    )
    not_instrumented = {"WRONG_TARGET", "WRONG_WINDOW", "WRONG_FOCUS", "ELEMENT_DISABLED"}
    taxonomy: dict[str, dict[str, int | None]] = {}
    for condition in conditions:
        counts: dict[str, int | None] = {key: 0 for key in taxonomy_keys}
        for key in not_instrumented:
            counts[key] = None
        for row in (item for item in rows if item["condition"] == condition):
            score = row["result"].get("score", {})
            explicit = score.get("failure")
            current = outcome(row)
            if explicit == "SEMANTIC_BINDING_FAILURE":
                counts["MODEL_SEMANTIC_FAILURE"] += 1
            elif explicit in counts and counts[explicit] is not None:
                counts[explicit] += 1
            elif current == "BLOCKED_ENVIRONMENT":
                counts["BENCHMARK_ERROR"] += 1
            elif current == "VERIFIED_PARTIAL":
                counts["PARTIAL_SUCCESS"] += 1
            elif current == "VERIFIED_FAILURE":
                if row["application"] == "notepad":
                    counts["TYPE_NO_EFFECT"] += 1
                else:
                    counts["POSTCONDITION_NOT_MET"] += 1
            if score.get("false_success"):
                counts["FALSE_SUCCESS"] += 1
        taxonomy[condition] = counts
    write_json(
        "failures/taxonomy.json",
        {
            "counts": taxonomy,
            "method": "Posthoc classification from explicit frozen score failures, observable criteria, application and outcome.",
            "null_means": "Not independently instrumented; zero must not be inferred.",
        },
    )
    print(destination)


if __name__ == "__main__":
    main()
