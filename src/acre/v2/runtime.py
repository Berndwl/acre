from __future__ import annotations

import hashlib
import json
import os
import re
from copy import deepcopy
from datetime import datetime, timezone
from threading import RLock
from time import monotonic
from typing import Any, Dict, Iterable, List, Optional, Tuple

from src.acre.developer_platform.registry import CAPABILITIES, CAPABILITY_DISCOVERY, EXECUTORS

from .contracts import (
    AttentionEvent, ControlMode, Evidence, GoalRequirement, Hypothesis, PlanNode,
    RequirementStatus, Skill, TraceItem, V2Action, V2Run, WorldKnowledge,
    new_id, utcnow,
)
from .store import V2Store


TERMINAL = {"VERIFIED_SUCCESS", "VERIFIED_PARTIAL", "VERIFIED_FAILURE", "BLOCKED", "ABSTAINED", "CANCELLED"}
DEFAULT_BUDGETS = {
    "max_steps": 50, "max_actions": 30, "max_observations": 30,
    "max_model_calls": 10, "max_runtime_seconds": 300, "max_replans": 50,
    "max_no_progress_cycles": 3, "max_writes": 5, "max_experiments": 10,
}


def _path(value: Any, dotted: str) -> Any:
    if isinstance(value, dict) and dotted in value: return value[dotted]
    current = value
    for part in dotted.split("."):
        if not isinstance(current, dict) or part not in current: return None
        current = current[part]
    return current


def _flatten(value: Dict[str, Any], prefix="") -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for key, item in value.items():
        path = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(item, dict): out.update(_flatten(item, path))
        else: out[path] = item
    return out


def _satisfies(state: Dict[str, Any], target: Dict[str, Any]) -> bool:
    if not target: return False
    actual = _path(state, str(target.get("path", "")))
    op = str(target.get("operator", "equals"))
    expected = target.get("value", target.get("equals"))
    if op == "exists": return actual is not None
    if op == "equals": return actual == expected
    if op == "contains": return expected in actual if isinstance(actual, (list, str, dict)) else False
    if op == "gte":
        try: return actual >= expected
        except TypeError: return False
    if op == "lte":
        try: return actual <= expected
        except TypeError: return False
    if op == "truthy": return bool(actual)
    return False


class AdaptiveRuntime:
    """One domain-neutral observe/frontier/plan/execute/verify/replan loop."""

    version = "acre-v2-alpha"

    def __init__(self, store: Optional[V2Store] = None):
        self.store = store or V2Store()
        self.runs: Dict[str, V2Run] = {}
        self._lock = RLock()

    def _trace(self, run: V2Run, kind: str, data: Dict[str, Any], provenance="ACRE_DECISION"):
        run.trace.append(TraceItem(len(run.trace) + 1, kind, deepcopy(data), provenance=provenance))
        run.updated_at = utcnow()

    def _persist(self, run: V2Run):
        run.updated_at = utcnow(); self.runs[run.id] = run; self.store.save_run(run)

    def get(self, run_id: str) -> V2Run:
        run = self.runs.get(run_id) or self.store.load_run(run_id)
        if not run: raise KeyError(run_id)
        self.runs[run_id] = run
        return run

    def create_run(self, request: Dict[str, Any]) -> V2Run:
        budgets = {**DEFAULT_BUDGETS, **request.get("budgets", {})}
        requirements = [self._requirement(x, i) for i, x in enumerate(request.get("requirements", []))]
        if not requirements:
            requirements = self._derive_requirements(request.get("capabilities", []))
        if not requirements:
            raise ValueError("v2 requires structured requirements or capabilities with declared effects/authority")
        run = V2Run(
            id=new_id("run"), workspace_id=request.get("workspace_id", "local"), goal=request["goal"],
            execution_mode=request.get("execution_mode", "MANAGED").upper(),
            capability_mode=request.get("capability_mode", "EXPLICIT").upper(),
            capabilities=list(request.get("capabilities", [])), capability_groups=list(request.get("capability_groups", [])),
            capability_policy=dict(request.get("capability_policy", {})),
            learning_policy={"use_validated_knowledge": True, "write_world_knowledge": False,
                             "allow_skill_proposals": False, **request.get("learning_policy", {})},
            attention_policy=dict(request.get("attention_policy", {})), budgets=budgets,
            context=dict(request.get("context", {})), state=deepcopy(request.get("state", {})),
            requirements=requirements,
            hypotheses=[Hypothesis(**x) for x in request.get("hypotheses", [])],
        )
        self._hydrate_knowledge(run)
        run.plan = [PlanNode(f"node_{r.id}", r.id, list(r.depends_on), r.capability_id) for r in requirements]
        run.progress["started_monotonic"] = monotonic()
        self._trace(run, "RUN_CREATED", {"goal": run.goal, "execution_mode": run.execution_mode})
        self._trace(run, "GOAL_DECOMPOSED", {"requirements": [r.to_dict() for r in requirements]})
        self._update_frontier(run)
        self._persist(run)
        return self.advance(run.id)

    def _requirement(self, raw: Dict[str, Any], index: int) -> GoalRequirement:
        return GoalRequirement(
            id=str(raw.get("id") or f"req_{index + 1}"), type=str(raw.get("type", "STATE_REQUIRED")),
            description=str(raw.get("description") or raw.get("id") or f"Requirement {index + 1}"),
            target=dict(raw.get("target", {})), status=str(raw.get("status", "OPEN")),
            depends_on=list(raw.get("depends_on", [])), capability_id=raw.get("capability_id"),
            capability_query=raw.get("capability_query"), arguments=dict(raw.get("arguments", {})),
            priority=float(raw.get("priority", .5)), optional=bool(raw.get("optional", False)),
        )

    def _derive_requirements(self, capability_ids: List[str]) -> List[GoalRequirement]:
        result: List[GoalRequirement] = []
        providers: Dict[str, str] = {}
        for i, cid in enumerate(capability_ids):
            cap = CAPABILITIES.get(cid)
            if not cap: raise KeyError(cid)
            effect = cap.expected_effects[0] if cap.expected_effects else None
            path = (effect or {}).get("path") or (effect or {}).get("key")
            value = (effect or {}).get("equals", (effect or {}).get("expected", True))
            if not path and cap.authoritative_for: path = cap.authoritative_for[0]; value = None
            target = {"path": path, "operator": "exists"} if value is None else {"path": path, "operator": "equals", "value": value}
            pre = []
            for item in cap.preconditions:
                key = item.get("path", item.get("key", item.get("id")))
                if key in providers: pre.append(providers[key])
            req = GoalRequirement(f"req_{i+1}", "OBSERVATION_REQUIRED" if cap.side_effect == "READ_ONLY" else "ACTION_REQUIRED",
                                  cap.description, target, depends_on=pre, capability_id=cid, priority=1 - i / max(1, len(capability_ids)))
            result.append(req)
            if path: providers[path] = req.id
        return result

    def _update_frontier(self, run: V2Run):
        by_id = {r.id: r for r in run.requirements}
        changed = []
        for req in run.requirements:
            previous = req.status
            if _satisfies(run.state, req.target): req.status = RequirementStatus.SATISFIED.value
            elif any(by_id.get(dep) and by_id[dep].status in {"FAILED", "BLOCKED", "CONFLICTED"} for dep in req.depends_on):
                req.status = RequirementStatus.BLOCKED.value
            elif req.status not in {"FAILED", "CONFLICTED", "STALE", "NOT_APPLICABLE"}:
                req.status = RequirementStatus.OPEN.value
            if previous != req.status: changed.append({"id": req.id, "from": previous, "to": req.status})
        for node in run.plan:
            req = by_id[node.requirement_id]
            deps_ok = all(by_id[d].status == "SATISFIED" for d in node.depends_on if d in by_id)
            node.status = "COMPLETED" if req.status == "SATISFIED" else ("EXECUTABLE" if req.status == "OPEN" and deps_ok else "BLOCKED")
        run.counters["replans"] += 1
        self._trace(run, "GOAL_FRONTIER_UPDATED", {"changes": changed, "open": [r.id for r in run.requirements if r.status == "OPEN"]})
        self._trace(run, "PLAN_REVISED", {"executable": [n.id for n in run.plan if n.status == "EXECUTABLE"]})

    def _budget_error(self, run: V2Run) -> Optional[str]:
        mapping = {"steps":"max_steps", "actions":"max_actions", "observations":"max_observations",
                   "model_calls":"max_model_calls", "replans":"max_replans", "writes":"max_writes",
                   "experiments":"max_experiments"}
        for counter, budget in mapping.items():
            if run.counters.get(counter, 0) >= int(run.budgets[budget]): return budget
        if run.counters["no_progress_cycles"] >= int(run.budgets["max_no_progress_cycles"]): return "max_no_progress_cycles"
        try:
            created = datetime.fromisoformat(run.created_at)
            if (datetime.now(timezone.utc) - created).total_seconds() >= float(run.budgets["max_runtime_seconds"]):
                return "max_runtime_seconds"
        except (TypeError, ValueError):
            return "invalid_runtime_timestamp"
        return None

    def _complete(self, run: V2Run) -> bool:
        required = [r for r in run.requirements if not r.optional and r.status != "NOT_APPLICABLE"]
        return bool(required) and all(r.status == "SATISFIED" for r in required)

    def _choose_requirement(self, run: V2Run) -> Optional[GoalRequirement]:
        by_id = {r.id: r for r in run.requirements}
        eligible = [r for r in run.requirements if r.status == "OPEN" and all(by_id[d].status == "SATISFIED" for d in r.depends_on if d in by_id)]
        if not eligible: return None
        # VOI is activated only when hypotheses explicitly provide discriminator requirements.
        discriminator_ids = {str(d.get("requirement_id")) for h in run.hypotheses if h.status in {"OPEN", "SUPPORTED", "WEAKENED"} for d in h.discriminators}
        if len([h for h in run.hypotheses if h.status in {"OPEN", "SUPPORTED", "WEAKENED"}]) > 1:
            experiments = [r for r in eligible if r.id in discriminator_ids]
            if experiments:
                def voi(req):
                    values = [d for h in run.hypotheses for d in h.discriminators if d.get("requirement_id") == req.id]
                    return max((float(x.get("information_gain", 1)) / max(.001, float(x.get("cost", 1))) for x in values), default=0)
                chosen = max(experiments, key=lambda r: (voi(r), r.priority, r.id))
                run.counters["experiments"] = run.counters.get("experiments", 0) + 1
                self._trace(run, "EXPERIMENT_SELECTED", {"requirement_id": chosen.id, "method": "BOUNDED_VOI"})
                return chosen
        return max(eligible, key=lambda r: (r.priority, -len(r.depends_on), r.id))

    def _discover(self, run: V2Run, req: GoalRequirement) -> Optional[str]:
        if req.capability_id:
            if req.capability_id.startswith("skill:"): return req.capability_id
            cap = CAPABILITIES.get(req.capability_id)
            if cap and cap.workspace_id == run.workspace_id: return cap.id
            return None
        if run.learning_policy.get("use_validated_knowledge", True):
            words = set(re.findall(r"[a-z0-9]+", req.description.lower()))
            skills = [s for s in self.store.list_skills(run.workspace_id) if s.status == "VALIDATED"]
            applicable = [s for s in skills if words & set(re.findall(r"[a-z0-9]+", s.goal_pattern.lower()))
                          and all(CAPABILITIES.get(cid) for cid in s.allowed_capabilities)]
            if applicable:
                return "skill:" + max(applicable, key=lambda s: (s.success_count - s.failure_count, s.id)).id
        if run.capability_mode == "EXPLICIT" and not run.capabilities:
            return None
        allowed = run.capability_policy.get("allowed_operations", ["READ", "CREATE", "UPDATE", "DELETE", "EXECUTE"])
        result = CAPABILITY_DISCOVERY.discover(req.capability_query or req.description, workspace_id=run.workspace_id,
            groups=run.capability_groups, allowed_operations=allowed,
            denied_operations=run.capability_policy.get("denied_operations", []), top_k=int(run.capability_policy.get("max_auto_candidates", 8)),
            strategy=str(run.capability_policy.get("retrieval_strategy", "HYBRID")),
            allow_high_impact=bool(run.capability_policy.get("allow_high_impact", False)))
        allowed_ids = set(run.capabilities) if run.capability_mode in {"EXPLICIT", "HYBRID"} and run.capabilities else None
        candidates = [x["capability_id"] for x in result.get("candidates", []) if not allowed_ids or x["capability_id"] in allowed_ids]
        self._trace(run, "CAPABILITY_DISCOVERED", {"requirement_id": req.id, "candidates": candidates})
        return candidates[0] if candidates else None

    def _arguments(self, run: V2Run, req: GoalRequirement, cap) -> Tuple[Dict[str, Any], List[str]]:
        args = {**run.context.get("capability_arguments", {}).get(cap.id, {}), **req.arguments}
        schema = cap.argument_schema or {}
        props = schema.get("properties", schema)
        required = list(schema.get("required", [])) if "properties" in schema else [k for k, v in props.items() if v.get("required")]
        for key in required:
            if key not in args:
                value = _path(run.state, key)
                if value is not None: args[key] = value
        return args, [k for k in required if k not in args]

    def _control(self, cap, missing: List[str]) -> str:
        if not missing: return ControlMode.DIRECT.value
        return ControlMode.ARGUMENT_ONLY.value

    def _signature(self, run: V2Run, req: GoalRequirement, capability_id: str) -> str:
        blob = {"frontier":[r.id for r in run.requirements if r.status == "OPEN"], "requirement":req.id,
                "capability":capability_id, "state":run.state}
        return hashlib.sha256(json.dumps(blob, sort_keys=True, default=str).encode()).hexdigest()

    def advance(self, run_id: str) -> V2Run:
        with self._lock:
            run = self.get(run_id)
            if run.status in TERMINAL: return run
            if run.status in {"WAITING_FOR_EXECUTOR", "WAITING_FOR_USER", "WAITING_FOR_AUTHORIZATION", "WAITING_FOR_EVENT"}: return run
            run.status = "RUNNING"
            while run.status == "RUNNING":
                self._update_frontier(run)
                if self._complete(run):
                    run.status = "VERIFIED_SUCCESS"; run.progress["result"] = deepcopy(run.state)
                    self._trace(run, "RUN_COMPLETED", {"status":run.status}); break
                budget = self._budget_error(run)
                if budget:
                    run.status = "BLOCKED"; run.progress["reason"] = f"BLOCKED_BUDGET:{budget}"
                    self._trace(run, "RUN_BLOCKED", {"reason":run.progress["reason"]}); break
                req = self._choose_requirement(run)
                if not req:
                    remaining = [r for r in run.requirements if not r.optional and r.status != "SATISFIED"]
                    run.status = "VERIFIED_PARTIAL" if any(r.status == "SATISFIED" for r in run.requirements) else "BLOCKED"
                    run.progress["unsatisfied_requirements"] = [r.to_dict() for r in remaining]
                    self._trace(run, "RUN_COMPLETED", {"status":run.status, "unsatisfied":[r.id for r in remaining]}); break
                cid = self._discover(run, req)
                if not cid:
                    if run.attention_policy.get("event_types") and req.type == "OBSERVATION_REQUIRED":
                        run.status = "WAITING_FOR_EVENT"; run.progress["waiting_requirement"] = req.id
                        self._trace(run, "RUN_WAITING_FOR_EVENT", {"requirement_id":req.id,"event_types":run.attention_policy.get("event_types")})
                        break
                    req.status = "BLOCKED"; req.failure_reason = "CAPABILITY_NOT_FOUND"; continue
                if cid.startswith("skill:"):
                    self._expand_skill(run, req, cid.split(":", 1)[1]); continue
                cap = CAPABILITIES.get(cid)
                if not cap:
                    req.status = "BLOCKED"; req.failure_reason = "CAPABILITY_NOT_FOUND"; continue
                args, missing = self._arguments(run, req, cap)
                mode = self._control(cap, missing)
                self._trace(run, "CONTROL_MODE_SELECTED", {"requirement_id":req.id,"mode":mode,"reason":"arguments_complete" if not missing else "semantic_arguments_missing"})
                if missing:
                    run.status = "WAITING_FOR_USER"; run.question = {"type":"MISSING_ARGUMENTS","capability":cid,"arguments":missing,"requirement_id":req.id}
                    self._trace(run, "USER_INPUT_REQUIRED", run.question); break
                if cap.side_effect == "HIGH_IMPACT" and not run.context.get("authorized_capabilities", {}).get(cid):
                    run.status = "WAITING_FOR_AUTHORIZATION"; run.question = {"type":"AUTHORIZATION","capability":cid,"requirement_id":req.id}
                    self._trace(run, "AUTHORIZATION_REQUIRED", run.question); break
                signature = self._signature(run, req, cid)
                if signature == run.progress.get("last_loop_signature"):
                    run.counters["no_progress_cycles"] += 1
                else: run.counters["no_progress_cycles"] = 0
                run.progress["last_loop_signature"] = signature
                action = V2Action(new_id("act"), run.id, req.id, cid, args, mode,
                                  idempotency_key=f"{run.id}:{req.id}:{sum(1 for a in run.actions if a.requirement_id == req.id)}")
                run.actions.append(action); run.pending_action_id = action.id; run.counters["steps"] += 1; run.counters["actions"] += 1
                if cap.side_effect != "READ_ONLY": run.counters["writes"] += 1
                next(n for n in run.plan if n.requirement_id == req.id).attempts += 1
                self._trace(run, "ACTION_PREPARED", action.to_dict())
                if run.execution_mode == "BYO_EXECUTOR":
                    run.status = "WAITING_FOR_EXECUTOR"; self._persist(run); return run
                try:
                    result = EXECUTORS.invoke(cap.executor_id, cap.operation or cap.id, args,
                        {**run.context, "platform_run_id":run.id, "idempotency_key":action.idempotency_key})
                except Exception as exc:
                    action.status = "FAILED"; action.result = {"error":type(exc).__name__}; req.failure_reason = "EXECUTOR_FAILURE"
                    self._trace(run, "ACTION_EXECUTED", {"action_id":action.id,"status":"FAILED","error":type(exc).__name__}, "EXECUTOR_RESULT")
                    continue
                self._consume_result(run, action, result)
            self._persist(run)
            return run

    def _observed_state(self, result: Dict[str, Any]) -> Dict[str, Any]:
        state = result.get("observed_state") or result.get("state") or result.get("output") or {}
        return state if isinstance(state, dict) else {"value":state}

    def _consume_result(self, run: V2Run, action: V2Action, result: Dict[str, Any]):
        cap = CAPABILITIES.get(action.capability_id); req = next(r for r in run.requirements if r.id == action.requirement_id)
        executor_status = str((result.get("executor_result") or {}).get("status", "SUCCESS")).upper()
        if executor_status == "FAILED":
            action.status = "FAILED"; action.result = deepcopy(result); req.failure_reason = "EXECUTOR_FAILURE"
            run.pending_action_id = None
            self._trace(run, "ACTION_EXECUTED", {"action_id":action.id,"status":"FAILED"}, "EXECUTOR_RESULT")
            return
        action.status = "EXECUTED_UNVERIFIED"; action.result = deepcopy(result)
        self._trace(run, "ACTION_EXECUTED", {"action_id":action.id,"status":action.status}, "EXECUTOR_RESULT")
        observed: Dict[str, Any] = {}
        source = action.capability_id
        if cap.side_effect == "READ_ONLY":
            observed = self._observed_state(result); action.verified = True
        elif cap.verification_capability:
            verifier = CAPABILITIES.get(cap.verification_capability)
            if verifier:
                if run.execution_mode == "BYO_EXECUTOR":
                    verification = V2Action(new_id("act"), run.id, req.id, verifier.id, deepcopy(action.arguments),
                                            ControlMode.DIRECT.value,
                                            idempotency_key=f"{run.id}:{req.id}:verify:{action.id}")
                    run.actions.append(verification); run.pending_action_id = verification.id
                    run.counters["steps"] += 1; run.counters["actions"] += 1
                    self._trace(run, "VERIFICATION_STARTED", {"action_id":action.id,"verification_action_id":verification.id,"capability_id":verifier.id})
                    self._trace(run, "ACTION_PREPARED", verification.to_dict())
                    return
                try:
                    verified = EXECUTORS.invoke(verifier.executor_id, verifier.operation or verifier.id, action.arguments,
                        {**run.context, "platform_run_id":run.id, "verification_for":action.id})
                    observed = self._observed_state(verified); source = verifier.id; action.verified = True
                    run.counters["observations"] += 1
                except Exception as exc:
                    self._trace(run, "VERIFICATION_COMPLETED", {"action_id":action.id,"verified":False,"error":type(exc).__name__})
        if observed:
            flat = _flatten(observed)
            run.state.update(observed); run.state.update(flat)
            for key, value in flat.items():
                evidence = Evidence(new_id("ev"), run.id, key, value, "VERIFIED" if action.verified else "OBSERVED",
                                    source, "VERIFIED_CURRENT_RESULT" if action.verified else "TOOL_RESULT")
                run.evidence.append(evidence); req.evidence_ids.append(evidence.id)
                self._trace(run, "EVIDENCE_RECORDED", {"evidence_id":evidence.id,"key":key,"status":evidence.status})
                self._learn(run, evidence)
            run.counters["observations"] += 1
        action.verified = action.verified and _satisfies(run.state, req.target)
        action.status = "VERIFIED" if action.verified else "VERIFICATION_FAILED"
        self._trace(run, "VERIFICATION_COMPLETED", {"action_id":action.id,"verified":action.verified})
        if action.verified: req.status = "SATISFIED"; run.counters["no_progress_cycles"] = 0
        run.pending_action_id = None
        self._update_hypotheses(run, req)

    def submit_result(self, run_id: str, action_id: str, result: Dict[str, Any]) -> V2Run:
        run = self.get(run_id)
        if run.status != "WAITING_FOR_EXECUTOR" or run.pending_action_id != action_id: raise ValueError("action is not pending")
        action = next(a for a in run.actions if a.id == action_id)
        self._consume_result(run, action, result)
        if run.pending_action_id and run.pending_action_id != action_id:
            run.status = "WAITING_FOR_EXECUTOR"; self._persist(run); return run
        run.status = "RUNNING"; self._persist(run)
        return self.advance(run.id)

    def provide_input(self, run_id: str, values: Dict[str, Any]) -> V2Run:
        run = self.get(run_id)
        if run.status != "WAITING_FOR_USER": raise ValueError("run is not waiting for user input")
        req_id = run.question.get("requirement_id") if run.question else None
        req = next(r for r in run.requirements if r.id == req_id)
        req.arguments.update(values); run.question = None; run.status = "RUNNING"
        self._trace(run, "USER_INPUT_RECORDED", {"requirement_id":req.id,"keys":sorted(values)})
        self._persist(run); return self.advance(run.id)

    def authorize(self, run_id: str, capability_id: str) -> V2Run:
        run = self.get(run_id)
        if run.status != "WAITING_FOR_AUTHORIZATION": raise ValueError("run is not waiting for authorization")
        run.context.setdefault("authorized_capabilities", {})[capability_id] = True
        run.question = None; run.status = "RUNNING"; self._trace(run, "AUTHORIZATION_RECORDED", {"capability":capability_id})
        self._persist(run); return self.advance(run.id)

    def cancel(self, run_id: str) -> V2Run:
        run = self.get(run_id)
        if run.status not in TERMINAL: run.status = "CANCELLED"; self._trace(run, "RUN_CANCELLED", {})
        self._persist(run); return run

    def resume(self, run_id: str) -> V2Run:
        run = self.get(run_id)
        if run.status in {"WAITING_FOR_EVENT", "BLOCKED", "VERIFIED_PARTIAL"}: run.status = "RUNNING"
        elif run.status in TERMINAL: raise ValueError("terminal run is not resumable")
        self._trace(run, "RUN_REPLANNED", {"reason":"RESUME"}); self._persist(run); return self.advance(run.id)

    def _learn(self, run: V2Run, evidence: Evidence):
        if not run.learning_policy.get("write_world_knowledge") or evidence.status != "VERIFIED": return
        environment = str(run.context.get("environment", "default"))
        subject, _, relation = evidence.key.partition(".")
        existing = self.store.query_knowledge(run.workspace_id, environment, subject, relation or "value", True)
        if existing:
            item = existing[0]
            if item.object == evidence.value:
                item.support_count += 1; item.last_confirmed_at = utcnow()
                if item.support_count >= 2 and item.status == "OBSERVED": item.status = "SUPPORTED"
            else:
                item.contradiction_count += 1; item.status = "CONFLICTED"
        else:
            item = WorldKnowledge(new_id("kn"), run.workspace_id, environment, subject, relation or "value", evidence.value,
                                  sources=[evidence.id], applicability=deepcopy(run.context.get("applicability", {})))
        self.store.save_knowledge(item)
        if item.id not in run.knowledge_refs: run.knowledge_refs.append(item.id)
        self._trace(run, "KNOWLEDGE_PROPOSED", {"knowledge_id":item.id,"status":item.status})

    def _hydrate_knowledge(self, run: V2Run):
        if not run.learning_policy.get("use_validated_knowledge", True): return
        environment = str(run.context.get("environment", "default"))
        context_applicability = run.context.get("applicability", {})
        now_dt = datetime.now(timezone.utc)
        for item in self.store.query_knowledge(run.workspace_id, environment):
            if item.status not in {"SUPPORTED", "VERIFIED"}: continue
            if any(context_applicability.get(k) != v for k, v in item.applicability.items() if k not in {"max_age_seconds"}): continue
            max_age = item.applicability.get("max_age_seconds")
            if max_age is not None:
                try:
                    observed = datetime.fromisoformat(item.last_confirmed_at)
                    if (now_dt - observed).total_seconds() > float(max_age):
                        item.status = "STALE"; self.store.save_knowledge(item); continue
                except (ValueError, TypeError):
                    continue
            key = item.subject + (f".{item.relation}" if item.relation != "value" else "")
            if _path(run.state, key) is None:
                run.state[key] = item.object; run.knowledge_refs.append(item.id)

    def _update_hypotheses(self, run: V2Run, req: GoalRequirement):
        for h in run.hypotheses:
            for d in h.discriminators:
                if d.get("requirement_id") != req.id: continue
                if _satisfies(run.state, d.get("supports_when", {})):
                    h.status = "SUPPORTED"; h.supporting_evidence_ids.extend(x for x in req.evidence_ids if x not in h.supporting_evidence_ids)
                if _satisfies(run.state, d.get("contradicts_when", {})):
                    h.status = "CONTRADICTED"; h.contradicting_evidence_ids.extend(x for x in req.evidence_ids if x not in h.contradicting_evidence_ids)
                self._trace(run, "HYPOTHESIS_UPDATED", {"hypothesis_id":h.id,"status":h.status})

    def create_skill(self, data: Dict[str, Any], workspace_id="local") -> Skill:
        item = Skill(id=data.get("id") or new_id("skill"), workspace_id=workspace_id, name=data["name"],
                     description=data.get("description", ""), goal_pattern=data["goal_pattern"],
                     prerequisites=list(data.get("prerequisites", [])), steps=list(data.get("steps", [])),
                     allowed_capabilities=list(data.get("allowed_capabilities", [])),
                     verification_requirements=list(data.get("verification_requirements", [])),
                     status=data.get("status", "DRAFT"), version=int(data.get("version", 1)), provenance=dict(data.get("provenance", {})))
        self._validate_skill_graph(item)
        self.store.save_skill(item); return item

    def _validate_skill_graph(self, candidate: Skill):
        graph = {s.id: [str(x.get("skill_id")) for x in s.steps if x.get("skill_id")] for s in self.store.list_skills(candidate.workspace_id)}
        graph[candidate.id] = [str(x.get("skill_id")) for x in candidate.steps if x.get("skill_id")]
        def visit(node, stack):
            if node in stack: raise ValueError("SKILL_CYCLE")
            if len(stack) >= 8: raise ValueError("SKILL_DEPTH_EXCEEDED")
            for child in graph.get(node, []): visit(child, stack | {node})
        visit(candidate.id, set())

    def validate_skill(self, skill_id: str, report: Optional[Dict[str, Any]] = None) -> Skill:
        item = self.store.get_skill(skill_id)
        if not item: raise KeyError(skill_id)
        report = report or {}
        passed = bool(report.get("held_out_success", False)) and bool(report.get("failure_injection_passed", False))
        item.validation = report; item.status = "VALIDATED" if passed else "VALIDATING"
        self.store.save_skill(item); return item

    def _expand_skill(self, run: V2Run, req: GoalRequirement, skill_id: str):
        skill = self.store.get_skill(skill_id)
        if not skill or skill.status != "VALIDATED":
            req.status = "BLOCKED"; req.failure_reason = "SKILL_NOT_VALIDATED"; return
        additions = []
        previous = list(req.depends_on)
        for i, step in enumerate(skill.steps):
            child = self._requirement({**step, "id":f"{req.id}.skill.{i+1}", "depends_on":previous}, len(run.requirements)+i)
            additions.append(child); previous = [child.id]
        req.depends_on = previous
        run.requirements.extend(additions)
        run.plan.extend(PlanNode(f"node_{x.id}", x.id, list(x.depends_on), x.capability_id) for x in additions)
        self._trace(run, "SKILL_EXPANDED", {"skill_id":skill_id,"requirements":[x.id for x in additions]})

    def publish_event(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        event = AttentionEvent(raw.get("id") or new_id("evt"), raw.get("workspace_id", "local"), raw["source"], raw["type"],
                               raw.get("entity"), dict(raw.get("payload", {})), raw.get("trust", "UNVERIFIED"), raw.get("timestamp", utcnow()))
        if not self.store.save_event(event): return {"event_id":event.id,"decision":"DUPLICATE","affected_runs":[]}
        affected = []
        for run in self.store.list_runs(event.workspace_id):
            match = run.attention_policy.get("event_types", [])
            entities = run.attention_policy.get("entities", [])
            relevant = (not match or event.type in match) and (not entities or event.entity in entities)
            if not relevant: continue
            self._trace(run, "WORLD_EVENT_RECEIVED", {"event_id":event.id,"type":event.type,"trust":event.trust}, "UNTRUSTED_EVENT")
            if event.trust in {"VERIFIED", "AUTHORITATIVE"}:
                flat = _flatten(event.payload); run.state.update(event.payload); run.state.update(flat)
            else:
                run.context.setdefault("pending_event_verification", []).append(event.id)
            if run.status == "WAITING_FOR_EVENT":
                run.status = "RUNNING"; self.runs[run.id] = run; self._persist(run); self.advance(run.id)
            self._trace(run, "ATTENTION_DECISION", {"event_id":event.id,"decision":"UPDATE" if event.trust in {"VERIFIED","AUTHORITATIVE"} else "VERIFY"})
            self._persist(run); affected.append(run.id)
        return {"event_id":event.id,"decision":"ATTEND" if affected else "IGNORE","affected_runs":affected}


V2_RUNTIME = AdaptiveRuntime()
