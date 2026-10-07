"""Persistent, tool-independent investigation state for multi-source work."""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional
from uuid import uuid4

from .contracts import now


EVIDENCE_STATUSES = {"PROPOSED", "OBSERVED", "CORROBORATED", "VERIFIED", "CONFLICT", "STALE", "REJECTED"}


def _identifier(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")


def normalize_value(value: float, unit: str, predicate: str) -> Dict[str, Any]:
    """Normalize comparable scalar values without semantic inference."""
    normalized_unit = unit.strip().lower().replace("earth ", "")
    number = float(value)
    if any(token in predicate.lower() for token in ("period", "duration", "time")):
        factors = {
            "s": 1.0, "sec": 1.0, "second": 1.0, "seconds": 1.0,
            "m": 60.0, "min": 60.0, "minute": 60.0, "minutes": 60.0,
            "h": 3600.0, "hr": 3600.0, "hour": 3600.0, "hours": 3600.0,
            "d": 86400.0, "day": 86400.0, "days": 86400.0,
        }
        if normalized_unit not in factors:
            raise ValueError(f"Unsupported time unit: {unit}")
        return {"value": abs(number) * factors[normalized_unit], "unit": "seconds"}
    return {"value": number, "unit": normalized_unit}


@dataclass
class EvidenceRecord:
    evidence_id: str
    subject: str
    predicate: str
    value: Any
    unit: Optional[str]
    status: str
    provenance: Dict[str, Any]
    raw: Dict[str, Any] = field(default_factory=dict)
    canonical: Dict[str, Any] = field(default_factory=dict)
    semantic_interpretation: Dict[str, Any] = field(default_factory=dict)
    evidence_text_reference: Optional[str] = None
    created_at: str = field(default_factory=now)

    def identity(self) -> str:
        payload = [self.subject.lower(), self.predicate.lower(), self.canonical or {"value":self.value,"unit":self.unit}, self.provenance.get("url")]
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


@dataclass
class EvidenceRequirement:
    subject: str
    predicate: str
    required: bool = True
    status: str = "MISSING"
    evidence_ids: List[str] = field(default_factory=list)

    @property
    def key(self) -> str:
        return f"{self.subject}.{self.predicate}"


@dataclass
class SourceVisit:
    url: str
    entity: Optional[str]
    source_class: str
    visit_count: int = 1
    evidence_added: List[str] = field(default_factory=list)
    last_frontier_delta: int = 0
    exhausted: bool = False


@dataclass
class InvestigationState:
    investigation_id: str
    goal: str
    requirements: List[EvidenceRequirement]
    aggregation: Optional[str] = None
    attribute: Optional[str] = None
    evidence: List[EvidenceRecord] = field(default_factory=list)
    entities: List[str] = field(default_factory=list)
    sources: List[Dict[str, Any]] = field(default_factory=list)
    visited_sources: List[SourceVisit] = field(default_factory=list)
    rejected_sources: List[Dict[str, Any]] = field(default_factory=list)
    open_questions: List[Dict[str, Any]] = field(default_factory=list)
    conflicts: List[Dict[str, Any]] = field(default_factory=list)
    progress: Dict[str, Any] = field(default_factory=lambda: {"frontier_updates":0,"progress_steps":0,"no_progress_steps":0,
        "consecutive_no_progress_steps":0,"model_calls_with_progress":0,"model_calls_without_progress":0})
    loop_state: Dict[str, Any] = field(default_factory=lambda: {"signatures":{},"loops_detected":0,"replans":0,"revisits_prevented":0})
    completion_state: Dict[str, Any] = field(default_factory=lambda: {"complete":False,"reason":"INCOMPLETE_EVIDENCE"})
    resume_config: Dict[str, Any] = field(default_factory=dict, repr=False)
    created_at: str = field(default_factory=now)
    updated_at: str = field(default_factory=now)

    @classmethod
    def create(cls, goal: str, subjects: Iterable[str], predicate: str, aggregation: Optional[str] = None) -> "InvestigationState":
        entities = list(dict.fromkeys(x.strip() for x in subjects if x.strip()))
        requirements = [EvidenceRequirement(x, predicate) for x in entities]
        return cls("inv_" + uuid4().hex, goal, requirements, aggregation, predicate, entities=entities)

    def coverage(self) -> Dict[str, int]:
        satisfied = sum(x.status == "SATISFIED" for x in self.requirements)
        return {"satisfied":satisfied,"total":len(self.requirements)}

    def frontier(self) -> Dict[str, Any]:
        missing = [x for x in self.requirements if x.required and x.status != "SATISFIED"]
        return {"required":len([x for x in self.requirements if x.required]),"satisfied":self.coverage()["satisfied"],
                "missing":[x.key for x in missing],"recommended_next_requirement":missing[0].key if missing else None,
                "complete":not missing and not self.conflicts}

    def requirement(self, subject: str, predicate: str) -> Optional[EvidenceRequirement]:
        return next((x for x in self.requirements if x.subject.lower() == subject.lower() and x.predicate == predicate), None)

    def add_evidence(self, record: EvidenceRecord) -> Dict[str, Any]:
        if record.status not in EVIDENCE_STATUSES:
            raise ValueError(f"Unsupported evidence status: {record.status}")
        requirement = self.requirement(record.subject, record.predicate)
        before = self.coverage()["satisfied"]
        if not requirement or record.status in {"PROPOSED", "REJECTED", "STALE"}:
            self.progress["no_progress_steps"] += 1; self.progress["consecutive_no_progress_steps"] += 1
            return {"added":False,"reason":"WRONG_OR_UNSUPPORTED_REQUIREMENT","delta":0}
        duplicate = next((x for x in self.evidence if x.identity() == record.identity()), None)
        if duplicate:
            self.progress["no_progress_steps"] += 1; self.progress["consecutive_no_progress_steps"] += 1
            return {"added":False,"reason":"DUPLICATE_EVIDENCE","delta":0,"evidence_id":duplicate.evidence_id}
        comparable = [x for x in self.evidence if x.subject.lower() == record.subject.lower() and x.predicate == record.predicate and x.status not in {"REJECTED","STALE"}]
        if any(x.canonical != record.canonical for x in comparable):
            record.status = "CONFLICT"; requirement.status = "CONFLICT"
            conflict = {"requirement":requirement.key,"evidence_ids":[x.evidence_id for x in comparable] + [record.evidence_id]}
            self.conflicts.append(conflict)
        else:
            requirement.status = "SATISFIED"
        self.evidence.append(record); requirement.evidence_ids.append(record.evidence_id)
        after = self.coverage()["satisfied"]; delta = after - before
        self.progress["frontier_updates"] += 1
        if delta > 0:
            self.progress["progress_steps"] += 1; self.progress["consecutive_no_progress_steps"] = 0
        else:
            self.progress["no_progress_steps"] += 1; self.progress["consecutive_no_progress_steps"] += 1
        self.completion_state = {"complete":self.frontier()["complete"],"reason":"EVIDENCE_COMPLETE" if self.frontier()["complete"] else "INCOMPLETE_EVIDENCE"}
        self.updated_at = now()
        return {"added":True,"delta":delta,"evidence_id":record.evidence_id,"conflict":record.status == "CONFLICT"}

    def visit_source(self, url: str, entity: Optional[str], source_class: str, evidence_ids: Optional[List[str]] = None,
                     frontier_delta: int = 0) -> SourceVisit:
        semantic = next((x for x in self.visited_sources if x.entity and entity and x.entity.lower() == entity.lower() and x.source_class == source_class), None)
        exact = next((x for x in self.visited_sources if x.url == url), None)
        visit = exact or semantic
        if visit:
            visit.visit_count += 1
            if frontier_delta == 0:
                self.loop_state["revisits_prevented"] += 1
        else:
            visit = SourceVisit(url, entity, source_class)
            self.visited_sources.append(visit)
        visit.evidence_added.extend(x for x in (evidence_ids or []) if x not in visit.evidence_added)
        visit.last_frontier_delta = frontier_delta; visit.exhausted = bool(evidence_ids) or frontier_delta == 0
        self.updated_at = now(); return visit

    def register_transition(self, current_entity: Optional[str], next_entity: str, action_type: str = "INSPECT_SOURCE") -> Dict[str, Any]:
        frontier_hash = hashlib.sha256("|".join(self.frontier()["missing"]).encode()).hexdigest()[:12]
        signature = f"{current_entity or '-'}->{next_entity}|{frontier_hash}|{action_type}"
        count = int(self.loop_state["signatures"].get(signature, 0)) + 1
        self.loop_state["signatures"][signature] = count
        loop = count >= 2
        if loop: self.loop_state["loops_detected"] += 1
        return {"signature":signature,"count":count,"loop":loop}

    def reject_satisfied(self, subject: str, reason: str = "ALREADY_SATISFIED") -> None:
        self.rejected_sources.append({"entity":subject,"reason":reason,"blocked_for_requirement":True,"at":now()})
        self.loop_state["revisits_prevented"] += 1

    def public_evidence(self) -> Dict[str, Any]:
        return {"items":[{"evidence_id":x.evidence_id,"subject":x.subject,"predicate":x.predicate,"value":x.value,"unit":x.unit,
            "status":x.status,"raw":x.raw,"canonical":x.canonical,"source":x.provenance,
            "semantic_interpretation":x.semantic_interpretation,"evidence_text_reference":x.evidence_text_reference} for x in self.evidence]}

    def public_state(self) -> Dict[str, Any]:
        return {"goal":self.goal,"investigation":{"investigation_id":self.investigation_id,
            "requirements":[asdict(x) | {"key":x.key} for x in self.requirements],"coverage":self.coverage(),
            "open_questions":self.open_questions,"conflicts":self.conflicts,"frontier":self.frontier(),"progress":self.progress,
            "loop_state":{k:v for k,v in self.loop_state.items() if k != "signatures"},"completion_state":self.completion_state,
            "visited_sources":[asdict(x) for x in self.visited_sources],"rejected_sources":self.rejected_sources}}

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "InvestigationState":
        payload = dict(data)
        payload["requirements"] = [EvidenceRequirement(**x) for x in payload.get("requirements", [])]
        payload["evidence"] = [EvidenceRecord(**x) for x in payload.get("evidence", [])]
        payload["visited_sources"] = [SourceVisit(**x) for x in payload.get("visited_sources", [])]
        return cls(**payload)


class InvestigationStore:
    def __init__(self, root: Optional[Path] = None) -> None:
        self.root = root or Path(os.environ.get("ACRE_INVESTIGATION_STORE", "results/developer_platform_v01/investigation_store"))

    def save(self, run_id: str, state: InvestigationState) -> Path:
        self.root.mkdir(parents=True, exist_ok=True)
        target = self.root / f"{run_id}.json"; temporary = self.root / f"{run_id}.{uuid4().hex}.tmp"
        temporary.write_text(json.dumps(state.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
        last_error: Optional[OSError] = None
        for attempt in range(4):
            try:
                os.replace(temporary, target)
                return target
            except PermissionError as exc:
                last_error = exc
                time.sleep(0.025 * (attempt + 1))
        try:
            temporary.unlink(missing_ok=True)
        finally:
            if last_error:
                raise last_error
        return target

    def load(self, run_id: str) -> InvestigationState:
        return InvestigationState.from_dict(json.loads((self.root / f"{run_id}.json").read_text(encoding="utf-8")))


def derive_comparison(goal: str) -> Optional[Dict[str, Any]]:
    """Transparent decomposition for common compare/list task grammar."""
    compact = " ".join(goal.replace("\n", " ").split())
    match = re.search(r"which of (.+?) has the (longest|shortest|largest|smallest|earliest|latest) ([^.]+?)(?:\.|\?| visit| return)", compact, re.I)
    if not match:
        return None
    entity_text, comparison, attribute = match.groups()
    entities = [x.strip(" ,") for x in re.split(r",|\band\b", entity_text, flags=re.I) if x.strip(" ,")]
    if len(entities) < 2:
        return None
    aggregation = "MAX" if comparison.lower() in {"longest","largest","latest"} else "MIN"
    predicate = _identifier(attribute)
    return {"entities":entities,"predicate":predicate,"attribute":attribute.strip(),"aggregation":aggregation}


def new_evidence(subject: str, predicate: str, value: float, unit: str, provenance: Dict[str, Any],
                 model: Optional[str] = None, evidence_text_reference: Optional[str] = None,
                 semantic_operation: str = "EXTRACT_ATTRIBUTE") -> EvidenceRecord:
    canonical = normalize_value(value, unit, predicate)
    return EvidenceRecord("ev_" + uuid4().hex, subject, predicate, value, unit, "OBSERVED", provenance,
        raw={"value":value,"unit":unit}, canonical=canonical,
        semantic_interpretation={"model_used":bool(model),"model":model,"operation":semantic_operation},
        evidence_text_reference=evidence_text_reference)


def new_observed_evidence(subject: str, predicate: str, value: Any, unit: Optional[str], provenance: Dict[str, Any],
                          model: Optional[str] = None, evidence_text_reference: Optional[str] = None) -> EvidenceRecord:
    """Create observed evidence for numeric or textual web attributes without treating model output as provenance."""
    canonical: Dict[str, Any]
    try:
        canonical = normalize_value(float(value), unit or "count", predicate)
    except (TypeError, ValueError):
        canonical = {"value":" ".join(str(value).split()),"unit":unit or "text"}
    return EvidenceRecord("ev_" + uuid4().hex, subject, predicate, value, unit, "OBSERVED", provenance,
        raw={"value":value,"unit":unit}, canonical=canonical,
        semantic_interpretation={"model_used":bool(model),"model":model,"operation":"EXTRACT_ATTRIBUTE"},
        evidence_text_reference=evidence_text_reference)
