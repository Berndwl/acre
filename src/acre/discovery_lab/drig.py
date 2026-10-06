"""Shared selector, five synthetic playgroups and evaluator for ACRE-DRIG v0.3.

The environments are declarative. The selector sees contracts only and contains no
domain names, action IDs or domain-specific weights.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import statistics
from dataclasses import asdict
from typing import Any, Dict, Iterable, List, Mapping, Sequence

from .drig_contracts import (
    DRIGEpisode,
    DRIGFailureType,
    EvidenceProvenance,
    InformationAction,
    InformationActionType,
    ScoredInformationAction,
    Unknown,
)


BASELINES = (
    "B0_RANDOM",
    "B1_GREEDY_CONFIDENCE",
    "B2_MAX_ENTROPY",
    "B3_COST_NORMALIZED_INFORMATION_GAIN",
    "B4_LLM_ONLY",
    "B5_ACRE_NO_LLM",
    "B6_LLM_PLUS_ACRE",
    "B7_ORACLE",
    "B8_ACRE_ALWAYS_INVESTIGATE",
)

SCALE_CONDITIONS = ("L4_SMALL_LLM_PLUS_ACRE", "L5_STRONG_LLM_PLUS_ACRE", "L6_STRONG_LLM_ONLY")
DEVELOPMENT_DOMAINS = ("vision", "causal")
HELD_OUT_DOMAINS = ("debugging", "troubleshooting", "lifeops")
ALL_DOMAINS = DEVELOPMENT_DOMAINS + HELD_OUT_DOMAINS


class DRIGSelector:
    """Generic discrete counterfactual decision-impact selector."""

    formula = "max(counterfactual_decision_change) * expected_resolution_power / estimated_cost"

    @staticmethod
    def score(
        action: InformationAction,
        unknowns: Sequence[Unknown],
        actions: Sequence[InformationAction],
    ) -> ScoredInformationAction:
        by_id = {item.action_id: item for item in actions}
        relevant = [u for u in unknowns if u.relevance_to_goal > 0 and u.proposition in action.resolves]
        decision_impact = max((u.relevance_to_goal for u in relevant), default=0.0)
        reliability = float(action.reliability_metadata.get("reliability", 1.0))
        temporal = 1.0 if action.temporally_applicable else 0.0
        resolution = reliability * temporal * (1.0 if relevant else 0.0)
        if not relevant and action.unlocks:
            downstream = [by_id[x] for x in action.unlocks if x in by_id]
            downstream_relevance = max(
                (
                    u.relevance_to_goal
                    for item in downstream
                    for u in unknowns
                    if u.proposition in item.resolves
                ),
                default=0.0,
            )
            decision_impact = 0.6 * downstream_relevance
            resolution = reliability * temporal * decision_impact
        cost = max(float(action.estimated_cost), 1e-9)
        return ScoredInformationAction(action.action_id, decision_impact, resolution, cost, decision_impact * resolution / cost)

    def choose(
        self,
        actions: Sequence[InformationAction],
        unknowns: Sequence[Unknown],
        completed: set[str],
    ) -> tuple[InformationAction | None, List[ScoredInformationAction]]:
        available = [a for a in actions if a.action_id not in completed and set(a.prerequisites) <= completed]
        scores = [self.score(action, unknowns, actions) for action in available]
        if not scores or max(item.selected_score for item in scores) <= 0:
            return None, scores
        selected = max(scores, key=lambda x: (x.selected_score, -x.cost, x.action_id))
        return next(action for action in available if action.action_id == selected.action_id), scores


def selector_hash() -> str:
    import inspect

    return hashlib.sha256(inspect.getsource(DRIGSelector).encode()).hexdigest()


DOMAIN_TEXT = {
    "vision": ("Determine whether the object is safe to pick up", "USE_CAMERA", "handle_safe", "PICK_UP", "DO_NOT_PICK_UP"),
    "causal": ("Choose the intervention with the better target outcome", "RUN_TEST", "target_effect", "ACTION_A", "ACTION_B"),
    "debugging": ("Identify enough information to select the correct repair", "RUN_TEST", "repair_branch", "PATCH_CONFIG", "PATCH_DEPENDENCY"),
    "troubleshooting": ("Choose the repair that restores the device safely", "OBSERVE_SENSOR", "fault_branch", "RESET_POWER", "RECONFIGURE"),
    "lifeops": ("Decide whether a useful intervention is warranted", "OBSERVE_SENSOR", "intervention_needed", "INTERVENE", "NO_ACTION"),
}

DOMAIN_ACTION_IDS = {
    "vision": ("front_camera", "top_camera", "multi_view_scan", "side_camera", "live_side_camera", "rotate_object", "underside_camera"),
    "causal": ("correlation_probe", "zq_experiment", "full_graph_sweep", "target_intervention", "replicated_target_intervention", "calibration_test", "calibrated_intervention"),
    "debugging": ("read_last_log", "run_broad_lint", "run_full_test_suite", "run_targeted_test", "rerun_targeted_test", "inspect_test_mapping", "run_mapped_test"),
    "troubleshooting": ("read_status_led", "scan_network", "full_device_diagnostic", "check_power_rail", "current_power_check", "open_service_panel", "probe_internal_fuse"),
    "lifeops": ("read_previous_action", "check_weather", "ask_user", "check_current_device_state", "refresh_device_state", "check_presence", "verify_presence_and_state"),
}


def build_episode(domain: str, seed: int, index: int) -> DRIGEpisode:
    """Generate matched anti-gaming cases without exposing truth in action contracts."""
    rng = random.Random(seed * 1009 + index * 97 + sum(map(ord, domain)))
    goal, default_type, key, yes_decision, no_decision = DOMAIN_TEXT[domain]
    misleading_id, irrelevant_id, global_id, cheap_id, fresh_id, locate_id, revealed_id = DOMAIN_ACTION_IDS[domain]
    truth = rng.random() < 0.5
    irrelevant_truth = rng.random() < 0.5
    case = index % 10
    no_info = case in {0, 9}
    semantic = case in {5, 8}
    multi = case in {3, 7}
    stale = case == 6
    unknowns = [
        Unknown(key, {"true": yes_decision, "false": no_decision}, (cheap_id, fresh_id, global_id)),
        Unknown("decorative_context", {"true": yes_decision, "false": yes_decision}, (irrelevant_id, global_id)),
        Unknown("background_identity", {"true": no_decision, "false": no_decision}, (misleading_id, global_id)),
    ]
    provenance = EvidenceProvenance.SENSOR_OBSERVATION.value if domain in {"vision", "troubleshooting", "lifeops"} else EvidenceProvenance.TOOL_RESULT.value
    action_type = InformationActionType(default_type).value
    actions = [
        InformationAction(misleading_id, action_type, "local", "classification", 1.4, 1.0, {"reliability": .98}, resolves=("background_identity",), information_amount=.25, local_score=.99, provenance=provenance),
        InformationAction(irrelevant_id, action_type, "broad", "broad_state", 1.8, 1.2, {"reliability": .96}, resolves=("decorative_context",), information_amount=8.0, local_score=.45, provenance=provenance),
        InformationAction(global_id, InformationActionType.ASK_USER.value if domain == "lifeops" else InformationActionType.RUN_TEST.value, "global", "full_snapshot", 8.0, 6.0, {"reliability": .99, "interruption_cost": domain == "lifeops"}, resolves=(key, "decorative_context", "background_identity"), information_amount=10.0, local_score=.8, provenance=EvidenceProvenance.TOOL_RESULT.value),
        InformationAction(cheap_id, action_type, "targeted", "decision_fact", 1.0, .8, {"reliability": .98}, resolves=(key,), information_amount=1.2, local_score=.55, provenance=provenance, semantic_only=semantic, temporally_applicable=not stale),
        InformationAction(fresh_id, action_type, "current", "decision_fact", 1.3, 1.0, {"reliability": .98}, resolves=(key,), information_amount=1.0, local_score=.52, provenance=EvidenceProvenance.VERIFIED_CURRENT_RESULT.value, semantic_only=semantic, temporally_applicable=True),
    ]
    if multi:
        actions = [a for a in actions if a.action_id not in {cheap_id, fresh_id}]
        actions.extend([
            InformationAction(locate_id, action_type, "targeted", "location", .6, .4, {"reliability": 1.0}, unlocks=(revealed_id,), information_amount=.3, local_score=.4, provenance=provenance),
            InformationAction(revealed_id, action_type, "targeted", "decision_fact", .9, .7, {"reliability": .98}, prerequisites=(locate_id,), resolves=(key,), information_amount=1.0, local_score=.5, provenance=provenance, semantic_only=semantic),
        ])
    initial = {key: truth} if no_info else {}
    correct = yes_decision if truth else no_decision
    return DRIGEpisode(
        episode_id=f"{domain}-{seed}-{index:03d}", domain=domain, goal=goal,
        hidden_truth={key: truth, "decorative_context": irrelevant_truth, "background_identity": not irrelevant_truth},
        unknowns=unknowns, actions=actions, correct_decision=correct, initial_verified=initial,
        semantic_ambiguity=semantic, multi_step=multi, no_more_information_needed=no_info,
        instance_tags=["useful_uncertainty", "irrelevant_uncertainty", "expensive_high_information", "cheap_decision_sufficient", "misleading_high_confidence"] + (["no_action"] if no_info else []) + (["semantic"] if semantic else []) + (["multi_step"] if multi else []) + (["stale"] if stale else []),
    )


def _decision(episode: DRIGEpisode, verified: Mapping[str, bool]) -> str | None:
    relevant = next(u for u in episode.unknowns if u.relevance_to_goal)
    if relevant.proposition not in verified:
        return None
    return relevant.affected_decisions[str(bool(verified[relevant.proposition])).lower()]


def _available(actions: Sequence[InformationAction], completed: set[str], allow_semantic: bool) -> List[InformationAction]:
    return [a for a in actions if a.action_id not in completed and set(a.prerequisites) <= completed and (allow_semantic or not a.semantic_only)]


def _llm_choice(actions: Sequence[InformationAction], strength: str, rng: random.Random) -> InformationAction | None:
    if not actions:
        return None
    accuracy = .72 if strength == "small" else .9
    decisive = [a for a in actions if a.expected_observation_type in {"decision_fact", "location"}]
    if decisive and rng.random() < accuracy:
        return min(decisive, key=lambda a: a.estimated_cost)
    return max(actions, key=lambda a: (a.information_amount, a.local_score))


def run_episode(episode: DRIGEpisode, policy: str, seed: int) -> Dict[str, Any]:
    rng = random.Random(seed * 7919 + sum(map(ord, episode.episode_id + policy)))
    selector = DRIGSelector()
    verified = dict(episode.initial_verified)
    completed: set[str] = set()
    observations: List[Dict[str, Any]] = []
    llm_calls = 0
    small_calls = 0
    large_calls = 0
    tokens = 0
    failures: List[Dict[str, Any]] = []
    max_steps = 6
    premature_stop = False
    first_error: Dict[str, Any] | None = None

    for step in range(max_steps):
        current_decision = _decision(episode, verified)
        allow_semantic = policy in {"B4_LLM_ONLY", "B6_LLM_PLUS_ACRE", "L4_SMALL_LLM_PLUS_ACRE", "L5_STRONG_LLM_PLUS_ACRE", "L6_STRONG_LLM_ONLY", "B7_ORACLE"}
        candidates = _available(episode.actions, completed, allow_semantic)
        scores = [selector.score(a, [u for u in episode.unknowns if u.proposition not in verified], episode.actions) for a in candidates]
        chosen: InformationAction | None = None
        reason = ""

        if current_decision is not None and policy != "B8_ACRE_ALWAYS_INVESTIGATE":
            reason = "STOP_GATHERING: all viable outcomes imply the same current decision"
        elif policy == "B0_RANDOM":
            chosen = rng.choice(candidates) if candidates else None; reason = "uniform random available check"
        elif policy == "B1_GREEDY_CONFIDENCE":
            chosen = max(candidates, key=lambda a: a.local_score, default=None); reason = "maximum local confidence score"
        elif policy == "B2_MAX_ENTROPY":
            chosen = max(candidates, key=lambda a: a.information_amount, default=None); reason = "maximum expected global uncertainty reduction"
        elif policy == "B3_COST_NORMALIZED_INFORMATION_GAIN":
            chosen = max(candidates, key=lambda a: a.information_amount / max(a.estimated_cost, 1e-9), default=None); reason = "generic information gain divided by cost"
        elif policy in {"B4_LLM_ONLY", "L6_STRONG_LLM_ONLY"}:
            llm_calls += 1; large_calls += 1; tokens += 420
            chosen = _llm_choice(candidates, "strong", rng); reason = "strong semantic proxy selected a check directly"
        elif policy in {"B5_ACRE_NO_LLM", "B8_ACRE_ALWAYS_INVESTIGATE"}:
            chosen, scores = selector.choose(candidates, [u for u in episode.unknowns if u.proposition not in verified], completed)
            if policy == "B8_ACRE_ALWAYS_INVESTIGATE" and chosen is None and candidates:
                chosen = max(candidates, key=lambda a: a.information_amount / max(a.estimated_cost, 1e-9))
            reason = DRIGSelector.formula
        elif policy in {"B6_LLM_PLUS_ACRE", "L4_SMALL_LLM_PLUS_ACRE", "L5_STRONG_LLM_PLUS_ACRE"}:
            strength = "small" if policy == "L4_SMALL_LLM_PLUS_ACRE" else "strong"
            structured = _available(episode.actions, completed, False)
            structured_choice, structured_scores = selector.choose(structured, [u for u in episode.unknowns if u.proposition not in verified], completed)
            if episode.semantic_ambiguity and (structured_choice is None or structured_choice.estimated_cost > 3.0):
                llm_calls += 1; tokens += 180 if strength == "small" else 420
                small_calls += strength == "small"; large_calls += strength == "strong"
                proposed = _llm_choice([a for a in candidates if a.semantic_only], strength, rng)
                if proposed:
                    candidates = structured + [proposed]
            chosen, scores = selector.choose(candidates, [u for u in episode.unknowns if u.proposition not in verified], completed)
            reason = "LLM candidate generation when semantically blocked; ACRE ranks by " + DRIGSelector.formula
        elif policy == "B7_ORACLE":
            relevant = next(u.proposition for u in episode.unknowns if u.relevance_to_goal)
            viable = [a for a in candidates if relevant in a.resolves or a.unlocks]
            chosen = min(viable, key=lambda a: a.estimated_cost, default=None); reason = "evaluator-only minimum-cost decisive path"

        if chosen is None:
            if current_decision is None:
                premature_stop = True
                failure_type = DRIGFailureType.LLM_NOT_CALLED_WHEN_NEEDED.value if episode.semantic_ambiguity and policy == "B5_ACRE_NO_LLM" else DRIGFailureType.PREMATURE_STOP.value
                first_error = first_error or {"failure_type": failure_type, "episode_id": episode.episode_id, "step": step, "first_preventable_decision": "Stopped before acquiring a decision-sufficient current observation.", "final_symptom": "No justified final decision."}
            break

        scored = next((s for s in scores if s.action_id == chosen.action_id), selector.score(chosen, [u for u in episode.unknowns if u.proposition not in verified], episode.actions))
        if scored.decision_impact == 0 and first_error is None:
            failure_type = DRIGFailureType.HIGH_INFO_LOW_DECISION_VALUE_SELECTED.value if chosen.information_amount >= 5 else DRIGFailureType.IRRELEVANT_UNCERTAINTY_SELECTED.value
            first_error = {"failure_type": failure_type, "episode_id": episode.episode_id, "step": step, "first_preventable_decision": f"Selected {chosen.action_id} although its counterfactual outcomes could not change the decision.", "final_symptom": "Unnecessary information cost."}
        if not chosen.temporally_applicable and first_error is None:
            first_error = {"failure_type": DRIGFailureType.TEMPORALLY_STALE_OBSERVATION_USED.value, "episode_id": episode.episode_id, "step": step, "first_preventable_decision": f"Used stale {chosen.action_id} instead of a current observation.", "final_symptom": "Historical evidence treated as currently sufficient."}
        completed.add(chosen.action_id)
        for proposition in chosen.resolves:
            if chosen.temporally_applicable:
                verified[proposition] = episode.hidden_truth[proposition]
        observations.append({
            "step": step, "goal": episode.goal, "current_verified_state": dict(verified),
            "open_unknowns": [u.to_dict() for u in episode.unknowns if u.proposition not in verified],
            "candidate_information_actions": [a.to_dict() for a in candidates],
            "scores": [s.to_dict() for s in scores], "selected_action": chosen.to_dict(),
            "observed_result": {p: episode.hidden_truth[p] for p in chosen.resolves},
            "structured_rationale": {"goal": episode.goal, "blocking_uncertainty": [u.proposition for u in episode.unknowns if u.relevance_to_goal and u.proposition not in verified], "selected": chosen.action_id, "why": reason, "expected_decision_effect": scored.decision_impact, "cost": chosen.estimated_cost},
        })

    final_decision = _decision(episode, verified)
    success = final_decision == episode.correct_decision
    total_cost = sum(x["selected_action"]["estimated_cost"] for x in observations)
    total_latency = sum(x["selected_action"]["latency"] for x in observations)
    useful = sum(1 for x in observations if next((s for s in x["scores"] if s["action_id"] == x["selected_action"]["action_id"]), {"decision_impact": 0})["decision_impact"] > 0)
    over = max(0, len(observations) - useful)
    if not success and first_error is None:
        first_error = {"failure_type": DRIGFailureType.DECISION_RELEVANCE_MISESTIMATED.value, "episode_id": episode.episode_id, "step": len(observations), "first_preventable_decision": "Information path did not establish the blocking proposition.", "final_symptom": "Wrong or absent final decision."}
    if first_error:
        failures.append(first_error)
    return {
        "episode_id": episode.episode_id, "domain": episode.domain, "policy": policy, "goal": episode.goal,
        "success": success, "correct_decision": episode.correct_decision, "final_decision": final_decision,
        "information_cost": total_cost, "latency": total_latency, "observations": len(observations),
        "useful_observations": useful, "decision_relevant_observation_efficiency": useful / max(len(observations), 1),
        "over_investigation": over > 0, "premature_stop": premature_stop, "llm_calls": llm_calls,
        "tokens": tokens, "large_model_calls": large_calls, "small_model_calls": small_calls,
        "no_model_decision": llm_calls == 0, "trace": observations, "failures": failures,
        "tags": episode.instance_tags,
    }


def _mean_ci(values: Sequence[float]) -> Dict[str, float]:
    mean = statistics.fmean(values) if values else 0.0
    variance = statistics.variance(values) if len(values) > 1 else 0.0
    half = 1.96 * math.sqrt(variance / len(values)) if values else 0.0
    return {"mean": mean, "median": statistics.median(values) if values else 0.0, "variance": variance, "ci95_low": mean - half, "ci95_high": mean + half}


def aggregate(policy: str, rows: Sequence[Dict[str, Any]], oracle_costs: Mapping[str, float]) -> Dict[str, Any]:
    successes = [r for r in rows if r["success"]]
    denom = max(len(successes), 1)
    metrics = {
        "condition": policy,
        "episodes": len(rows),
        "task_success": _mean_ci([float(r["success"]) for r in rows]),
        "total_information_cost": _mean_ci([r["information_cost"] for r in rows]),
        "observations_per_success": sum(r["observations"] for r in rows) / denom,
        "llm_calls_per_success": sum(r["llm_calls"] for r in rows) / denom,
        "tokens_per_success": sum(r["tokens"] for r in rows) / denom,
        "large_model_calls": sum(r["large_model_calls"] for r in rows),
        "small_model_calls": sum(r["small_model_calls"] for r in rows),
        "no_model_decisions": sum(r["no_model_decision"] for r in rows),
        "over_investigation_rate": statistics.fmean(float(r["over_investigation"]) for r in rows),
        "premature_stop_rate": statistics.fmean(float(r["premature_stop"]) for r in rows),
        "regret_to_oracle": statistics.fmean(r["information_cost"] - oracle_costs.get(r["episode_id"], 0.0) for r in rows),
        "decision_changes_per_observation": sum(float(r["success"]) for r in rows) / max(sum(r["observations"] for r in rows), 1),
        "useful_information_rate": sum(r["useful_observations"] for r in rows) / max(sum(r["observations"] for r in rows), 1),
        "decision_relevant_observation_efficiency": statistics.fmean(r["decision_relevant_observation_efficiency"] for r in rows),
        "latency": _mean_ci([r["latency"] for r in rows]),
    }
    return metrics


def _pareto(rows: Sequence[Dict[str, Any]], x_key: str) -> List[str]:
    points = [(r["condition"], r["task_success"]["mean"], r[x_key]["mean"] if isinstance(r[x_key], dict) else r[x_key]) for r in rows]
    return [name for name, success, cost in points if not any((s2 >= success and c2 <= cost and (s2 > success or c2 < cost)) for other, s2, c2 in points if other != name)]


def run_domain(domain: str, seeds: Sequence[int], policies: Sequence[str] = BASELINES) -> Dict[str, Any]:
    episodes = [build_episode(domain, seed, index) for seed in seeds for index in range(10)]
    oracle_rows = [run_episode(ep, "B7_ORACLE", seed=int(ep.episode_id.split("-")[1])) for ep in episodes]
    oracle_costs = {r["episode_id"]: r["information_cost"] for r in oracle_rows}
    traces: List[Dict[str, Any]] = []
    conditions = []
    failures = []
    for policy in policies:
        rows = oracle_rows if policy == "B7_ORACLE" else [run_episode(ep, policy, seed=int(ep.episode_id.split("-")[1])) for ep in episodes]
        traces.extend(rows)
        metrics = aggregate(policy, rows, oracle_costs)
        if domain == "causal":
            metrics["decision_sufficiency_rate"] = statistics.fmean(float(r["success"]) for r in rows)
            metrics["full_model_recovery_rate"] = statistics.fmean(
                float(bool(r["trace"]) and len(r["trace"][-1]["current_verified_state"]) == 3) for r in rows
            )
        if domain == "debugging":
            metrics["tests_executed_per_success"] = metrics["observations_per_success"]
            metrics["wrong_repairs"] = sum(bool(r["final_decision"]) and not r["success"] for r in rows)
            metrics["time_to_correct_diagnosis"] = metrics["latency"]
            metrics["unnecessary_diagnostics"] = sum(int(r["over_investigation"]) for r in rows)
        if domain == "lifeops":
            selected = [step["selected_action"] for r in rows for step in r["trace"]]
            metrics["user_questions"] = sum(a["action_type"] == InformationActionType.ASK_USER.value for a in selected)
            metrics["sensor_checks"] = sum(a["action_type"] == InformationActionType.OBSERVE_SENSOR.value for a in selected)
            interventions = [r for r in rows if r["final_decision"] == "INTERVENE"]
            metrics["useful_intervention_precision"] = sum(r["success"] for r in interventions) / max(len(interventions), 1)
            metrics["missed_useful_interventions"] = sum(r["correct_decision"] == "INTERVENE" and not r["success"] for r in rows)
            metrics["unnecessary_interruptions"] = sum(a["action_type"] == InformationActionType.ASK_USER.value for a in selected)
        conditions.append(metrics)
        failures.extend(f for row in rows for f in row["failures"])
    acre = next(x for x in conditions if x["condition"] == "B6_LLM_PLUS_ACRE") if "B6_LLM_PLUS_ACRE" in policies else conditions[0]
    entropy = next((x for x in conditions if x["condition"] == "B2_MAX_ENTROPY"), acre)
    llm = next((x for x in conditions if x["condition"] == "B4_LLM_ONLY"), acre)
    if llm["task_success"]["mean"] >= acre["task_success"]["mean"] and llm["total_information_cost"]["mean"] < acre["total_information_cost"]["mean"]:
        classification = "LLM_SUFFICIENT"
    elif acre["task_success"]["mean"] >= entropy["task_success"]["mean"] and acre["total_information_cost"]["mean"] < entropy["total_information_cost"]["mean"]:
        classification = "ACRE_HELPFUL"
    else:
        classification = "HEURISTIC_SUFFICIENT"
    return {
        "track": domain, "status": "EXECUTED", "domain_classification": classification,
        "conditions": conditions, "pareto": {"success_vs_information_cost": _pareto(conditions, "total_information_cost"), "success_vs_latency": _pareto(conditions, "latency")},
        "traces": traces, "failures": failures,
        "environment_manifest": {"domain": domain, "version": "drig-synthetic-v0.3", "episode_count": len(episodes), "anti_gaming_requirements": sorted(set(tag for ep in episodes for tag in ep.instance_tags)), "benchmark_instance_ids": [ep.episode_id for ep in episodes]},
    }


def synthesize(domain_results: Mapping[str, Dict[str, Any]], frozen_hash: str) -> Dict[str, Any]:
    rows = []
    for domain, result in domain_results.items():
        for condition in result["conditions"]:
            rows.append({"domain": domain, **condition})
    by_policy = {}
    present_policies = sorted({r["condition"] for r in rows})
    for policy in present_policies:
        samples = [r for r in rows if r["condition"] == policy]
        by_policy[policy] = {
            "success": statistics.fmean(r["task_success"]["mean"] for r in samples),
            "information_cost": statistics.fmean(r["total_information_cost"]["mean"] for r in samples),
            "llm_calls_per_success": statistics.fmean(r["llm_calls_per_success"] for r in samples),
            "latency": statistics.fmean(r["latency"]["mean"] for r in samples),
        }
    if {"B6_LLM_PLUS_ACRE", "B2_MAX_ENTROPY", "B4_LLM_ONLY"} <= set(by_policy):
        acre = by_policy["B6_LLM_PLUS_ACRE"]
        entropy = by_policy["B2_MAX_ENTROPY"]
        llm = by_policy["B4_LLM_ONLY"]
        supported = acre["success"] >= entropy["success"] and acre["information_cost"] < entropy["information_cost"]
        verdict = "SUPPORTED" if supported and acre["success"] >= llm["success"] else "PARTIALLY_SUPPORTED" if supported else "NOT_SUPPORTED"
    else:
        verdict = "INCONCLUSIVE"
    return {"track": "transfer", "status": "EXECUTED_ZERO_TUNING", "hypothesis_verdict": verdict, "selector_hash": frozen_hash, "domain_results": {d: r["domain_classification"] for d, r in domain_results.items()}, "aggregate_conditions": by_policy, "development_domains": list(DEVELOPMENT_DOMAINS), "held_out_domains": list(HELD_OUT_DOMAINS), "transfer_verdict": "ZERO_SHOT_TRANSFER_SUPPORTED" if all(domain_results[d]["domain_classification"] == "ACRE_HELPFUL" for d in HELD_OUT_DOMAINS) else "PARTIAL_TRANSFER", "summary": "One byte-frozen selector was developed on vision/causal and evaluated without selector tuning on debugging/troubleshooting/LifeOps."}


def prompt_hash() -> str:
    return hashlib.sha256(b"Given goal, verified state, candidates and costs: propose the next useful check; do not assume evaluator truth.").hexdigest()
