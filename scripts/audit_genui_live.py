"""Replay GenUI acceptance probes against a running server; never changes app code.

Run: .venv/Scripts/python.exe scripts/audit_genui_live.py
Outputs full API evidence plus a readable expected/actual matrix in results/genui_audit/.
Acceptance probes deliberately check content independently from component selection.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


def case(id, prompt, components, *, labels=None, values=None, count=None, data=None):
    return dict(id=id, prompt=prompt, components=components, labels=labels,
                values=values, count=count, data=data)


CASES = [
    case("state_nl_delivered", "Maak een Toestandsdiagram voor orderstatus van geplaatst naar betaald, verzonden en bezorgd", ["state_diagram"], labels=["geplaatst", "betaald", "verzonden", "bezorgd"]),
    case("state_nl_lost", "Maak een Toestandsdiagram voor orderstatus van geplaatst naar betaald, verzonden en vermist", ["state_diagram"], labels=["geplaatst", "betaald", "verzonden", "vermist"]),
    case("state_en_lost", "Create a state diagram for order status from placed to paid, shipped and lost", ["state_diagram"], labels=["placed", "paid", "shipped", "lost"]),
    case("state_commas", "State diagram: placed, paid, shipped, lost", ["state_diagram"], labels=["placed", "paid", "shipped", "lost"]),
    case("state_arrows", "State diagram: placed -> paid -> shipped -> lost", ["state_diagram"], labels=["placed", "paid", "shipped", "lost"]),
    case("state_two", "State diagram: open, closed", ["state_diagram"], labels=["open", "closed"]),
    case("state_six", "State diagram: alpha, beta, gamma, delta, epsilon, zeta", ["state_diagram"], labels=["alpha", "beta", "gamma", "delta", "epsilon", "zeta"]),
    case("state_seven", "State diagram: alpha, beta, gamma, delta, epsilon, zeta, eta", ["state_diagram"], labels=["alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta"]),
    case("state_unseen", "Toestandsdiagram voor een raket: assemblage, inspectie, lancering, baanvlucht, terugkeer", ["state_diagram"], labels=["assemblage", "inspectie", "lancering", "baanvlucht", "terugkeer"]),
    case("state_de", "Erstelle ein Zustandsdiagramm: bestellt, bezahlt, versendet, verloren", ["state_diagram"], labels=["bestellt", "bezahlt", "versendet", "verloren"]),
    case("state_explicit", "State diagram with states alpha, beta, gamma, omega", ["state_diagram"], labels=["alpha", "beta", "gamma", "omega"]),
    case("state_branch", "State diagram: New -> Paid; Paid -> Shipped; Shipped -> Delivered; Shipped -> Lost", ["state_diagram"], labels=["new", "paid", "shipped", "delivered", "lost"]),
    case("state_cycle", "State diagram: Idle -> Running; Running -> Failed; Failed -> Running", ["state_diagram"], labels=["idle", "running", "failed"]),
    case("sequence_two", "Sequence diagram between Alice and Bob", ["sequence_diagram"], labels=["alice", "bob"]),
    case("sequence_three", "Sequence diagram between Webshop, Payment Gateway and Warehouse", ["sequence_diagram"], labels=["webshop", "payment gateway", "warehouse"]),
    case("sequence_messages", "Sequence diagram between Alice and Bob: Alice sends Ping to Bob, Bob replies Pong to Alice", ["sequence_diagram"], values=["Ping", "Pong"]),
    case("er_unseen", "ER diagram for Library, Book and Borrower; Library has many Books; Borrower borrows Books", ["er_diagram"], labels=["library", "book", "borrower"]),
    case("flow_steps", "Create a flowchart for onboarding: register, verify email, activate account", ["flowchart_diagram"], labels=["register", "verify email", "activate account"]),
    case("bar_nl", "Maak een staafdiagram met omzet: Noord 10, Zuid 20, West 30", ["bar_chart"], values=["Noord", "Zuid", "West", 10, 20, 30]),
    case("bar_en", "Bar chart with revenue: North 10, South 20, West 30", ["bar_chart"], values=["North", "South", "West", 10, 20, 30]),
    case("line_custom", "Line chart of temperature: Monday 12, Tuesday 18, Wednesday 9", ["line_chart"], values=["Monday", "Tuesday", "Wednesday", 12, 18, 9]),
    case("kpi_value", "Toon een KPI met omzet 12345 euro", ["kpi_card"], values=[12345]),
    case("tasks_nl", "Maak een takenlijst met bel klant, stuur factuur en controleer voorraad", ["task_list"], values=["bel klant", "stuur factuur", "controleer voorraad"]),
    case("tasks_en", "Create a task list: call customer, send invoice, check stock", ["task_list"], values=["call customer", "send invoice", "check stock"]),
    case("checklist", "Maak een boodschappen checklist met appels, peren en rijst", ["interactive_checklist"], values=["appels", "peren", "rijst"]),
    case("kanban", "Create a kanban board with columns Backlog, Doing and Released", ["kanban_board"], values=["Backlog", "Doing", "Released"]),
    case("table", "Maak een datatabel met kolommen naam en score: Ada 7, Bob 9", ["data_table"], values=["Ada", "Bob", 7, 9]),
    case("timers_two", "Maak twee timers: thee 3 minuten en oven 20 minuten", ["countdown_timer"], count=2, values=[180, 1200]),
    case("multi_explicit", "Show a bar chart and a task list", ["bar_chart", "task_list"]),
    case("chart_collision", "Maak een cirkeldiagram voor uitgaven: huur 700, eten 200, vervoer 100", ["donut_chart"], values=["huur", "eten", "vervoer", 700, 200, 100]),
]


def leaves(value):
    if isinstance(value, dict):
        return [leaf for v in value.values() for leaf in leaves(v)]
    if isinstance(value, list):
        return [leaf for v in value for leaf in leaves(v)]
    return [value]


def value_matches(expected, actual):
    if isinstance(expected, (int, float)) and not isinstance(expected, bool):
        if isinstance(actual, (int, float)) and not isinstance(actual, bool):
            return expected == actual
        # Formatting in KPI strings is valid binding; do not count title echoes.
        if isinstance(actual, str):
            return any(float(n) == expected for n in re.findall(r"(?<![\w.])-?\d+(?:\.\d+)?(?![\w.])", actual))
        return False
    return isinstance(expected, str) and isinstance(actual, str) and expected.casefold() in actual.casefold()


def run(base, out):
    out.mkdir(parents=True, exist_ok=True)
    def request(path, body=None):
        req = urllib.request.Request(base + "/api/genui/" + path,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as response:
            return json.load(response)

    evidence, rows = {}, []
    def record(spec, response, wall_ms, scope="acceptance"):
        key = spec["id"]
        evidence[key] = {"spec": spec, "response": response, "wall_ms": wall_ms}
        actual = response.get("bound_components", [])
        props = response.get("props_per_component", {})
        # Inspect rendered instances, not legacy props_per_component alone.
        nodes = [n for n in response.get("scene_graph", {}).get("nodes", {}).values()
                 if n.get("node_type") == "COMPONENT"]
        observed_props = [n.get("properties", {}) for n in nodes
                          if n.get("component_id") in spec["components"]]
        selection = set(actual) == set(spec["components"])
        checks, observed = {}, []
        if spec.get("labels") is not None:
            models = [p.get("diagram_model", {}) for p in observed_props]
            labels = [n["label"].casefold() for m in models for n in m.get("nodes", [])]
            checks["exact_labels_in_order"] = labels == [s.casefold() for s in spec["labels"]]
            observed.append("labels=" + json.dumps(labels, ensure_ascii=False))
        if spec.get("values") is not None:
            # Titles can merely echo the request, so they do not count as data binding.
            data_props = [{k: v for k, v in p.items() if k not in ("title", "description", "layout")}
                          for p in observed_props]
            vals = leaves(data_props)
            checks["explicit_values_bound"] = all(any(value_matches(v, x) for x in vals) for v in spec["values"])
            observed.append("data=" + json.dumps(data_props, ensure_ascii=False))
        if spec.get("count") is not None:
            checks["instance_count"] = len([n for n in nodes if n.get("component_id") in spec["components"]]) == spec["count"]
            observed.append("instances=" + str(len(observed_props)))
        for name, value in spec.get("extra_checks", {}).items():
            checks[name] = value
        rows.append(dict(id=key, scope=scope, prompt=spec["prompt"], expected=spec,
            actual_components=actual, selection_pass=selection, content_checks=checks,
            pass_all=selection and all(checks.values()), observed="; ".join(observed),
            reported_ms=response.get("total_latency_ms"), wall_ms=round(wall_ms, 2),
            validation=response.get("validation_state"), dag=response.get("is_valid_dag")))

    def generate(spec, scope="acceptance"):
        start = time.perf_counter()
        response = request("generate", {"prompt": spec["prompt"]})
        record(spec, response, (time.perf_counter()-start)*1000, scope)
        return response

    for spec in CASES:
        generate(spec)
        print(spec["id"], "PASS" if rows[-1]["pass_all"] else "FAIL", flush=True)
    gallery = request("scenarios")
    for sc in gallery:
        generate(dict(id="gallery_"+sc["id"], prompt=sc["prompt"],
                      components=sc["expected_components"]), "gallery_selection_only")
    catalog = request("components")
    # Check the local index separately from observed live behavior. A running server
    # may have loaded a different artifact before local changes, so label this scope.
    repo = Path(__file__).resolve().parents[1]
    local_artifacts = {}
    for rel in ["src/acre/reference_app/catalog_embeddings.npz",
                "src/acre/reference_app/component_registry.py",
                "src/acre/advanced_ui/diagram_grounding.py"]:
        file = repo / rel
        if file.exists():
            local_artifacts[rel] = hashlib.sha256(file.read_bytes()).hexdigest()
    try:
        import numpy as np
        with np.load(repo / "src/acre/reference_app/catalog_embeddings.npz") as index:
            indexed = set(index["component_ids"].tolist())
        registered = {c["id"] for c in catalog}
        coverage = dict(scope="local_index_vs_live_registry", registered_count=len(registered),
            indexed_count=len(indexed), indexed_registered_count=len(registered & indexed),
            missing_registered=sorted(registered - indexed), indexed_not_in_registry=sorted(indexed - registered))
        (out/"catalog_coverage.json").write_text(json.dumps(coverage, indent=2), encoding="utf-8")
    except ImportError:
        coverage = {"status": "not_checked_numpy_unavailable"}
    for index, comp in enumerate(catalog):
        examples = comp.get("example_queries", [])
        prompt = examples[0] if examples else "Show " + comp["title"]
        generate(dict(id="catalog_"+comp["id"], prompt=prompt,
                      components=[comp["id"]]), "catalog_selection_only")
        if index % 10 == 0:
            print("catalog", index + 1, "/", len(catalog), flush=True)

    # Patches each start from the same base scene, so there is no inter-test contamination.
    original = evidence["state_nl_delivered"]["response"]
    for key, query, expected in [
        ("patch_nl_replace", "Vervang bezorgd door vermist", ["geplaatst", "betaald", "verzonden", "vermist"]),
        ("patch_en_rename", "Rename Delivered to Lost", ["placed", "processing", "dispatched", "lost"]),
    ]:
        start = time.perf_counter()
        response = request("patch", dict(query=query, prior_graph=original["canonical_graph"], current_scene=original["scene_graph"]))
        spec = case(key, query, original["bound_components"], labels=expected)
        before = original["scene_graph"]["nodes"]
        after = response["scene_graph"]["nodes"]
        spec["extra_checks"] = {"unaffected_component_props_preserved": all(
            n.get("properties") == after.get(nid, {}).get("properties")
            for nid, n in before.items() if n.get("component_id") != "state_diagram"),
            "scene_metadata_preserved": all(
                all(n.get(field) == after.get(nid, {}).get(field)
                    for field in ("semantic_entity_ref", "data_binding", "field_provenance"))
                for nid, n in before.items() if n.get("component_id") != "state_diagram"),
            "instance_ids_preserved": set(before) == set(after)}
        record(spec, response, (time.perf_counter()-start)*1000, "patch")

    # Counterfactual comparison: a changed endpoint must change the actual graph.
    a = evidence["state_nl_delivered"]["response"]
    b = evidence["state_nl_lost"]["response"]
    def topology(r):
        model = r["props_per_component"]["state_diagram"]["diagram_model"]
        return {"nodes": model["nodes"], "edges": model["edges"]}
    counterfactual_changed = topology(a) != topology(b)
    summary = {}
    for scope in sorted({r["scope"] for r in rows}):
        group = [r for r in rows if r["scope"] == scope]
        summary[scope] = dict(total=len(group), selection_pass=sum(r["selection_pass"] for r in group),
            required_components_present=sum(set(r["expected"]["components"]).issubset(r["actual_components"]) for r in group),
            all_pass=sum(r["pass_all"] for r in group),
            content_pass=sum(bool(r["content_checks"]) and all(r["content_checks"].values()) for r in group),
            content_total=sum(bool(r["content_checks"]) for r in group))
    timings = sorted(r["wall_ms"] for r in rows)
    result = dict(timestamp_utc=datetime.now(timezone.utc).isoformat(), base_url=base,
        local_artifact_sha256=local_artifacts, local_index_coverage=coverage,
        summary=summary, counterfactual_topology_changed=counterfactual_changed,
        wall_latency_ms=dict(median=statistics.median(timings), maximum=max(timings)), rows=rows)
    (out/"evidence.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
    (out/"summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# GenUI live audit: expected vs actual", "", f"Server: {base}; UTC: {result['timestamp_utc']}", "",
        "Gallery checks only measure exact component selection; acceptance checks also measure explicit content. No aggregate claim of general accuracy.", "",
        "```json", json.dumps(summary, indent=2), "```", "",
        f"Changing bezorgd to vermist changes diagram nodes/edges: **{counterfactual_changed}**.", "",
        "| ID | Prompt | Expected | Actual | Selection | Content |", "|---|---|---|---|---|---|"]
    def cell(v):
        return str(v).replace("|", "\\|").replace("\n", " ")
    for r in rows:
        exp = r["expected"]
        detail = exp.get("labels") or exp.get("values") or exp.get("count") or "selection only"
        content = ", ".join(f"{k}: {'PASS' if v else 'FAIL'}" for k,v in r["content_checks"].items()) or "not tested"
        lines.append("| " + " | ".join(map(cell,[r["id"],r["prompt"],str(exp["components"])+"; "+str(detail),r["actual_components"],"PASS" if r["selection_pass"] else "FAIL",content]))+" |")
    lines += ["", "## Actual bound data", ""]
    for r in rows:
        if r["scope"] not in ("gallery_selection_only", "catalog_selection_only"):
            lines += [f"### {r['id']}", "", r["observed"] or str(r["actual_components"]), ""]
    (out/"matrix.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"summary": summary, "counterfactual_topology_changed":counterfactual_changed,
                      "wall_latency_ms":result["wall_latency_ms"], "output":str(out)}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--out", type=Path, default=Path("results/genui_audit/2026-10-20"))
    args = parser.parse_args()
    run(args.base_url.rstrip("/"), args.out)
