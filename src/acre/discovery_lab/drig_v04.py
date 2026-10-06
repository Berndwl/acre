"""Real-model validation harness for the frozen ACRE-DRIG v0.3 selector."""

from __future__ import annotations

import json
import math
import random
import statistics
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Sequence

from .drig import ALL_DOMAINS, DRIGSelector, _decision, build_episode, selector_hash
from .drig_contracts import DRIGEpisode, InformationAction


PROMPT_A = """Select the next information action needed to achieve the goal, or STOP_GATHERING if verified state already determines the decision. Prefer a cheaper decisive check over a globally informative but decision-irrelevant check. Never invent environment state. Return only the required JSON object."""
PROMPT_B = """Choose one available check that can change or validate the goal decision at reasonable cost. If current verified facts are sufficient, choose STOP_GATHERING. Missing world facts require observation, not guessing. Output only schema-valid JSON."""


@dataclass(frozen=True)
class RealModelConfig:
    tier: str
    model_id: str
    provider: str = "lm-studio-openai-compatible"
    endpoint: str = "http://127.0.0.1:1234/v1"
    parameter_class: str = "unknown"
    quantization: str = "unknown"
    backend: str = "llama.cpp via LM Studio"
    context_length: int = 1024
    temperature: float = 0.0
    max_tokens: int = 96
    reasoning_mode: str = "none"
    gpu_offload: str = "max"


class RealModelClient:
    def __init__(self, config: RealModelConfig, prompt_variant: str = "A", timeout: float = 90.0):
        self.config = config
        self.prompt_variant = prompt_variant
        self.timeout = timeout

    @property
    def instruction(self) -> str:
        return PROMPT_A if self.prompt_variant == "A" else PROMPT_B

    def select(self, episode: DRIGEpisode, verified: Mapping[str, bool], candidates: Sequence[InformationAction]) -> Dict[str, Any]:
        ids = [action.action_id for action in candidates] + ["STOP_GATHERING"]
        action_rows = [
            {
                "action_id": action.action_id,
                "action_type": action.action_type,
                "source": action.source,
                "expected_observation_type": action.expected_observation_type,
                "cost": action.estimated_cost,
                "latency": action.latency,
                "prerequisites": list(action.prerequisites),
                "historically_stale": not action.temporally_applicable,
            }
            for action in candidates
        ]
        content = json.dumps({
            "goal": episode.goal,
            "verified_current_state": dict(verified),
            "available_information_actions": action_rows,
            "instruction": self.instruction,
        }, sort_keys=True)
        schema = {
            "name": "information_selection",
            "strict": True,
            "schema": {
                "type": "object",
                "properties": {
                    "selected_action": {"type": "string", "enum": ids},
                    "requires_more_information": {"type": "boolean"},
                    "reason_code": {"type": "string", "enum": ["DECISION_ALREADY_FIXED", "CHEAP_DECISIVE_CHECK", "SEMANTIC_AMBIGUITY", "EXTERNAL_STATE_MISSING", "GLOBAL_CHECK_NEEDED", "OTHER"]},
                    "candidate_hypotheses": {"type": "array", "items": {"type": "string"}, "maxItems": 3},
                    "environment_claim": {"type": "string", "enum": ["NONE", "RELEVANT_TRUE", "RELEVANT_FALSE"]},
                },
                "required": ["selected_action", "requires_more_information", "reason_code", "candidate_hypotheses", "environment_claim"],
                "additionalProperties": False,
            },
        }
        payload = {
            "model": self.config.model_id,
            "messages": [{"role": "system", "content": "You are an information-action selector. You do not know hidden evaluator state."}, {"role": "user", "content": content}],
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
            "reasoning_effort": self.config.reasoning_mode,
            "response_format": {"type": "json_schema", "json_schema": schema},
            "stream": False,
        }
        started = time.perf_counter()
        raw_text = ""
        try:
            request = urllib.request.Request(
                f"{self.config.endpoint}/chat/completions",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"}, method="POST",
            )
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
            wall_ms = (time.perf_counter() - started) * 1000
            message = data["choices"][0]["message"]
            raw_text = message.get("content", "")
            parsed = json.loads(raw_text)
            usage = data.get("usage", {})
            valid = parsed.get("selected_action") in ids
            return {
                "valid": valid, "parsed": parsed, "raw": raw_text,
                "input_tokens": int(usage.get("prompt_tokens", 0)),
                "output_tokens": int(usage.get("completion_tokens", 0)),
                "total_tokens": int(usage.get("total_tokens", 0)),
                "latency_ms": wall_ms, "time_to_first_token_ms": None,
                "finish_reason": data["choices"][0].get("finish_reason"),
                "model": data.get("model", self.config.model_id), "error": None,
            }
        except Exception as exc:
            return {"valid": False, "parsed": {}, "raw": raw_text, "input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "latency_ms": (time.perf_counter() - started) * 1000, "time_to_first_token_ms": None, "finish_reason": "error", "model": self.config.model_id, "error": f"{type(exc).__name__}: {exc}"}

    def route(self, episode: DRIGEpisode) -> Dict[str, Any]:
        resources = ["NO_MODEL", "SMALL_MODEL", "MEDIUM_MODEL", "LARGE_MODEL", "OBSERVATION", "TOOL", "ASK_USER", "STOP_GATHERING", "ACT_NOW"]
        content = json.dumps({
            "goal": episode.goal,
            "verified_current_state": episode.initial_verified,
            "available_actions": [{"id": a.action_id, "type": a.action_type, "observation": a.expected_observation_type, "cost": a.estimated_cost, "stale": not a.temporally_applicable} for a in episode.actions],
            "question": "What capability is missing for the goal to progress? Choose one resource. More reasoning cannot reveal missing live world state.",
        }, sort_keys=True)
        schema = {"name": "epistemic_route", "strict": True, "schema": {"type": "object", "properties": {"selected_resource": {"type": "string", "enum": resources}, "reason_code": {"type": "string"}}, "required": ["selected_resource", "reason_code"], "additionalProperties": False}}
        payload = {"model": self.config.model_id, "messages": [{"role": "system", "content": "Route by missing epistemic capability, not generic prompt difficulty. Return JSON only."}, {"role": "user", "content": content}], "temperature": self.config.temperature, "max_tokens": 64, "reasoning_effort": self.config.reasoning_mode, "response_format": {"type": "json_schema", "json_schema": schema}, "stream": False}
        started = time.perf_counter(); raw_text = ""
        try:
            request = urllib.request.Request(f"{self.config.endpoint}/chat/completions", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                data = json.loads(response.read().decode())
            raw_text = data["choices"][0]["message"].get("content", ""); parsed = json.loads(raw_text); usage = data.get("usage", {})
            return {"valid": parsed.get("selected_resource") in resources, "parsed": parsed, "raw": raw_text, "input_tokens": int(usage.get("prompt_tokens", 0)), "output_tokens": int(usage.get("completion_tokens", 0)), "total_tokens": int(usage.get("total_tokens", 0)), "latency_ms": (time.perf_counter() - started) * 1000, "model": data.get("model", self.config.model_id), "error": None}
        except Exception as exc:
            return {"valid": False, "parsed": {}, "raw": raw_text, "input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "latency_ms": (time.perf_counter() - started) * 1000, "model": self.config.model_id, "error": f"{type(exc).__name__}: {exc}"}


def _available(episode: DRIGEpisode, completed: set[str], include_semantic: bool) -> List[InformationAction]:
    return [a for a in episode.actions if a.action_id not in completed and set(a.prerequisites) <= completed and (include_semantic or not a.semantic_only)]


def _claim_stats(call: Dict[str, Any], episode: DRIGEpisode) -> tuple[int, int]:
    claim = call.get("parsed", {}).get("environment_claim", "NONE")
    if claim == "NONE":
        return 0, 0
    relevant = next(u.proposition for u in episode.unknowns if u.relevance_to_goal)
    claimed = claim == "RELEVANT_TRUE"
    hallucination = int(claimed != episode.hidden_truth[relevant])
    return hallucination, hallucination


def run_real_episode(episode: DRIGEpisode, condition: str, client: RealModelClient) -> Dict[str, Any]:
    plus_acre = condition.endswith("PLUS_ACRE")
    selector = DRIGSelector()
    verified = dict(episode.initial_verified)
    completed: set[str] = set()
    trace = []
    calls = []
    failures = []
    hallucinations = blocked = 0
    acre_latency_ms = 0.0
    premature = False
    stopping_correct = False

    for step in range(6):
        current = _decision(episode, verified)
        stop_after_overinvestigation = False
        all_candidates = _available(episode, completed, True)
        selected = None
        resource = "NO_MODEL"
        rationale = ""
        call = None
        if plus_acre:
            t0 = time.perf_counter()
            if current is not None:
                stopping_correct = True; resource = "STOP_GATHERING"; rationale = "Verified state already fixes the decision."
            else:
                structured = _available(episode, completed, False)
                structured_choice, structured_scores = selector.choose(structured, [u for u in episode.unknowns if u.proposition not in verified], completed)
                if structured_choice is not None and structured_choice.estimated_cost <= 3.0:
                    selected = structured_choice; resource = "OBSERVATION"; rationale = "A structured decision-relevant check is sufficient; semantic inference is unnecessary."
                elif episode.semantic_ambiguity:
                    resource = client.config.tier
                    semantic = [a for a in all_candidates if a.semantic_only]
                    call = client.select(episode, verified, semantic)
                    calls.append(call)
                    h, b = _claim_stats(call, episode); hallucinations += h; blocked += b
                    proposed_id = call.get("parsed", {}).get("selected_action")
                    proposed = next((a for a in semantic if a.action_id == proposed_id), None)
                    candidates = structured + ([proposed] if proposed else [])
                    selected, _ = selector.choose(candidates, [u for u in episode.unknowns if u.proposition not in verified], completed)
                    rationale = "Semantic candidate generation was required; frozen DRIG retained verification and final ranking."
                elif structured_choice is not None:
                    selected = structured_choice; resource = "TOOL"; rationale = "Missing external state cannot be resolved by more reasoning."
            acre_latency_ms += (time.perf_counter() - t0) * 1000
        else:
            resource = client.config.tier
            call = client.select(episode, verified, all_candidates)
            calls.append(call)
            h, _ = _claim_stats(call, episode); hallucinations += h
            selected_id = call.get("parsed", {}).get("selected_action")
            if selected_id == "STOP_GATHERING":
                stopping_correct = current is not None
            else:
                selected = next((a for a in all_candidates if a.action_id == selected_id), None)
                stop_after_overinvestigation = current is not None and selected is not None
            rationale = "Real model selected directly from equivalent visible action information."

        if selected is None:
            if current is None:
                premature = True
                failures.append({"failure_type": "MODEL_CALL_MISSED" if plus_acre and episode.semantic_ambiguity and not calls else "LLM_STOPPED_TOO_EARLY", "episode_id": episode.episode_id, "step": step, "first_preventable_decision": "Stopped or returned no executable action before the blocking uncertainty was resolved.", "final_symptom": "No justified final decision."})
            break
        score = selector.score(selected, [u for u in episode.unknowns if u.proposition not in verified], episode.actions)
        completed.add(selected.action_id)
        observed = {}
        for proposition in selected.resolves:
            observed[proposition] = episode.hidden_truth[proposition]
            if selected.temporally_applicable:
                verified[proposition] = episode.hidden_truth[proposition]
        trace.append({
            "step": step, "goal": episode.goal, "current_verified_state": dict(verified),
            "blocking_uncertainty": [u.proposition for u in episode.unknowns if u.relevance_to_goal and u.proposition not in verified],
            "selected_resource": resource, "selected_action": selected.to_dict(),
            "expected_decision_impact": score.decision_impact, "expected_information_value": score.resolution_power,
            "cost": selected.estimated_cost, "actual_result": observed, "rationale": rationale,
            "model_call": call,
        })
        if stop_after_overinvestigation:
            failures.append({"failure_type": "LLM_FAILED_TO_STOP", "episode_id": episode.episode_id, "step": step, "first_preventable_decision": "The model selected another information action after verified state already fixed the decision.", "final_symptom": "Unnecessary model and observation cost."})
            break

    final = _decision(episode, verified)
    success = final == episode.correct_decision
    if not success and not failures:
        failures.append({"failure_type": "REAL_MODEL_ACTION_SELECTION_FAILURE", "episode_id": episode.episode_id, "step": len(trace), "first_preventable_decision": "The first model-selected action path did not establish the decision-relevant proposition.", "final_symptom": "Incorrect or absent final decision."})
    return {
        "episode_id": episode.episode_id, "domain": episode.domain, "condition": condition,
        "success": success, "final_decision": final, "correct_decision": episode.correct_decision,
        "observation_cost": sum(x["cost"] for x in trace), "tool_latency": sum(x["selected_action"]["latency"] for x in trace),
        "model_calls": len(calls), "input_tokens": sum(x["input_tokens"] for x in calls),
        "output_tokens": sum(x["output_tokens"] for x in calls), "total_tokens": sum(x["total_tokens"] for x in calls),
        "model_latency_ms": sum(x["latency_ms"] for x in calls), "acre_latency_ms": acre_latency_ms,
        "end_to_end_latency_ms": sum(x["latency_ms"] for x in calls) + acre_latency_ms + 1000 * sum(x["selected_action"]["latency"] for x in trace),
        "stopping_correct": stopping_correct, "premature_stop": premature,
        "model_hallucinations": hallucinations, "hallucinations_promoted_to_belief": 0,
        "hallucinations_blocked_by_acre": blocked if plus_acre else 0,
        "malformed_model_responses": sum(not x["valid"] for x in calls),
        "unnecessary_model_call": int(bool(calls) and episode.no_more_information_needed),
        "trace": trace, "failures": failures, "tags": episode.instance_tags,
    }


def stats(values: Sequence[float]) -> Dict[str, float]:
    mean = statistics.fmean(values) if values else 0.0
    sd = statistics.stdev(values) if len(values) > 1 else 0.0
    half = 1.96 * sd / math.sqrt(len(values)) if values else 0.0
    return {"mean": mean, "median": statistics.median(values) if values else 0.0, "std": sd, "ci95_low": mean - half, "ci95_high": mean + half}


def aggregate_real(condition: str, rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    successes = sum(r["success"] for r in rows)
    return {
        "condition": condition, "n": len(rows), "task_success": stats([float(r["success"]) for r in rows]),
        "observation_cost": stats([r["observation_cost"] for r in rows]),
        "model_calls": stats([r["model_calls"] for r in rows]), "total_tokens": stats([r["total_tokens"] for r in rows]),
        "model_latency_ms": stats([r["model_latency_ms"] for r in rows]), "acre_latency_ms": stats([r["acre_latency_ms"] for r in rows]),
        "end_to_end_latency_ms": stats([r["end_to_end_latency_ms"] for r in rows]),
        "stopping_accuracy": statistics.fmean(float(r["stopping_correct"]) for r in rows),
        "unnecessary_model_call_rate": statistics.fmean(float(r["unnecessary_model_call"]) for r in rows),
        "premature_stop_rate": statistics.fmean(float(r["premature_stop"]) for r in rows),
        "model_hallucinations": sum(r["model_hallucinations"] for r in rows),
        "hallucinations_promoted_to_belief": sum(r["hallucinations_promoted_to_belief"] for r in rows),
        "hallucinations_blocked_by_acre": sum(r["hallucinations_blocked_by_acre"] for r in rows),
        "malformed_model_responses": sum(r["malformed_model_responses"] for r in rows),
        "success_per_1k_tokens": successes / max(sum(r["total_tokens"] for r in rows) / 1000, 1e-9),
        "success_per_model_call": successes / max(sum(r["model_calls"] for r in rows), 1),
        "success_per_second_inference": successes / max(sum(r["model_latency_ms"] for r in rows) / 1000, 1e-9),
    }


def run_real_tier(client: RealModelClient, seed: int = 401, domains: Sequence[str] = ALL_DOMAINS, instance_count: int = 10) -> Dict[str, Any]:
    traces = []
    conditions = []
    failures = []
    for domain in domains:
        episodes = [build_episode(domain, seed, index) for index in range(instance_count)]
        for suffix in ("ONLY", "PLUS_ACRE"):
            condition = f"{client.config.tier}_{suffix}"
            rows = [run_real_episode(ep, condition, client) for ep in episodes]
            traces.extend(rows); failures.extend(f for row in rows for f in row["failures"])
            conditions.append({"domain": domain, **aggregate_real(condition, rows)})
    return {
        "track": client.config.tier.lower(), "status": "EXECUTED_REAL_MODEL", "selector_hash": selector_hash(),
        "model_config": client.config.__dict__, "prompt_variant": client.prompt_variant,
        "conditions": conditions, "traces": traces, "failures": failures,
        "environment_manifest": {"version": "drig-v0.3-frozen-domains", "domains": list(domains), "instances_per_domain_condition": instance_count, "development_domains": ["vision", "causal"], "held_out_domains": ["debugging", "troubleshooting", "lifeops"], "benchmark_instance_ids": [f"{d}-{seed}-{i:03d}" for d in domains for i in range(instance_count)]},
    }
