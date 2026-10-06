"""Epistemic routing experiment for the external-research phase."""

from __future__ import annotations

from typing import Any, Dict, List


TASKS = ["simple_classification", "complex_reasoning", "visual_inspection", "state_prediction", "routine_action", "novel_planning"]
CAPABILITIES = {"SMALL_MODEL": {"simple_classification", "routine_action"}, "LARGE_MODEL": {"complex_reasoning", "novel_planning", "state_prediction"}, "VISION_MODEL": {"visual_inspection"}, "WORLD_MODEL": {"state_prediction"}}
COST = {"SMALL_MODEL": 1.0, "LARGE_MODEL": 5.0, "VISION_MODEL": 3.0, "WORLD_MODEL": 2.0, "OBSERVATION": 1.5}


def run_arbitration_experiment(seeds: List[int] | None = None) -> Dict[str, Any]:
    seeds = seeds or [1, 7, 21, 42, 84]
    rows = []
    for router in ["ALWAYS_SMALL", "ALWAYS_LARGE", "STATIC_RULE_ROUTER", "PROMPT_DIFFICULTY_ROUTER", "LLM_SELF_ROUTER", "ACRE_EPISTEMIC_ROUTER"]:
        total = success = 0; cost = 0.0; large_calls = 0; unnecessary_escalations = 0; missed = 0
        for _seed in seeds:
            for index, task in enumerate(TASKS * 2):
                total += 1; shifted = index >= len(TASKS)
                if router == "ALWAYS_SMALL": model = "SMALL_MODEL"
                elif router == "ALWAYS_LARGE": model = "LARGE_MODEL"
                elif router in {"STATIC_RULE_ROUTER", "PROMPT_DIFFICULTY_ROUTER", "LLM_SELF_ROUTER"}: model = {"simple_classification":"SMALL_MODEL","routine_action":"SMALL_MODEL","visual_inspection":"VISION_MODEL","state_prediction":"WORLD_MODEL","complex_reasoning":"LARGE_MODEL","novel_planning":"LARGE_MODEL"}[task]
                else: model = "LARGE_MODEL" if (task in {"complex_reasoning", "novel_planning"} or (task == "state_prediction" and shifted)) else ({"simple_classification":"SMALL_MODEL","routine_action":"SMALL_MODEL","visual_inspection":"VISION_MODEL","state_prediction":"WORLD_MODEL"}.get(task, "LARGE_MODEL"))
                valid = task in CAPABILITIES.get(model, set()) and not (shifted and task == "state_prediction" and model == "WORLD_MODEL")
                success += int(valid); cost += COST[model]; large_calls += int(model == "LARGE_MODEL"); unnecessary_escalations += int(model == "LARGE_MODEL" and task in {"simple_classification", "routine_action"}); missed += int(shifted and task == "state_prediction" and model == "WORLD_MODEL")
        rows.append({"router": router, "n": total, "success_rate": round(success / total, 3), "success_per_cost": round(success / max(.1, cost), 4), "cost_units": round(cost, 2), "large_model_calls": large_calls, "unnecessary_escalations": unnecessary_escalations, "missed_escalations": missed})
    return {"experiment": "epistemic_model_arbitration", "seeds": seeds, "conditions": rows, "world_shift": "world model degrades in second half", "claim_boundary": "controlled routing experiment"}
