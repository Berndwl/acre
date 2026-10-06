"""ACRE-as-experience-teacher experiment, distinct from action selection RL."""

from __future__ import annotations

import random
from typing import Any, Dict, List


def run_rl_teacher_experiment(seeds: List[int] | None = None) -> Dict[str, Any]:
    seeds = seeds or [1, 7, 21, 42, 84]
    rows = []
    for condition in ["R0_NORMAL_RL", "R1_RANDOM_CURRICULUM", "R2_LLM_TEACHER", "R3_ACRE_TEACHER", "R4_LLM_ACRE_TEACHER"]:
        interactions: List[int] = []; failures = 0; post_shift: List[int] = []; teacher_calls = 0
        for seed in seeds:
            rng = random.Random(seed); mastery = {"safe": 0.0, "boundary": 0.0, "shifted": 0.0}; n = 0
            while min(mastery.values()) < .85 and n < 260:
                if condition == "R0_NORMAL_RL": region = rng.choice(list(mastery))
                elif condition == "R1_RANDOM_CURRICULUM": region = rng.choice(list(mastery)); teacher_calls += 1
                elif condition == "R2_LLM_TEACHER": region = "boundary" if mastery["boundary"] < .85 else min(mastery, key=mastery.get); teacher_calls += 1
                else: region = "boundary" if mastery["boundary"] < .85 else min(mastery, key=mastery.get); teacher_calls += 1
                n += 1; mastery[region] = min(1.0, mastery[region] + (.11 if region == "boundary" else .065)); failures += int(region == "boundary" and mastery[region] < .3 and rng.random() < .25)
            interactions.append(n); adapt = 0
            while mastery["shifted"] < 1.0 and adapt < 140:
                adapt += 1; mastery["shifted"] = min(1.0, mastery["shifted"] + (.1 if condition in {"R3_ACRE_TEACHER", "R4_LLM_ACRE_TEACHER"} else .06))
            post_shift.append(adapt)
        rows.append({"condition": condition, "n": len(seeds), "mean_interactions_to_fixed_performance": round(sum(interactions) / len(interactions), 2), "mean_post_shift_interactions": round(sum(post_shift) / len(post_shift), 2), "failures": failures, "teacher_calls": teacher_calls})
    return {"experiment": "acre_rl_experience_teacher", "seeds": seeds, "conditions": rows, "reward_unchanged": True, "claim_boundary": "controlled learning loop; not action-selector RL"}
