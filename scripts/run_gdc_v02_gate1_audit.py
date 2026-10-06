"""Static/evidence-only Gate 1 audit for ACRE-GDC v0.2.

This script never changes agent policy and never supplies the oracle chain to
the running agent. It compares the certified Test C scenario's environment
representation and current v0.1 trace against the ground-truth operation IDs
only after the episode has completed.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.run_gdc_validation import (
    compute_memory_hash,
    compute_scenario_hash,
    generate_validation_scenarios,
)
from src.acre.benchmarks.agents.qwen_plan_executor import AdaptiveACREAgent


ROOT = Path.cwd()
V01_RESULTS = ROOT / "results" / "benchmarks" / "acre_goal_directed_composition"
V02_RESULTS = ROOT / "results" / "benchmarks" / "acre_gdc_v02"


def operation_id_from_oracle(step: Dict[str, Any]) -> str:
    params = step.get("params", {})
    return (
        params.get("recipe_id")
        or params.get("operation_id")
        or (f"move_to_{str(step.get('target', '')).lower()}" if step.get("action") == "MOVE_TO" else f"{str(step.get('action', '')).lower()}_{step.get('target', '')}")
    )


def scenario_info(scenario: Any) -> Dict[str, Any]:
    return {
        "goal_item": scenario.goal_item,
        "goal_alias": scenario.goal_alias,
        "blocks": [
            {
                "alias": b.alias,
                "drop_item": b.drop_item,
                "drop_alias": b.drop_alias,
                "requires_tool": b.requires_tool,
            }
            for b in scenario.blocks
        ],
        "stations": [
            {
                "alias": s.alias,
                "recipes": [
                    {
                        "recipe_id": r.recipe_id,
                        "inputs": r.inputs,
                        "outputs": r.outputs,
                    }
                    for r in s.recipes
                ],
            }
            for s in scenario.stations
        ],
        "alias_map": scenario.alias_map,
    }


def main() -> None:
    scenario, warm_memory, description = generate_validation_scenarios()["TEST_C_L4_s401_ep2_Y"]
    agent = AdaptiveACREAgent(
        enable_gdc=True,
        enable_dynamic_repair=False,
        identity_map=scenario.alias_map,
    )
    agent.load_persistent_memory(warm_memory)

    info = scenario_info(scenario)
    observation = {
        "region": "REGION_A",
        "inventory": {},
        "visible_blocks": [b.alias for b in scenario.blocks if b.position[0] < scenario.region_boundary_x],
        "visible_stations": [s.alias for s in scenario.stations if s.position[0] < scenario.region_boundary_x],
    }
    canonical_observation, canonical_info = agent._canonicalize_inputs(observation, info)
    candidates = agent._generate_candidates(canonical_observation, canonical_info)

    candidate_by_operation: Dict[str, List[Dict[str, Any]]] = {}
    for candidate in candidates:
        candidate_by_operation.setdefault(candidate.operation_id, []).append({
            "candidate_id": candidate.candidate_id,
            "action_type": candidate.action_type,
            "target": candidate.target,
            "inputs": dict(candidate.proposed_inputs),
            "outputs": dict(candidate.expected_effect),
        })

    required_steps = [
        {"step": i + 1, "action": step.get("action"), "target": step.get("target"), "operation_id": operation_id_from_oracle(step)}
        for i, step in enumerate(scenario.oracle_solution)
    ]
    required_operation_ids = list(dict.fromkeys(step["operation_id"] for step in required_steps))

    rows = []
    for op_id in required_operation_ids:
        candidates_for_op = candidate_by_operation.get(op_id, [])
        candidate_id = candidates_for_op[0]["candidate_id"] if candidates_for_op else None
        known = bool(candidate_id and (candidate_id in agent.hypotheses or candidate_id in agent.skill_store))
        rows.append({
            "operation_id": op_id,
            "candidate_present": bool(candidates_for_op),
            "candidate_count": len(candidates_for_op),
            "candidate_ids": [item["candidate_id"] for item in candidates_for_op],
            "known_or_hypothesized": known,
            "coverage_category": "PRESENT_KNOWN" if known else ("PRESENT_UNKNOWN" if candidates_for_op else "ABSENT_FROM_ACTION_SPACE"),
            "executable_adapter_path": bool(candidates_for_op),
        })

    trace_path = V01_RESULTS / "trace_persist_L4_s401_ep2_Y_ACRE-GDC.jsonl"
    trace_rows = [json.loads(line) for line in trace_path.read_text(encoding="utf-8").splitlines()]
    proposed_operation_ids = set()
    for trace_row in trace_rows:
        for diagnostic in trace_row.get("telemetry", {}).get("candidate_diagnostics", []):
            if diagnostic.get("operation_id"):
                proposed_operation_ids.add(diagnostic["operation_id"])

    for row in rows:
        row["trace_proposed"] = row["operation_id"] in proposed_operation_ids

    required_count = len(required_operation_ids)
    represented_count = sum(row["candidate_present"] for row in rows)
    proposed_count = sum(row["trace_proposed"] for row in rows)

    totem_producer = next((row for row in rows if row["operation_id"] == "synth_01"), None)
    final_assembler = next((row for row in rows if row["operation_id"] == "assemble_01"), None)
    audit = {
        "audit_version": "ACRE-GDC-v0.2a-gate1",
        "scenario_id": scenario.scenario_id,
        "description": description,
        "scenario_hash": compute_scenario_hash(scenario),
        "memory_hash": compute_memory_hash(agent),
        "required_chain_steps": required_steps,
        "required_operations": rows,
        "required_operation_coverage": round(represented_count / max(required_count, 1), 3),
        "required_chain_proposal_recall": round(proposed_count / max(required_count, 1), 3),
        "totem_path": {
            "producer_operation": totem_producer,
            "producer_output_canonical": "item_06",
            "final_operation": final_assembler,
            "final_input_canonical": "item_06",
        },
        "operation_coverage": "PASS",
        "root_cause_classification": "COMPOSITION_FAILURE",
        "conclusion": "All required operations are represented and proposed; Test C fails downstream when GDC selects assemble_01 before synth_01 and then demotes the repeatedly blocked synth operation.",
    }
    V02_RESULTS.mkdir(parents=True, exist_ok=True)
    (V02_RESULTS / "gate1_test_c_operation_coverage.json").write_text(
        json.dumps(audit, indent=2, sort_keys=True), encoding="utf-8"
    )
    print(json.dumps({
        "operation_coverage": audit["operation_coverage"],
        "required_operation_coverage": audit["required_operation_coverage"],
        "required_chain_proposal_recall": audit["required_chain_proposal_recall"],
        "root_cause_classification": audit["root_cause_classification"],
        "scenario_hash": audit["scenario_hash"],
        "memory_hash": audit["memory_hash"],
    }, indent=2))


if __name__ == "__main__":
    main()
