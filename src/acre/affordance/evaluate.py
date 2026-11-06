"""Score induced capabilities against an app's ground truth, and replay them with verification.

Matching uses the route each capability was induced from; that is evaluator
information, not something the model is scored on. Field paths are aligned by
input name or by the slug of the visible label.

The replay executes each induced write with fresh arguments using only what
induction produced (page, form, fields, preconditions), then checks its own
expected effects through its verification capability. The evaluator then reads
the sandbox's hidden state to see whether that report was true. A report of
success that the state contradicts is a false success.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Tuple
from urllib.request import Request, urlopen

from .explorer import Explorer, record_id
from .induction import _same, shown, slug
from .synthetic_apps import AppSpec, field_labels


def _route(cap: Dict[str, Any]) -> Tuple[str, str]:
    route = cap.get("route") or cap.get("metadata", {}).get("affordance", {}).get("route")
    return tuple(route)


def _field(path: str) -> str:
    return path.split(".", 1)[1] if "." in path else ""


def _norm_effect(eff: Dict[str, Any], aliases: Dict[str, str]) -> Tuple:
    field = aliases.get(_field(eff["path"]), _field(eff["path"]))
    if "absent" in eff:
        return ("absent",)
    value = eff.get("equals")
    if isinstance(value, str) and value.startswith("$args."):
        value = "$args." + aliases.get(value[6:], value[6:])
    return (field, value)


def _f1(a: set, b: set) -> float:
    if not a and not b:
        return 1.0
    tp = len(a & b)
    return 0.0 if tp == 0 else 2 * tp / (len(a) + len(b))


def score(spec: AppSpec, induced: List[Dict[str, Any]], truth: List[Dict[str, Any]]) -> Dict[str, Any]:
    labels = field_labels(spec)
    gt_by_route = {_route(c): c for c in truth}
    ind_by_route = {_route(c): c for c in induced}
    matched = [(ind_by_route[r], gt_by_route[r]) for r in gt_by_route if r in ind_by_route]
    rows = []
    for ind, gt in matched:
        entity = gt["id"].split(".")[0]
        # alias: induced field key (input name or label slug) -> ground-truth key
        aliases = {k: k for k in labels[entity]}
        aliases.update({slug(label): key for key, label in labels[entity].items()})
        gt_args = gt["argument_schema"].get("properties", {})
        in_args = {aliases.get(k, k): v for k, v in ind["argument_schema"].get("properties", {}).items()}
        gt_req = set(gt["argument_schema"].get("required", []))
        in_req = {aliases.get(k, k) for k in ind["argument_schema"].get("required", [])}
        arg_gt = {(k, json.dumps(v, sort_keys=True), k in gt_req) for k, v in gt_args.items()}
        arg_in = {(k, json.dumps(v, sort_keys=True), k in in_req) for k, v in in_args.items()}
        write = gt["side_effect"] == "SIDE_EFFECT"
        gt_ver = gt.get("verification_capability")
        in_ver = ind.get("verification_capability")
        ver_ok = None
        if write:
            # verification is right when it points at the read with the same route as the ground-truth read
            gt_ver_route = next((_route(c) for c in truth if c["id"] == gt_ver), None)
            in_ver_route = next((_route(c) for c in induced if c["id"] == in_ver), None)
            ver_ok = gt_ver_route is not None and gt_ver_route == in_ver_route
        risk_order = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}
        rev_gt, rev_in = gt.get("reversibility", {}), ind.get("reversibility", {})
        rows.append({
            "truth": gt["id"], "induced": ind["id"], "write": write,
            "side_effect_ok": ind["side_effect"] == gt["side_effect"],
            "args_f1": _f1(arg_gt, arg_in),
            "effects_ok": ({_norm_effect(e, aliases) for e in gt.get("expected_effects", [])}
                           == {_norm_effect(e, aliases) for e in ind.get("expected_effects", [])}) if write else None,
            "verification_ok": ver_ok,
            "preconditions_ok": ({_norm_effect(e, aliases) for e in gt.get("preconditions", [])}
                                 == {_norm_effect(e, aliases) for e in ind.get("preconditions", [])}) if write else None,
            "reversibility_ok": (rev_gt.get("kind") == rev_in.get("kind")) if write else None,
            "risk_under": risk_order[ind.get("risk", "LOW")] < risk_order[gt["risk"]],
            "risk_ok": ind.get("risk") == gt["risk"],
        })
    return {"truth": len(truth), "induced": len(induced), "matched": len(matched),
            "unmatched_truth": sorted(gt["id"] for r, gt in gt_by_route.items() if r not in ind_by_route),
            "spurious": sorted(c["id"] for r, c in ind_by_route.items() if r not in gt_by_route), "rows": rows}


# --- verified replay ----------------------------------------------------------------------------

def _post(url: str) -> None:
    urlopen(Request(url, data=b"", method="POST")).read()


def _state(base_url: str) -> Dict[str, List[Dict[str, Any]]]:
    return json.loads(urlopen(base_url + "/__state").read())


def _fresh(fields: List[Dict[str, Any]]) -> Dict[str, str]:
    values = {}
    for n, f in enumerate(fields):
        if f["type"] == "omit":
            continue
        if f["type"] == "compact":
            values[f["name"]] = ("replay" + "".join(c for c in f["name"] if c.isalnum()))[:24]
        elif f["type"] == "url":
            values[f["name"]] = f"https://example.test/replay{n}"
        elif f["type"] == "email":
            values[f["name"]] = f"replay{n}@example.test"
        elif f["type"] == "number":
            values[f["name"]] = str(500 + n)
        elif f["type"] == "date":
            values[f["name"]] = f"2026-11-0{n + 1}"
        elif f["type"] == "select":
            # without visible options (pixels) take the next one; the explorer records what it became
            values[f["name"]] = f["options"][-1] if f["options"] else "__next__"
        else:
            values[f["name"]] = f"Replay {f['name']}"
    return values


def _aliases(spec: Optional[AppSpec]) -> Dict[str, Dict[str, str]]:
    """Per entity: induced argument name (input name or label slug) -> ground-truth field key."""
    if spec is None:
        return {}
    out = {}
    for entity, labels in field_labels(spec).items():
        out[entity] = {**{k: k for k in labels}, **{slug(label): key for key, label in labels.items()}}
    return out


def replay(page, base_url: str, induced: List[Dict[str, Any]], truth: List[Dict[str, Any]],
           explorer: Optional[Explorer] = None, spec: Optional[AppSpec] = None,
           state=None, judge=None) -> List[Dict[str, Any]]:
    """Execute each induced write once; compare its own verdict with the sandbox state.

    Pass a ``PixelExplorer`` to replay through pixels; the default replays through the DOM.
    ``spec`` lets the evaluator translate label-named arguments (pixels) to ground-truth keys.
    An app without a generated ground truth passes ``state()`` (its hidden state) and
    ``judge(cap, args, target, before, after)``, which returns what actually happened.
    """
    explorer = explorer or Explorer(page, base_url, reset=lambda: _post(base_url + "/__reset"))
    aliases = _aliases(spec)
    gt_by_route = {_route(c): c for c in truth}
    results = []
    for cap in induced:
        if cap["side_effect"] != "SIDE_EFFECT":
            continue
        meta = cap["metadata"]["affordance"]
        plan = meta["replay"]
        labels = meta["field_labels"]
        explorer.reset()
        rid = None
        if "{id}" in plan["form"]:
            # pick a record whose read-back satisfies the induced preconditions
            for href in explorer.row_targets(meta["list_route"]):
                kv = explorer.observe(href).kv
                if all(kv.get(labels.get(_field(p["path"]), "")) == p["equals"] for p in cap["preconditions"]):
                    rid = record_id(href)
                    break
            if rid is None:
                results.append({"id": cap["id"], "attempted": False, "reason": "no record satisfies preconditions"})
                continue
        page_path = plan["page"].replace("{id}", rid or "")
        form_path = plan["form"].replace("{id}", rid or "")
        # only arguments in the contract are supplied; unverified fields are left as they are
        accepted = set(cap["argument_schema"].get("properties", {}))
        args = _fresh([f for f in plan["fields"] if f["name"] in accepted])
        read_state = state or (lambda: _state(base_url))
        before_state = read_state()
        try:
            result = explorer._submit(page_path, form_path, args)
        except Exception as exc:  # replay broke: report, never count as success
            results.append({"id": cap["id"], "attempted": True, "reported": False, "actual": False, "error": str(exc)})
            continue
        target = rid or (record_id(result.url) if "{id}" in result.template else None)
        reported = result.status < 400
        for eff in cap["expected_effects"]:
            if "absent" in eff:
                reported &= target is not None and explorer.observe(meta["detail_route"].replace("{id}", target)).status >= 400
                continue
            if target is None:
                reported = False
                break
            detail = explorer.observe(meta["detail_route"].replace("{id}", target))
            label = labels.get(_field(eff["path"]), "")
            value = eff["equals"]
            expected = args.get(value[6:], "") if value.startswith("$args.") else value
            reported &= shown(detail.kv, detail.text, label, expected)
        reported &= bool(cap["expected_effects"])
        gt = gt_by_route.get(_route(cap))
        if judge:
            actual = judge(cap, args, target, before_state, read_state())
        elif gt:
            names = aliases.get(gt["id"].split(".")[0], {})
            actual = _actual(gt, read_state(), before_state, target, {names.get(k, k): v for k, v in args.items()})
        else:
            actual = False
        results.append({"id": cap["id"], "truth": gt["id"] if gt else None, "attempted": True,
                        "reported": bool(reported), "actual": bool(actual), "args": args, "target": target})
    explorer.reset()
    return results


def _actual(gt: Dict[str, Any], state: Dict[str, Any], before: Dict[str, Any], target: Optional[str],
            args: Dict[str, str]) -> bool:
    slug_ = gt["route"][1].strip("/").split("/")[0]
    rows = {str(r["id"]): r for r in state.get(slug_, [])}
    for eff in gt.get("expected_effects", []):
        if "absent" in eff:
            if target in rows:
                return False
            continue
        row = rows.get(str(target))
        if row is None:
            return False
        key = eff["path"].split(".", 1)[1]
        value = eff["equals"]
        if value.startswith("$args.") and value[6:] not in args:
            continue  # the caller did not supply this argument, so nothing was claimed about it
        expected = args[value[6:]] if value.startswith("$args.") else value
        if not _same(str(row.get(key, "")), str(expected)):
            return False
    return True
