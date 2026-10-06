"""Create honest aggregate metrics from the isolated v0.2b live artifacts."""

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "benchmarks" / "acre_gdc_v02"


def read_csv(name):
    with (RESULTS / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def as_bool(value):
    return str(value).lower() == "true"


def as_int(value):
    return int(value or 0)


def trace_rows(scenario_id, agent):
    path = RESULTS / f"trace_{scenario_id}_{agent}.jsonl"
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def repair_metrics(rows, goal_achieved):
    invalidated = [
        row for row in rows
        if as_int(row["telemetry"].get("goal_frontier_version", 0)) > 0
    ]
    if not invalidated:
        return {
            "invalidation_step": None,
            "frontier_version_max": 0,
            "repair_recovered": False,
            "actions_to_repair": None,
            "repair_actions": 0,
            "stale_path_actions": 0,
            "repair_locality_rate": None,
            "quantity_revision_events": 0,
        }

    first = invalidated[0]["step"]
    recovered = next(
        (row for row in invalidated if not row["telemetry"].get("path_invalidated", False)),
        None,
    )
    repair_actions = as_int(invalidated[-1]["telemetry"].get("repair_actions", 0))
    stale_actions = as_int(
        invalidated[-1]["telemetry"].get("stale_path_actions_after_invalidation", 0)
    )
    experiment_actions = sum(
        bool(row["telemetry"].get("repair_experiment", False)) for row in invalidated
    )
    revision_events = len(invalidated[-1]["telemetry"].get("quantity_revision_events", []))
    route_recovered = recovered is not None
    return {
        "invalidation_step": first,
        "frontier_version_max": max(
            as_int(row["telemetry"].get("goal_frontier_version", 0)) for row in invalidated
        ),
        # A repair only counts as successful when the route recovered and the
        # episode subsequently reached the goal.  C exits repair mode in places
        # but remains a composition failure, so it must not count as success.
        "repair_recovered": route_recovered and goal_achieved,
        "route_recovered_without_goal": route_recovered and not goal_achieved,
        "actions_to_repair": None if recovered is None else recovered["step"] - first,
        "repair_actions": repair_actions,
        "stale_path_actions": stale_actions,
        "repair_locality_rate": round(experiment_actions / max(repair_actions, 1), 3),
        "quantity_revision_events": revision_events,
    }


def main():
    paired = read_csv("paired_old_vs_gdc.csv")
    episodes = read_csv("episodes.csv")
    gdc_episodes = [row for row in episodes if row["agent"] == "ACRE-GDC"]
    old_episodes = [row for row in episodes if row["agent"] == "ACRE-EPISTEMIC"]

    repair_by_scenario = {}
    for episode in gdc_episodes:
        rows = trace_rows(episode["scenario_id"], "ACRE-GDC")
        repair_by_scenario[episode["scenario_id"]] = repair_metrics(
            rows, as_bool(episode["goal_achieved"])
        )

    repaired_cases = [
        metrics for metrics in repair_by_scenario.values()
        if metrics["invalidation_step"] is not None
    ]
    recovered_cases = [metrics for metrics in repaired_cases if metrics["repair_recovered"]]

    aggregate = {
        "artifact_version": "ACRE-GDC-v0.2b-dynamic-frontier-repair",
        "results_dir": str(RESULTS),
        "live_backend": "Mineflayer -> Minecraft 127.0.0.1:25565",
        "paired_cases": len(paired),
        "old_success_count": sum(as_bool(row["epistemic_success"]) for row in paired),
        "gdc_success_count": sum(as_bool(row["gdc_success"]) for row in paired),
        "old_total_actions": sum(as_int(row["epistemic_steps"]) for row in paired),
        "gdc_total_actions": sum(as_int(row["gdc_steps"]) for row in paired),
        "old_safe_hoarding_rate_mean": round(
            sum(float(row["epistemic_hoarding_rate"]) for row in paired) / max(len(paired), 1), 3
        ),
        "gdc_safe_hoarding_rate_mean": round(
            sum(float(row["gdc_hoarding_rate"]) for row in paired) / max(len(paired), 1), 3
        ),
        "frontier_repair_triggered_cases": len(repaired_cases),
        "frontier_repair_recovered_cases": len(recovered_cases),
        "frontier_repair_success_rate_when_triggered": round(
            len(recovered_cases) / max(len(repaired_cases), 1), 3
        ),
        "frontier_repair_success_rate_all_gdc_cases": round(
            len(recovered_cases) / max(len(gdc_episodes), 1), 3
        ),
        "repair_metrics_by_scenario": repair_by_scenario,
        "episodes": {
            "old": [
                {
                    "scenario_id": row["scenario_id"],
                    "goal_achieved": as_bool(row["goal_achieved"]),
                    "steps": as_int(row["steps_taken"]),
                }
                for row in old_episodes
            ],
            "gdc": [
                {
                    "scenario_id": row["scenario_id"],
                    "goal_achieved": as_bool(row["goal_achieved"]),
                    "steps": as_int(row["steps_taken"]),
                    "frontier_version": as_int(row["goal_frontier_version"]),
                    "repair_actions": as_int(row["repair_actions"]),
                }
                for row in gdc_episodes
            ],
        },
    }
    (RESULTS / "aggregate_analysis.json").write_text(
        json.dumps(aggregate, indent=2, sort_keys=True), encoding="utf-8"
    )
    print(json.dumps(aggregate, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
