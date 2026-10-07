"""One canonical decision service used by every public convenience route."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
from threading import RLock
from time import perf_counter
from typing import Any, Dict, Iterable, List, Optional, Tuple
from uuid import uuid4

from .contracts import (
    Candidate,
    CandidateType,
    DecisionContext,
    DecisionMode,
    DecisionResponse,
    EvidenceFact,
    PublicStatus,
)


MODEL_PROVENANCE = {"MODEL_OUTPUT", "MODEL_PROPOSAL", "MODEL_PREDICTION"}
UNRESOLVED = {PublicStatus.UNKNOWN, PublicStatus.PROPOSED, PublicStatus.CONFLICT, PublicStatus.STALE}
TYPE_TO_MODE = {
    CandidateType.NO_ACTION: DecisionMode.NO_ACTION,
    CandidateType.ANSWER: DecisionMode.ANSWER,
    CandidateType.ACTION: DecisionMode.ANSWER,
    CandidateType.OBSERVE: DecisionMode.OBSERVE,
    CandidateType.TOOL: DecisionMode.TOOL,
    CandidateType.SKILL: DecisionMode.SKILL,
    CandidateType.MODEL: DecisionMode.MODEL,
    CandidateType.ASK_USER: DecisionMode.ASK_USER,
    CandidateType.RETRIEVE: DecisionMode.RETRIEVE,
    CandidateType.WAIT: DecisionMode.WAIT,
    CandidateType.WORLD_MODEL: DecisionMode.WORLD_MODEL,
}


class PublicAPIError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400):
        super().__init__(message)
        self.code, self.message, self.status_code = code, message, status_code


class AcreDecisionEngine:
    """Provider-independent decision engine for public API contexts.

    Candidate metadata is declarative rather than scenario-specific:
    ``resolves`` names facts a candidate can establish, ``requires`` names
    verified preconditions, and ``reliability`` expresses contextual support.
    """

    def __init__(self) -> None:
        self._lock = RLock()
        self._decisions: Dict[str, Dict[str, Any]] = {}
        self._sessions: Dict[str, DecisionContext] = {}
        self._metrics: Counter[str] = Counter()
        self._latency_total_ms = 0.0

    @staticmethod
    def _secure_fact(fact: EvidenceFact) -> EvidenceFact:
        data = fact.model_copy(deep=True)
        provenance = (data.provenance or data.source or "UNSPECIFIED").upper()
        # An explicit model label cannot self-certify. External verification is
        # represented as a separate VERIFIED_CURRENT_RESULT fact.
        if provenance in MODEL_PROVENANCE and data.status == PublicStatus.VERIFIED:
            data.status = PublicStatus.PROPOSED
        return data

    def _normalize(self, context: DecisionContext) -> DecisionContext:
        normalized = context.model_copy(deep=True)
        normalized.state = [self._secure_fact(f) for f in normalized.state]
        if not normalized.options:
            normalized.options = [Candidate(id="no_action", type=CandidateType.NO_ACTION)]
        return normalized

    @staticmethod
    def _fact_map(facts: Iterable[EvidenceFact]) -> Dict[str, EvidenceFact]:
        return {fact.key: fact for fact in facts}

    @staticmethod
    def _candidate_targets(candidate: Candidate, unresolved: List[str]) -> List[str]:
        declared = candidate.metadata.get("resolves", candidate.metadata.get("authoritative_for", []))
        if isinstance(declared, str):
            declared = [declared]
        targets = [key for key in declared if key in unresolved]
        haystack = f"{candidate.id} {candidate.description or ''}".lower().replace("-", "_")
        targets.extend(key for key in unresolved if key.lower().replace("-", "_") in haystack)
        return sorted(set(targets))

    @staticmethod
    def _goal_satisfied(context: DecisionContext, facts: Dict[str, EvidenceFact]) -> bool:
        if context.metadata.get("goal_satisfied") is True:
            return True
        marker = facts.get("goal_satisfied")
        return bool(marker and marker.status == PublicStatus.VERIFIED and marker.value is True)

    @staticmethod
    def _score(candidate: Candidate, targets: List[str], context: DecisionContext) -> float:
        mode = TYPE_TO_MODE[candidate.type]
        score = 0.0
        score += 100.0 * len(targets)
        score += 30.0 * float(candidate.metadata.get("decision_impact", 0.0))
        score += 20.0 * float(candidate.metadata.get("reliability", 0.8))
        if candidate.metadata.get("authoritative"):
            score += 25.0
        if mode == DecisionMode.MODEL and targets:
            score -= 250.0  # a cheaper model cannot establish an external fact
        if mode == DecisionMode.ASK_USER and not candidate.metadata.get("only_source"):
            score -= 20.0
        if mode == DecisionMode.WORLD_MODEL and float(candidate.metadata.get("reliability", 1.0)) < 0.6:
            score -= 60.0
        if mode in {DecisionMode.OBSERVE, DecisionMode.TOOL, DecisionMode.RETRIEVE} and targets:
            score += 18.0
        if mode == DecisionMode.MODEL and (
            context.metadata.get("semantic_ambiguity") or candidate.metadata.get("semantic_work")
        ):
            score += 70.0
        if mode == DecisionMode.MODEL and context.metadata.get("transformation_only"):
            score += 55.0
        if mode == DecisionMode.ASK_USER and context.metadata.get("user_input_required"):
            score += 90.0
        if mode == DecisionMode.ANSWER and context.metadata.get("answer_available"):
            score += 110.0
        score -= float(candidate.cost or candidate.metadata.get("estimated_cost", 0.0))
        score -= float(candidate.latency_ms or candidate.metadata.get("estimated_latency_ms", 0.0)) / 10000.0
        if candidate.risk and candidate.risk.upper() in {"HIGH", "CRITICAL"}:
            score -= 20.0
        return score

    def decide(self, context: DecisionContext) -> DecisionResponse:
        started = perf_counter()
        context = self._normalize(context)
        facts = self._fact_map(context.state)
        unresolved = [fact.key for fact in context.state if fact.status in UNRESOLVED or fact.value is None]
        evidence = [fact.key for fact in context.state if fact.status not in UNRESOLVED and fact.value is not None]

        if self._goal_satisfied(context, facts):
            selected = next((c for c in context.options if c.type == CandidateType.NO_ACTION), None)
            selected = selected or Candidate(id="no_action", type=CandidateType.NO_ACTION)
            reason = "The goal is already satisfied; no action is needed."
        else:
            ranked: List[Tuple[float, Candidate, List[str]]] = []
            for candidate in context.options:
                targets = self._candidate_targets(candidate, unresolved)
                requirements = candidate.metadata.get("requires", [])
                if isinstance(requirements, str):
                    requirements = [requirements]
                missing_requirements = [
                    key for key in requirements
                    if key not in facts or facts[key].status != PublicStatus.VERIFIED or facts[key].value in (None, False)
                ]
                if candidate.type == CandidateType.ACTION and missing_requirements:
                    continue
                ranked.append((self._score(candidate, targets, context), candidate, targets))
            if not ranked:
                raise PublicAPIError("INSUFFICIENT_CONTEXT", "No candidate can safely advance the goal.")
            ranked.sort(key=lambda row: (-row[0], row[1].cost or 0.0, row[1].latency_ms or 0.0, row[1].id))
            _, selected, targets = ranked[0]
            mode = TYPE_TO_MODE[selected.type]
            if targets:
                label = targets[0].replace("_", " ")
                if mode == DecisionMode.MODEL:
                    reason = f"The model can interpret the unresolved {label}, but its output still needs verification."
                elif mode == DecisionMode.ASK_USER:
                    reason = f"{label.capitalize()} cannot be reliably obtained from the available sources."
                else:
                    reason = f"{label.capitalize()} is needed and this is the most reliable sufficient source."
            elif mode == DecisionMode.MODEL:
                reason = "The task requires semantic interpretation; the smallest sufficient model route was selected."
            elif mode == DecisionMode.ANSWER:
                reason = "The requested result is already supported by the known state."
            elif mode == DecisionMode.NO_ACTION:
                reason = "No available action would improve the goal state."
            else:
                reason = selected.description or "This is the cheapest reliable sufficient next step."

        mode = TYPE_TO_MODE[selected.type]
        decision_id = f"dec_{uuid4().hex}"
        provenance = Counter((f.provenance or f.source or "UNSPECIFIED").upper() for f in context.state)
        response = DecisionResponse(
            decision_id=decision_id,
            request_id=context.request_id,
            session_id=context.session_id,
            next=selected.id,
            selected=selected.id,
            mode=mode,
            reason=reason,
            missing_information=unresolved,
            evidence_used=evidence,
            provenance_summary=dict(provenance),
            model_required=mode == DecisionMode.MODEL,
            support="NEEDS_CHECKING" if unresolved and mode in {DecisionMode.MODEL, DecisionMode.ANSWER} else "SUFFICIENT",
        )
        elapsed_ms = (perf_counter() - started) * 1000
        with self._lock:
            self._decisions[decision_id] = {
                "context": context.model_dump(mode="json"),
                "decision": response.model_dump(mode="json"),
                "selected_metadata": deepcopy(selected.metadata),
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            if context.session_id:
                self._sessions[context.session_id] = context
            self._metrics["decision_count"] += 1
            self._metrics[f"{mode.value.lower()}_count"] += 1
            if mode != DecisionMode.MODEL:
                self._metrics["model_calls_avoided"] += 1
            if mode == DecisionMode.ASK_USER:
                self._metrics["ask_user_routes"] += 1
            if mode in {DecisionMode.OBSERVE, DecisionMode.TOOL, DecisionMode.RETRIEVE}:
                self._metrics["verification_requests"] += 1
            tier = str(selected.metadata.get("tier", "")).upper()
            if tier == "SMALL_LOCAL":
                self._metrics["small_model_routes"] += 1
            if tier in {"LARGE_LOCAL", "REMOTE"}:
                self._metrics["large_model_routes"] += 1
            self._latency_total_ms += elapsed_ms
        return response

    def decide_session(self, session_id: str, update: DecisionContext) -> DecisionResponse:
        with self._lock:
            previous = self._sessions.get(session_id)
        if previous:
            merged = self._fact_map(previous.state)
            merged.update(self._fact_map(update.state))
            update = update.model_copy(update={"state": list(merged.values()), "session_id": session_id})
        else:
            update = update.model_copy(update={"session_id": session_id})
        return self.decide(update)

    def has_decision(self, decision_id: str) -> bool:
        return decision_id in self._decisions

    def record_result(self, decision_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            record = self._decisions.get(decision_id)
            if record is None:
                raise PublicAPIError("UNKNOWN_DECISION", "Decision was not found.", 404)
            expected = payload.get("expected_effect") or record["selected_metadata"].get("expected_effect", {})
            observed = payload.get("observed_effect", {})
            mismatch = bool(expected) and any(observed.get(k) != v for k, v in expected.items())
            record["result"] = deepcopy(payload)
            record["effect_matches_expectation"] = not mismatch
            if mismatch:
                self._metrics["unexpected_results"] += 1
            if str(payload.get("status", "")).upper() == "SUCCESS":
                self._metrics["successful_goals"] += 1
            return {
                "decision_id": decision_id,
                "status": payload.get("status"),
                "expected_effect": expected,
                "observed_effect": observed,
                "effect_matches_expectation": not mismatch,
                "state_updated": False,
                "reason": "Reported effects remain observations until independently verified.",
            }

    def metrics(self) -> Dict[str, Any]:
        with self._lock:
            data = dict(self._metrics)
            count = max(1, data.get("decision_count", 0))
            data.setdefault("no_action_count", 0)
            data.setdefault("model_calls_avoided", 0)
            data.setdefault("small_model_routes", 0)
            data.setdefault("large_model_routes", 0)
            data["tool_routes"] = data.get("tool_count", 0)
            data["observation_routes"] = data.get("observe_count", 0)
            data.setdefault("ask_user_routes", 0)
            data.setdefault("retries_prevented", 0)
            data.setdefault("verification_requests", 0)
            data["average_decision_latency_ms"] = round(self._latency_total_ms / count, 3)
            model_calls = data.get("model_count", 0)
            data["successful_goals_per_model_call"] = (
                round(data.get("successful_goals", 0) / model_calls, 3) if model_calls else None
            )
            return data


PUBLIC_DECISION_ENGINE = AcreDecisionEngine()
