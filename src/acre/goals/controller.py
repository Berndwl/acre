from __future__ import annotations

import re
from copy import deepcopy
from threading import RLock
from typing import Any, Dict, Iterable, List, Optional
from uuid import uuid4

from src.acre.developer_platform.registry import CAPABILITIES
from src.acre.developer_platform.runtime import DEVELOPER_PLATFORM, DeveloperPlatformRuntime
from src.acre.v2.contracts import Evidence, GoalRequirement, Hypothesis, PlanNode, TraceItem, WorldKnowledge, new_id, utcnow

from .contracts import GOAL_TERMINAL, Goal, new_goal_id
from .store import GoalStore


RUN_TERMINAL = {"VERIFIED_SUCCESS", "VERIFIED_PARTIAL", "VERIFIED_FAILURE", "BLOCKED", "ABSTAINED", "CANCELLED"}


def _path(value: Dict[str, Any], dotted: str) -> Any:
    if dotted in value: return value[dotted]
    current: Any = value
    for part in dotted.split("."):
        if not isinstance(current, dict) or part not in current: return None
        current = current[part]
    return current


def _satisfies(state: Dict[str, Any], target: Dict[str, Any]) -> bool:
    if not target: return False
    actual = _path(state, str(target.get("path", "")))
    expected = target.get("value", target.get("equals")); operator = str(target.get("operator", "equals"))
    if operator == "exists": return actual is not None
    if operator == "equals": return actual == expected
    if operator == "truthy": return bool(actual)
    if operator == "contains": return expected in actual if isinstance(actual, (list, str, dict)) else False
    try:
        if operator == "gte": return actual >= expected
        if operator == "lte": return actual <= expected
    except TypeError: return False
    return False


def _merge(target: Dict[str, Any], source: Dict[str, Any]) -> None:
    for key, value in source.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict): _merge(target[key], value)
        else: target[key] = deepcopy(value)


def _flatten(value: Dict[str, Any], prefix: str = "") -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    for key, item in value.items():
        name = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(item, dict): result.update(_flatten(item, name))
        else: result[name] = item
    return result


def _invalidate(value: Dict[str, Any], dotted: str) -> None:
    if dotted in value:
        value.pop(dotted, None); return
    current: Any = value; parts = dotted.split(".")
    for part in parts[:-1]:
        if not isinstance(current, dict) or part not in current: return
        current = current[part]
    if isinstance(current, dict): current.pop(parts[-1], None)


class GoalController:
    """Persistent objective reconciler. Capability execution is delegated to v1 Runs."""

    version = "acre-goals-v1.1"

    def __init__(self, store: Optional[GoalStore] = None, run_runtime: Optional[DeveloperPlatformRuntime] = None):
        self._store = store; self.run_runtime = run_runtime or DEVELOPER_PLATFORM
        self.goals: Dict[str, Goal] = {}; self._lock = RLock()

    @property
    def store(self) -> GoalStore:
        if self._store is None: self._store = GoalStore()
        return self._store

    @staticmethod
    def _shared():
        from src.acre.v2.runtime import V2_RUNTIME
        return V2_RUNTIME

    def _trace(self, goal: Goal, kind: str, data: Dict[str, Any], provenance: str = "ACRE_DECISION") -> None:
        goal.trace.append(TraceItem(len(goal.trace) + 1, kind, deepcopy(data), provenance=provenance)); goal.updated_at = utcnow()

    def _persist(self, goal: Goal) -> Goal:
        goal.updated_at = utcnow(); self.goals[goal.id] = goal; self.store.save(goal); return goal

    def get(self, goal_id: str, reconcile: bool = True) -> Goal:
        goal = self.goals.get(goal_id) or self.store.load(goal_id)
        if not goal: raise KeyError(goal_id)
        self.goals[goal_id] = goal
        if reconcile and goal.active_run_id: self._reconcile_active(goal)
        return goal

    def list(self, workspace_id: str = "local", status: Optional[str] = None) -> List[Goal]:
        return self.store.list(workspace_id, status)

    def _requirement(self, value: Dict[str, Any], index: int) -> GoalRequirement:
        return GoalRequirement(
            id=str(value.get("id") or f"req_{index + 1}"), type=str(value.get("type", "STATE_REQUIRED")),
            description=str(value.get("description") or value.get("id") or f"Requirement {index + 1}"),
            target=dict(value.get("target", {})), status=str(value.get("status", "OPEN")),
            depends_on=list(value.get("depends_on", [])), capability_id=value.get("capability_id"),
            capability_query=value.get("capability_query"), arguments=dict(value.get("arguments", {})),
            priority=float(value.get("priority", .5)), optional=bool(value.get("optional", False)))

    def _derive_requirements(self, capabilities: Iterable[str]) -> List[GoalRequirement]:
        rows: List[GoalRequirement] = []; providers: Dict[str, str] = {}
        for index, capability_id in enumerate(capabilities):
            capability = CAPABILITIES.get(capability_id)
            if not capability: raise KeyError(capability_id)
            effect = capability.expected_effects[0] if capability.expected_effects else {}
            path = effect.get("path", effect.get("key"))
            expected = effect.get("equals", effect.get("expected", effect.get("value")))
            if not path and capability.authoritative_for: path = capability.authoritative_for[0]
            target = ({"path": path, "operator": "exists"} if expected is None else
                      {"path": path, "operator": "equals", "value": expected}) if path else {}
            dependencies = [providers[key] for item in capability.preconditions
                            for key in [item.get("path", item.get("key", item.get("id")))] if key in providers]
            row = GoalRequirement(f"req_{index + 1}", "OBSERVATION_REQUIRED" if capability.side_effect == "READ_ONLY" else "ACTION_REQUIRED",
                                  capability.description, target, depends_on=dependencies, capability_id=capability_id,
                                  priority=1 - index / max(1, len(list(capabilities))))
            rows.append(row)
            if path: providers[path] = row.id
        return rows

    def create(self, request: Dict[str, Any]) -> Goal:
        with self._lock:
            capabilities = list(request.get("capabilities", []))
            requirements = [self._requirement(value, index) for index, value in enumerate(request.get("requirements", []))]
            if not requirements: requirements = self._derive_requirements(capabilities)
            goal = Goal(
                id=new_goal_id(), workspace_id=request.get("workspace_id", "local"), objective=request["objective"],
                kind=str(request.get("kind", "ACHIEVEMENT")).upper(), execution_mode=str(request.get("execution_mode", "MANAGED")).upper(),
                semantic_policy=str(request.get("semantic_policy", "AUTO")).upper(), capabilities=capabilities,
                capability_mode=str(request.get("capability_mode") or ("EXPLICIT" if capabilities else "AUTO")).upper(),
                capability_groups=list(request.get("capability_groups", [])), capability_policy=dict(request.get("capability_policy", {})),
                policies={"auto_start": True, "learning_policy": request.get("learning_policy", {}),
                          "attention_policy": request.get("attention_policy", {}), **request.get("policies", {})},
                budgets={"max_child_runs": 25, **request.get("budgets", {})}, context=deepcopy(request.get("context", {})),
                state=deepcopy(request.get("state", {})), requirements=requirements,
                hypotheses=[Hypothesis(**item) for item in request.get("hypotheses", [])])
            goal.plan = [PlanNode(f"node_{row.id}", row.id, list(row.depends_on), row.capability_id) for row in requirements]
            self._hydrate_shared(goal)
            self._trace(goal, "GOAL_CREATED", {"objective": goal.objective, "kind": goal.kind, "revision": goal.revision})
            self._update_frontier(goal); self._persist(goal)
            if goal.status != "SATISFIED" and goal.policies.get("auto_start", True): self._schedule(goal, origin="GOAL_CREATED")
            return self._persist(goal)

    def _hydrate_shared(self, goal: Goal) -> None:
        environment = goal.context.get("environment")
        knowledge = self._shared().store.query_knowledge(goal.workspace_id, environment)
        for item in knowledge:
            goal.knowledge_refs.append(item.id)
            if item.status in {"VERIFIED", "OBSERVED", "CORROBORATED"}: goal.state.setdefault(item.subject, {})[item.relation] = deepcopy(item.object)
        words = set(re.findall(r"[a-z0-9]+", goal.objective.lower()))
        goal.skill_refs = [item.id for item in self._shared().store.list_skills(goal.workspace_id)
                           if item.status == "VALIDATED" and words & set(re.findall(r"[a-z0-9]+", item.goal_pattern.lower()))]

    def _update_frontier(self, goal: Goal) -> None:
        by_id = {row.id: row for row in goal.requirements}; changes = []
        for row in goal.requirements:
            before = row.status
            if _satisfies(goal.state, row.target): row.status = "SATISFIED"
            elif row.status not in {"BLOCKED", "FAILED", "CONFLICTED", "STALE", "NOT_APPLICABLE"}: row.status = "OPEN"
            if before != row.status: changes.append({"requirement_id": row.id, "from": before, "to": row.status})
        for node in goal.plan:
            requirement = by_id[node.requirement_id]
            dependencies_met = all(by_id[item].status == "SATISFIED" for item in node.depends_on if item in by_id)
            node.status = "COMPLETED" if requirement.status == "SATISFIED" else ("EXECUTABLE" if requirement.status == "OPEN" and dependencies_met else "BLOCKED")
        required = [row for row in goal.requirements if not row.optional and row.status != "NOT_APPLICABLE"]
        if required and all(row.status == "SATISFIED" for row in required):
            goal.status = "SATISFIED" if goal.kind == "ACHIEVEMENT" else "WAITING_FOR_EVENT"
        self._trace(goal, "GOAL_FRONTIER_UPDATED", {"changes": changes, "open": [row.id for row in goal.requirements if row.status == "OPEN"]})

    def _next_requirement(self, goal: Goal) -> Optional[GoalRequirement]:
        by_id = {row.id: row for row in goal.requirements}
        available = [row for row in goal.requirements if row.status == "OPEN" and
                     all(by_id[item].status == "SATISFIED" for item in row.depends_on if item in by_id)]
        return max(available, key=lambda row: (row.priority, row.id)) if available else None

    def _schedule(self, goal: Goal, origin: str, trigger_event_id: Optional[str] = None) -> None:
        if goal.status in GOAL_TERMINAL | {"PAUSED", "BLOCKED"} or goal.active_run_id: return
        if len(goal.child_run_ids) >= int(goal.budgets.get("max_child_runs", 25)):
            goal.status = "BLOCKED"; self._trace(goal, "GOAL_BLOCKED", {"reason": "MAX_CHILD_RUNS"}); return
        self._update_frontier(goal)
        if goal.status in {"SATISFIED", "WAITING_FOR_EVENT"}: return
        requirement = self._next_requirement(goal)
        if not requirement:
            if goal.policies.get("attention_policy", {}).get("event_types"):
                goal.status = "WAITING_FOR_EVENT"; self._trace(goal, "GOAL_WAITING_FOR_EVENT", {}); return
            goal.status = "BLOCKED"; self._trace(goal, "GOAL_BLOCKED", {"reason": "NO_EXECUTABLE_REQUIREMENT"}); return
        if not requirement.capability_id:
            goal.status = "WAITING_FOR_EVENT" if goal.policies.get("attention_policy", {}).get("event_types") else "BLOCKED"
            self._trace(goal, "GOAL_WAITING_FOR_EVENT" if goal.status == "WAITING_FOR_EVENT" else "GOAL_BLOCKED",
                        {"requirement_id": requirement.id, "reason": "NO_CAPABILITY"}); return
        child_context = deepcopy(goal.context)
        child_context.setdefault("capability_arguments", {}).setdefault(requirement.capability_id, {}).update(requirement.arguments)
        child_context["goal_context"] = {"goal_id": goal.id, "goal_revision": goal.revision, "trigger_event_id": trigger_event_id}
        if trigger_event_id:
            event = next((item for item in self.store.events(goal.id) if item["event_id"] == trigger_event_id), None)
            if event: child_context["trigger_event"] = event
        try:
            run = self.run_runtime.create_run(
                requirement.description, goal.execution_mode, [requirement.capability_id], child_context,
                goal.semantic_policy, goal.policies.get("run_policy", {}), goal.workspace_id,
                request_id=new_id("req"), capability_mode="EXPLICIT",
                parent_goal_id=goal.id, goal_revision=goal.revision, origin=origin,
                trigger_event_id=trigger_event_id, target_requirement_ids=[requirement.id])
        except (KeyError, ValueError) as exc:
            requirement.status = "BLOCKED"; requirement.failure_reason = str(exc)
            self._trace(goal, "CHILD_RUN_REJECTED", {"requirement_id": requirement.id, "error": str(exc)}); return
        goal.child_run_ids.append(run.run_id); goal.active_run_id = run.run_id; goal.status = "ACTIVE"
        goal.budget_ledger["child_runs"] = len(goal.child_run_ids)
        self._trace(goal, "CHILD_RUN_CREATED", {"run_id": run.run_id, "goal_revision": goal.revision,
                    "origin": origin, "trigger_event_id": trigger_event_id, "target_requirement_ids": [requirement.id]})
        self._persist(goal)
        if run.status in RUN_TERMINAL: self._reconcile_active(goal)

    def _reconcile_active(self, goal: Goal) -> None:
        if not goal.active_run_id: return
        run = self.run_runtime.runs.get(goal.active_run_id)
        if not run or run.status not in RUN_TERMINAL: return
        run_id = run.run_id; target_ids = list(run.target_requirement_ids)
        goal.active_run_id = None
        if run.goal_revision != goal.revision:
            self._trace(goal, "STALE_CHILD_RUN_IGNORED", {"run_id": run_id, "run_revision": run.goal_revision, "goal_revision": goal.revision})
            self._update_frontier(goal)
            if goal.status not in GOAL_TERMINAL | {"PAUSED", "WAITING_FOR_EVENT", "BLOCKED"}:
                goal.status = "ACTIVE"; self._schedule(goal, origin="STALE_CHILD_REPLACEMENT")
            self._persist(goal); return
        if run.status in {"VERIFIED_SUCCESS", "VERIFIED_PARTIAL"} and isinstance(run.result, dict):
            goal.budget_ledger["verified_child_runs"] += 1
            goal.cross_run_progress = {"last_failure_signature": None, "no_progress_run_count": 0}
            _merge(goal.state, run.result)
            provenance = "VERIFIED_CURRENT_RESULT" if any(item.type == "EFFECT_VERIFIED" for item in run.trace) else "ENVIRONMENT_OBSERVATION"
            status = "VERIFIED" if provenance == "VERIFIED_CURRENT_RESULT" else "OBSERVED"
            for key, value in _flatten(run.result).items():
                evidence = Evidence(new_id("ev"), run_id, key, value, status, run_id, provenance,
                                    metadata={"parent_goal_id": goal.id, "goal_revision": goal.revision})
                goal.evidence.append(evidence)
                for requirement in goal.requirements:
                    if requirement.id in target_ids: requirement.evidence_ids.append(evidence.id)
            self._learn(goal, run_id, run.result, status)
            self._update_hypotheses(goal)
        else:
            goal.budget_ledger["failed_child_runs"] += 1
            signature = f"{','.join(sorted(target_ids))}:{run.status}:{run.result.get('reason') if isinstance(run.result, dict) else ''}"
            if signature == goal.cross_run_progress.get("last_failure_signature"):
                goal.cross_run_progress["no_progress_run_count"] = int(goal.cross_run_progress.get("no_progress_run_count", 0)) + 1
            else:
                goal.cross_run_progress = {"last_failure_signature": signature, "no_progress_run_count": 1}
            for requirement in goal.requirements:
                if requirement.id in target_ids:
                    requirement.status = "BLOCKED"; requirement.failure_reason = f"CHILD_RUN_{run.status}"
            if goal.cross_run_progress["no_progress_run_count"] >= int(goal.policies.get("max_no_progress_runs", 3)):
                goal.status = "BLOCKED"; self._trace(goal, "CROSS_RUN_NO_PROGRESS", deepcopy(goal.cross_run_progress))
        self._trace(goal, "CHILD_RUN_RECONCILED", {"run_id": run_id, "run_status": run.status,
                    "accepted_evidence": run.status in {"VERIFIED_SUCCESS", "VERIFIED_PARTIAL"}, "target_requirement_ids": target_ids})
        self._update_frontier(goal); self._persist(goal)
        if goal.status not in GOAL_TERMINAL | {"PAUSED", "WAITING_FOR_EVENT", "BLOCKED"}: self._schedule(goal, origin="GOAL_RECONCILIATION")

    def _learn(self, goal: Goal, run_id: str, state: Dict[str, Any], status: str) -> None:
        policy = goal.policies.get("learning_policy", {})
        if not policy.get("write_world_knowledge", False): return
        environment = goal.context.get("environment", "default")
        for key, value in _flatten(state).items():
            subject, _, relation = key.partition("."); relation = relation or "value"
            evidence_ids = [item.id for item in goal.evidence if item.run_id == run_id and item.key == key]
            item = WorldKnowledge(new_id("knowledge"), goal.workspace_id, environment, subject, relation, value,
                                  status=status, sources=[run_id, *evidence_ids], applicability={"goal_id": goal.id, "goal_revision": goal.revision})
            self._shared().store.save_knowledge(item); goal.knowledge_refs.append(item.id)

    def _update_hypotheses(self, goal: Goal) -> None:
        keys = {item.key for item in goal.evidence}
        for hypothesis in goal.hypotheses:
            discriminator_ids = {str(item.get("evidence_key", item.get("path", ""))) for item in hypothesis.discriminators}
            supporting = [item.id for item in goal.evidence if item.key in discriminator_ids]
            if supporting:
                hypothesis.supporting_evidence_ids = list(dict.fromkeys(hypothesis.supporting_evidence_ids + supporting)); hypothesis.status = "SUPPORTED"
            elif discriminator_ids and keys & discriminator_ids: hypothesis.status = "WEAKENED"

    def patch(self, goal_id: str, changes: Dict[str, Any]) -> Goal:
        with self._lock:
            goal = self.get(goal_id)
            immutable = {"goal_id", "id", "workspace_id", "created_at"} & set(changes)
            if immutable: raise ValueError("IMMUTABLE_GOAL_IDENTITY")
            if goal.status in GOAL_TERMINAL: raise ValueError("TERMINAL_GOAL")
            if "objective" in changes and changes["objective"] != goal.objective:
                goal.objective = str(changes["objective"]); goal.revision += 1
                for row in goal.requirements:
                    if row.status not in {"SATISFIED", "NOT_APPLICABLE"}: row.status = "OPEN"; row.failure_reason = None
                self._trace(goal, "GOAL_REVISED", {"revision": goal.revision, "reason": "OBJECTIVE_CHANGED"})
            for key in ("policies", "budgets", "context"):
                if key in changes: getattr(goal, key).update(deepcopy(changes[key]))
            self._update_frontier(goal); self._persist(goal)
            if goal.status != "PAUSED": self._schedule(goal, origin="GOAL_PATCHED")
            return self._persist(goal)

    def pause(self, goal_id: str) -> Goal:
        goal = self.get(goal_id)
        if goal.status in GOAL_TERMINAL: raise ValueError("TERMINAL_GOAL")
        goal.status = "PAUSED"; self._trace(goal, "GOAL_PAUSED", {"active_run_id": goal.active_run_id}, "USER_REQUEST")
        return self._persist(goal)

    def resume(self, goal_id: str) -> Goal:
        goal = self.get(goal_id)
        if goal.status != "PAUSED": raise ValueError("GOAL_NOT_PAUSED")
        goal.status = "ACTIVE"; self._trace(goal, "GOAL_RESUMED", {}, "USER_REQUEST"); self._persist(goal)
        if not goal.active_run_id: self._schedule(goal, origin="GOAL_RESUMED")
        return self._persist(goal)

    def cancel(self, goal_id: str) -> Goal:
        goal = self.get(goal_id)
        if goal.status not in GOAL_TERMINAL:
            goal.status = "CANCELLED"; self._trace(goal, "GOAL_CANCELLED", {"active_run_id": goal.active_run_id}, "USER_REQUEST")
        return self._persist(goal)

    def _event_relevant(self, goal: Goal, event: Dict[str, Any], targeted: bool) -> bool:
        policy = goal.policies.get("attention_policy", {})
        types = policy.get("event_types", []); entities = policy.get("entities", [])
        return targeted if not types and not entities else ((not types or event["type"] in types) and
               (not entities or event.get("entity") in entities))

    def publish_event(self, event: Dict[str, Any], goal_id: Optional[str] = None) -> Dict[str, Any]:
        event = deepcopy(event); event["event_id"] = str(event.get("event_id") or event.get("id") or "event_" + uuid4().hex)
        event["timestamp"] = str(event.get("timestamp") or utcnow()); event["trust"] = "UNVERIFIED"
        targets = [self.get(goal_id, reconcile=False)] if goal_id else self.list(event.get("workspace_id", "local"))
        accepted: List[str] = []; duplicate: List[str] = []; triggered: List[str] = []
        for goal in targets:
            relevant = self._event_relevant(goal, event, goal_id is not None)
            if not self.store.add_event(goal.id, goal.workspace_id, event, relevant): duplicate.append(goal.id); continue
            goal.budget_ledger["events_received"] += 1
            if not relevant: goal.budget_ledger["events_ignored"] += 1
            accepted.append(goal.id); self._trace(goal, "EVENT_RECEIVED", {"event_id": event["event_id"], "type": event["type"], "relevant": relevant}, "UNTRUSTED_EVENT")
            if relevant and goal.kind == "MAINTENANCE":
                # A relevant untrusted event may invalidate applicability and trigger
                # a fresh authoritative observation; its payload never becomes state.
                for requirement in goal.requirements:
                    if requirement.capability_id and requirement.target.get("path"):
                        _invalidate(goal.state, str(requirement.target["path"])); requirement.status = "OPEN"
                self._trace(goal, "MAINTENANCE_REVALIDATION_REQUIRED", {"event_id": event["event_id"]})
            self._persist(goal)
            if relevant and goal.status not in GOAL_TERMINAL | {"PAUSED"} and not goal.active_run_id:
                goal.status = "ACTIVE"; self._schedule(goal, origin="EVENT_TRIGGER", trigger_event_id=event["event_id"])
                if goal.active_run_id: triggered.append(goal.id)
            self._persist(goal)
        return {"event_id": event["event_id"], "accepted_by": accepted, "duplicates": duplicate, "triggered_goals": triggered,
                "provenance": "UNTRUSTED_EVENT"}

    def validate_skill(self, goal_id: str, skill_id: str, result: Dict[str, Any]):
        goal = self.get(goal_id); skill = self._shared().store.get_skill(skill_id)
        if not skill or skill.workspace_id != goal.workspace_id or skill_id not in goal.skill_refs: raise KeyError(skill_id)
        return self._shared().validate_skill(skill_id, result)


GOAL_CONTROLLER = GoalController()
