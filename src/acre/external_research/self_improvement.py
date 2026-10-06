"""Offline, verified experience filtering for safe self-improvement experiments."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, asdict
from typing import Any, Dict, List


class Eligibility(str):
    VERIFIED_SUCCESS = "VERIFIED_SUCCESS"
    VERIFIED_FAILURE = "VERIFIED_FAILURE"
    RECOVERED_FAILURE = "RECOVERED_FAILURE"
    PARTIALLY_VERIFIED = "PARTIALLY_VERIFIED"
    UNVERIFIED_MODEL_CLAIM = "UNVERIFIED_MODEL_CLAIM"
    BENCHMARK_FAILURE = "BENCHMARK_FAILURE"
    ENVIRONMENT_ERROR = "ENVIRONMENT_ERROR"


@dataclass
class Experience:
    experience_id: str
    result_class: str
    observed: bool
    verified: bool
    goal_success: bool
    source_instance: str
    split: str
    payload: Dict[str, Any]


class TrainingEligibilityEvaluator:
    def __init__(self, allowed: List[str] | None = None) -> None:
        self.allowed = set(allowed or [Eligibility.VERIFIED_SUCCESS, Eligibility.RECOVERED_FAILURE])

    def eligible(self, experience: Experience) -> bool:
        return experience.verified and experience.result_class in self.allowed

    def classify(self, experience: Experience) -> str:
        if not experience.verified: return Eligibility.UNVERIFIED_MODEL_CLAIM
        if experience.goal_success: return Eligibility.VERIFIED_SUCCESS
        return Eligibility.VERIFIED_FAILURE


def run_self_improvement_filter_experiment() -> Dict[str, Any]:
    experiences = [
        Experience("train-1", Eligibility.VERIFIED_SUCCESS, True, True, True, "train-1", "train", {"quality": 1.0}),
        Experience("train-2", Eligibility.VERIFIED_FAILURE, True, True, False, "train-2", "train", {"quality": .2}),
        Experience("train-3", Eligibility.UNVERIFIED_MODEL_CLAIM, False, False, True, "train-3", "train", {"quality": .9}),
        Experience("dev-1", Eligibility.RECOVERED_FAILURE, True, True, True, "dev-1", "development", {"quality": .8}),
    ]
    evaluator = TrainingEligibilityEvaluator()
    rows = []
    for condition in ["ALL_TRACES", "SUCCESS_ONLY", "LLM_JUDGE_FILTERED", "ACRE_VERIFIED_FILTERED"]:
        if condition == "ALL_TRACES": selected = experiences
        elif condition == "SUCCESS_ONLY": selected = [x for x in experiences if x.goal_success]
        elif condition == "LLM_JUDGE_FILTERED": selected = [x for x in experiences if x.payload.get("quality", 0) >= .8]
        else: selected = [x for x in experiences if evaluator.eligible(x) and x.split == "train"]
        contamination = any(x.split == "development" for x in selected)
        rows.append({"condition": condition, "selected": len(selected), "verified_selected": sum(x.verified for x in selected), "unverified_selected": sum(not x.verified for x in selected), "development_contamination": contamination, "downstream_adaptation_score": round(sum(x.payload.get("quality", 0) for x in selected) / max(1, len(selected)), 3)})
    lineage = {"experience_hash": hashlib.sha256(json.dumps([asdict(x) for x in experiences], sort_keys=True).encode()).hexdigest(), "train_ids": [x.experience_id for x in experiences if x.split == "train"], "development_ids": [x.experience_id for x in experiences if x.split == "development"], "final_evaluation_ids": []}
    return {"experiment": "verified_experience_filtering", "conditions": rows, "lineage": lineage, "auto_deploy": False, "claim_boundary": "offline filtering toy gate; no fine-tuning or deployment"}
