"""Turn an exploration trace into proposed ``PlatformCapability`` records.

Every field is derived from what the explorer observed: pages that list
records become ``.list`` reads, pages with label/value pairs become ``.get``
reads, and each POST form becomes a write whose effects come from comparing
read-backs before and after the sandbox experiments. Nothing here knows the
app's ground truth.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

from .explorer import ExplorationTrace, Observation, WriteExperiment, record_id, template

NUMBER = re.compile(r"-?\d+(\.\d+)?")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_") or "item"


def _value_schema(values: List[str]) -> Dict[str, Any]:
    values = [v for v in values if v != ""]
    if values and all(NUMBER.fullmatch(v) for v in values):
        return {"type": "number"}
    if values and all(DATE.fullmatch(v) for v in values):
        return {"type": "string", "format": "date"}
    if values and all(EMAIL.fullmatch(v) for v in values):
        return {"type": "string", "format": "email"}
    if values and all(re.fullmatch(r"[A-Z][A-Z_]+", v) for v in values):
        return {"type": "string", "enum": sorted(set(values))}
    return {"type": "string"}


def _field_schema(f: Dict[str, Any]) -> Dict[str, Any]:
    kind = f["type"]
    if kind == "number":
        return {"type": "number"}
    if kind == "email":
        return {"type": "string", "format": "email"}
    if kind == "date":
        return {"type": "string", "format": "date"}
    if kind == "select":
        return {"type": "string", "enum": list(f["options"])}
    return {"type": "string"}


_OCR_CONFUSIONS = str.maketrans({"l": "1", "i": "1", "|": "1", "o": "0"})


def _canon(text: str) -> str:
    """Canonical form for comparing typed values with read-backs: case, spaces and OCR look-alikes."""
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text)).lower().translate(_OCR_CONFUSIONS)


def shown(kv: Optional[Dict[str, str]], text: str, label: str, submitted: str) -> bool:
    """Did a typed value come back? Under its label, or for a field shown without one (a heading,
    say) anywhere on the screen. Only values long enough not to appear there by accident count."""
    if kv and label in kv:
        return _same(kv[label], submitted)
    return len(submitted or "") >= 6 and _canon(submitted) in _canon(text or "")


def _same(observed: Optional[str], submitted: str) -> bool:
    if observed is None:
        return False
    if NUMBER.fullmatch(observed or "") and NUMBER.fullmatch(submitted or ""):
        return float(observed) == float(submitted)
    return _canon(observed) == _canon(submitted)


class _Entity:
    def __init__(self, list_tpl: str, detail_tpl: str, title: str):
        self.list_tpl = list_tpl
        self.detail_tpl = detail_tpl
        self.name = slug(title) if title else slug(list_tpl.rstrip("/").split("/")[-1])
        self.labels: Dict[str, str] = {}  # visible label -> field key

    def key(self, label: str) -> str:
        return self.labels.get(label, slug(label))


def induce(trace: ExplorationTrace) -> List[Dict[str, Any]]:
    by_tpl: Dict[str, List[Observation]] = defaultdict(list)
    for obs in trace.pages:
        by_tpl[obs.template].append(obs)

    # entities: a list page whose rows link to a detail page with label/value pairs
    entities: Dict[str, _Entity] = {}
    for tpl, pages in by_tpl.items():
        targets = [template(r["href"]) for p in pages for r in p.rows if r.get("href")]
        for detail_tpl in set(targets):
            # one row linking somewhere is not a list, unless the path says it belongs to this one;
            # of several lists, the one the path says it belongs to
            parent = tpl != "/" and detail_tpl.startswith(tpl.rstrip("/") + "/")
            if (targets.count(detail_tpl) < 2 and not parent) or not any(p.kv for p in by_tpl.get(detail_tpl, [])):
                continue
            if detail_tpl not in entities or parent:
                entities[detail_tpl] = _Entity(tpl, detail_tpl, pages[0].title)

    def entity_for(path_tpl: str) -> Optional[_Entity]:
        for ent in entities.values():
            root = ent.list_tpl.rstrip("/")
            if path_tpl == root or path_tpl.startswith(root + "/"):
                return ent
        return None

    # field keys: labels on forms map to input names (DOM oracle in phase 0)
    for pages in by_tpl.values():
        for p in pages:
            ent = entity_for(p.template)
            for form in p.forms:
                for f in form["fields"]:
                    if ent and f["label"] and f["name"]:
                        ent.labels[f["label"]] = f["name"]

    caps: List[Dict[str, Any]] = []
    for ent in entities.values():
        details = by_tpl[ent.detail_tpl]
        labels = list(dict.fromkeys(label for p in details for label in p.kv))
        out = {ent.key(label): _value_schema([p.kv.get(label, "") for p in details]) for label in labels}
        field_labels = {ent.key(label): label for label in labels}
        caps.append({"id": f"{ent.name}.list", "description": f"List {ent.name}", "side_effect": "READ_ONLY",
                     "argument_schema": {}, "output_schema": out, "risk": "LOW",
                     "metadata": {"affordance": {"status": "PROPOSED", "confidence": 1.0, "route": ["GET", ent.list_tpl],
                                                 "field_labels": field_labels}}})
        caps.append({"id": f"{ent.name}.get", "description": f"Read one {ent.name}", "side_effect": "READ_ONLY",
                     "argument_schema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]},
                     "output_schema": out, "authoritative_for": [f"{ent.name}.{k}" for k in out], "risk": "LOW",
                     "metadata": {"affordance": {"status": "PROPOSED", "confidence": 1.0, "route": ["GET", ent.detail_tpl],
                                                 "field_labels": field_labels}}})

    groups: Dict[str, List[WriteExperiment]] = defaultdict(list)
    for exp in trace.experiments:
        groups[exp.form_template].append(exp)

    writes: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
    for form_tpl, exps in groups.items():
        ent = entity_for(form_tpl)
        if ent is None:
            continue
        cap, facts = _induce_write(ent, form_tpl, exps, by_tpl, trace.experiments)
        # an action nothing was seen to come of is not a capability
        if cap is not None and cap["side_effect"] == "SIDE_EFFECT":
            writes.append((cap, facts))

    # reversibility needs all writes of the entity
    for cap, facts in writes:
        cap["reversibility"] = _reversibility(cap, facts, writes)
        caps.append(cap)
    return caps


def _induce_write(ent: _Entity, form_tpl: str, exps: List[WriteExperiment], by_tpl: Dict[str, List[Observation]],
                  experiments: List[WriteExperiment]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any]]:
    valid = [e for e in exps if e.run.startswith("valid") and e.result_status < 400]
    invalid = [e for e in exps if e.run == "invalid-empty"]
    if not valid:
        return None, {}
    first = valid[0]
    fields = first.fields
    checks: List[bool] = [len(valid) == len([e for e in exps if e.run.startswith("valid")])]

    def keys(rows) -> set:
        # a row is known by its link target (DOM) or by its visible link text (pixels)
        return {r.get("href") or r.get("key") for r in (rows or []) if r.get("href") or r.get("key")}

    def removed(e: WriteExperiment) -> bool:
        return e.record is not None and e.detail_after_status == 404 and bool(keys(e.list_before) - keys(e.list_after))

    def created(e: WriteExperiment) -> bool:
        return e.created_record is not None and len(keys(e.list_after)) > len(keys(e.list_before))

    if all(removed(e) for e in valid):
        kind = "delete"
    elif all(created(e) for e in valid):
        kind = "create"
    else:
        kind = "change"

    effects: List[Dict[str, Any]] = []
    arg_fields = {f["name"] for f in fields}
    if kind == "delete":
        effects = [{"path": ent.name, "absent": "$args.id"}]
    else:
        for f in fields:
            label = f["label"]
            hits = [shown(e.detail_after, e.detail_after_text, label, e.args.get(f["name"], "")) for e in valid]
            if hits and all(hits):
                effects.append({"path": f"{ent.name}.{f['name']}", "equals": f"$args.{f['name']}"})
        if kind == "change":
            # changes outside the submitted fields that land on the same value every run
            labels = set().union(*[set((e.detail_after or {})) for e in valid])
            for label in sorted(labels):
                key = ent.key(label)
                if key in arg_fields:
                    continue
                afters = [(e.detail_after or {}).get(label) for e in valid]
                befores = [(e.detail_before or {}).get(label) for e in valid]
                if all(a is not None and a != b for a, b in zip(afters, befores)) and len(set(afters)) == 1:
                    effects.append({"path": f"{ent.name}.{key}", "equals": afters[0]})
    side_effect = "SIDE_EFFECT" if (effects or kind != "change") else "READ_ONLY"
    if kind == "change" and not effects:
        checks.append(False)

    required = {f["name"] for f in fields if f["required"]}
    for e in invalid:
        checks.append(bool(e.alerts))
        for f in fields:
            if any(f["label"] and f["label"].lower() in a.lower() for a in e.alerts):
                required.add(f["name"])
    # an argument belongs to the contract only if its effect was observed; anything else could be
    # silently dropped by the app while the capability still reports success
    unverified = []
    if kind == "change" or (kind == "create" and any(e.get("equals", "").startswith("$args.") for e in effects)):
        effect_args = {e["equals"][6:] for e in effects if e.get("equals", "").startswith("$args.")}
        unverified = [f["name"] for f in fields if f["name"] not in effect_args]
    props = {}
    for f in fields:
        if f["name"] in unverified:
            continue
        schema = _field_schema(f)
        if schema.get("enum") == []:
            # options of a closed list are not visible; use the values seen for this label elsewhere
            seen = {p.kv.get(f["label"]) for p in by_tpl.get(ent.detail_tpl, [])} - {None, ""}
            seen |= {e.args.get(f["name"]) for e in valid} - {None, ""}
            schema = {"type": "string", "enum": sorted(seen)}
        props[f["name"]] = schema
    req = [f["name"] for f in fields if f["name"] in required and f["name"] in props]
    if "{id}" in form_tpl:
        props = {"id": {"type": "string"}, **props}
        req = ["id", *req]

    preconditions = _preconditions(ent, form_tpl, first.page_template, by_tpl, experiments)
    if kind == "delete":
        verb = "delete"
    elif kind == "create":
        verb = "create"
    elif any(e["equals"].startswith("$args.") for e in effects):
        verb = "update"
    else:
        verb = slug(first.submit)
    risk = "HIGH" if kind == "delete" or any(e.risk == "HIGH" for e in exps) else "MEDIUM"
    detail_cap = f"{ent.name}.get"
    cap = {
        "id": f"{ent.name}.{verb}",
        "description": f"{first.submit} ({ent.name})",
        "side_effect": side_effect,
        "argument_schema": {"type": "object", "properties": props, "required": req},
        "preconditions": preconditions,
        "expected_effects": effects,
        "verification_capability": f"{ent.name}.list" if kind == "delete" else detail_cap,
        "risk": risk,
        "metadata": {"affordance": {
            "status": "PROPOSED",
            "confidence": round(sum(checks) / len(checks), 2) if checks else 0.5,
            # evaluator-only: the request the action sent (equals form_tpl when the DOM is visible)
            "route": ["POST", next((e.observed_route for e in valid if e.observed_route), form_tpl)],
            "evidence": [f"{e.run}:{e.result_template}:{e.result_status}" for e in exps],
            "unverified_arguments": unverified,
            "replay": {"page": first.page_template, "form": form_tpl,
                       "fields": [{"name": f["name"], "label": f["label"], "type": f["type"], "options": f["options"]}
                                  for f in fields]},
            "field_labels": {**{ent.key(lbl): lbl for p in by_tpl.get(ent.detail_tpl, []) for lbl in p.kv},
                             **{f["name"]: f["label"] for f in fields}},
            "list_route": ent.list_tpl, "detail_route": ent.detail_tpl,
        }},
    }
    return cap, {"kind": kind}


def _preconditions(ent: _Entity, form_tpl: str, page_tpl: str, by_tpl: Dict[str, List[Observation]],
                   experiments: List[WriteExperiment]) -> List[Dict[str, Any]]:
    """A form that appears on some records only: find the one field value that predicts it.

    Samples are the crawled detail pages plus every read-back taken after a sandbox experiment,
    so a field that only coincides with the real condition in the seed data is ruled out once an
    experiment changes one without the other.
    """
    if page_tpl != ent.detail_tpl:
        return []
    samples = [(p.kv, [template(f["action"]) for f in p.forms]) for p in by_tpl.get(page_tpl, [])]
    samples += [(e.detail_after, e.detail_after_forms) for e in experiments
                if e.detail_after and e.form_template.startswith(ent.list_tpl.rstrip("/") + "/")]
    if len(samples) < 2:
        return []
    present = [form_tpl in forms for _, forms in samples]
    if all(present):
        return []
    labels = set().union(*[set(kv) for kv, _ in samples])
    crawled = by_tpl.get(page_tpl, [])
    candidates = []
    for label in sorted(labels):
        values = {kv.get(label) for (kv, _), here in zip(samples, present) if here}
        if len(values) != 1:
            continue
        value = next(iter(values))
        # a field with a distinct value per record (a name, an e-mail) predicts any one record trivially
        cardinality = len({p.kv.get(label) for p in crawled})
        if len(crawled) > 1 and cardinality >= len(crawled):
            continue
        if all((kv.get(label) == value) == here for (kv, _), here in zip(samples, present)):
            candidates.append((cardinality, label, value))
    if not candidates:
        return []
    _, label, value = min(candidates)
    return [{"path": f"{ent.name}.{ent.key(label)}", "equals": value}]


def _reversibility(cap: Dict[str, Any], facts: Dict[str, Any], writes) -> Dict[str, Any]:
    entity = cap["id"].split(".")[0]
    siblings = [c for c, _ in writes if c["id"].split(".")[0] == entity and c is not cap]
    kind = facts.get("kind")
    if kind == "delete":
        return {"kind": "IRREVERSIBLE"}
    if kind == "create":
        undo = next((c for c, f in writes if f.get("kind") == "delete" and c["id"].split(".")[0] == entity), None)
        return {"kind": "COMPENSATABLE", "via": undo["id"]} if undo else {"kind": "IRREVERSIBLE"}
    if any(e.get("equals", "").startswith("$args.") for e in cap["expected_effects"]):
        return {"kind": "COMPENSATABLE", "via": cap["id"]}
    # a state change is undone by a sibling whose precondition is this effect and whose effect is this precondition
    for pre in cap["preconditions"]:
        for eff in cap["expected_effects"]:
            for other in siblings:
                if ({"path": eff["path"], "equals": eff.get("equals")} in other["preconditions"]
                        and {"path": pre["path"], "equals": pre["equals"]} in other["expected_effects"]):
                    return {"kind": "COMPENSATABLE", "via": other["id"]}
    return {"kind": "IRREVERSIBLE"}
