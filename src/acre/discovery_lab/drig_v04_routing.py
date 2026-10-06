"""Routing comparison using measured real-model episode outcomes."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Dict, Mapping

from .drig import ALL_DOMAINS, build_episode, run_episode, selector_hash
from .drig_v04 import RealModelClient, aggregate_real


def _load_rows(run: Path, condition: str) -> Dict[str, Dict[str, Any]]:
    result = {}
    for path in (run / "episode_traces").glob(f"*__{condition}.json"):
        row = json.loads(path.read_text(encoding="utf-8")); result[row["episode_id"]] = row
    return result


def _no_model_row(episode, seed: int) -> Dict[str, Any]:
    base = run_episode(episode, "B5_ACRE_NO_LLM", seed)
    return {"episode_id": base["episode_id"], "domain": base["domain"], "condition": "NO_MODEL", "success": base["success"], "final_decision": base["final_decision"], "correct_decision": base["correct_decision"], "observation_cost": base["information_cost"], "tool_latency": base["latency"], "model_calls": 0, "input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "model_latency_ms": 0.0, "acre_latency_ms": 0.0, "end_to_end_latency_ms": 1000 * base["latency"], "stopping_correct": not base["premature_stop"], "premature_stop": base["premature_stop"], "model_hallucinations": 0, "hallucinations_promoted_to_belief": 0, "hallucinations_blocked_by_acre": 0, "malformed_model_responses": 0, "unnecessary_model_call": 0, "trace": base["trace"], "failures": base["failures"], "tags": base["tags"]}


def run_routing(client: RealModelClient, small_run: Path, large_run: Path, seed: int = 401) -> Dict[str, Any]:
    small_only = _load_rows(small_run, "LOCAL_SMALL_ONLY")
    small_acre = _load_rows(small_run, "LOCAL_SMALL_PLUS_ACRE")
    large_only = _load_rows(large_run, "LOCAL_LARGE_ONLY")
    policies = {name: [] for name in ("AR0_ALWAYS_SMALL", "AR1_ALWAYS_LARGE", "AR2_STATIC_CAPABILITY_ROUTER", "AR3_LLM_SELF_ROUTER", "AR4_ACRE_EPISTEMIC_ROUTER", "AR5_ORACLE_ROUTER")}
    all_failures = []
    for domain in ALL_DOMAINS:
        for index in range(10):
            episode = build_episode(domain, seed, index); eid = episode.episode_id
            no_model = _no_model_row(episode, seed)
            choices = {"small": small_only[eid], "large": large_only[eid], "acre": small_acre[eid], "no_model": no_model}
            assignments = {
                "AR0_ALWAYS_SMALL": choices["small"],
                "AR1_ALWAYS_LARGE": choices["large"],
                "AR2_STATIC_CAPABILITY_ROUTER": choices["large"] if episode.semantic_ambiguity else choices["small"],
                "AR4_ACRE_EPISTEMIC_ROUTER": choices["acre"],
            }
            successful = [row for row in choices.values() if row["success"]]
            assignments["AR5_ORACLE_ROUTER"] = min(successful, key=lambda r: r["observation_cost"] + r["model_calls"] + r["model_latency_ms"] / 1000)
            route_call = client.route(episode)
            resource = route_call.get("parsed", {}).get("selected_resource")
            if resource == "SMALL_MODEL": selected = choices["small"]
            elif resource == "LARGE_MODEL": selected = choices["large"]
            elif resource in {"OBSERVATION", "TOOL", "ASK_USER"}: selected = choices["no_model"]
            elif resource in {"NO_MODEL", "STOP_GATHERING"}:
                selected = choices["no_model"] if episode.no_more_information_needed else {**choices["no_model"], "success": False, "premature_stop": True}
            else: selected = {**choices["no_model"], "success": False, "premature_stop": True}
            selected = copy.deepcopy(selected)
            selected["model_calls"] += 1; selected["input_tokens"] += route_call["input_tokens"]; selected["output_tokens"] += route_call["output_tokens"]; selected["total_tokens"] += route_call["total_tokens"]; selected["model_latency_ms"] += route_call["latency_ms"]; selected["end_to_end_latency_ms"] += route_call["latency_ms"]
            selected["routing_decision"] = {"selected_resource": resource, "call": route_call}
            if not selected["success"]:
                selected["failures"] = list(selected.get("failures", [])) + [{"failure_type": "MODEL_ROUTING_FAILURE", "episode_id": eid, "step": 0, "first_preventable_decision": f"Self-router selected {resource} for the missing capability.", "final_symptom": "Routed controller failed the goal."}]
            assignments["AR3_LLM_SELF_ROUTER"] = selected
            for policy, row in assignments.items():
                item = copy.deepcopy(row); item["condition"] = policy; item["routing_policy"] = policy
                policies[policy].append(item); all_failures.extend(item.get("failures", []))
    conditions = [aggregate_real(policy, rows) for policy, rows in policies.items()]
    traces = [row for rows in policies.values() for row in rows]
    return {"track": "routing", "status": "EXECUTED_REAL_ROUTING", "selector_hash": selector_hash(), "model_config": client.config.__dict__, "prompt_variant": client.prompt_variant, "conditions": conditions, "traces": traces, "failures": all_failures, "environment_manifest": {"version": "drig-v0.3-frozen-domains", "domains": list(ALL_DOMAINS), "instances": 50, "self_router_model": client.config.model_id}}

