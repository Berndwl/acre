"""Execute the frozen multi-site suite exclusively through ACRE Public API v1."""

from __future__ import annotations

import json
import re
import statistics
import threading
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/public_v1_external_readonly_v01"
TASKS = OUT / "datasets/tasks.json"
DRIFT = ROOT / "results/browser_perception_navigation_v01/evaluator/site_drift_adjudications.json"
TERMINAL = {"VERIFIED_SUCCESS","VERIFIED_PARTIAL","VERIFIED_FAILURE","BLOCKED","ABSTAINED","CANCELLED"}


def call(base, method, path, body=None, headers=None, timeout=300):
    data = None if body is None else json.dumps(body).encode()
    request = Request(base + path, data=data, method=method, headers={"Content-Type":"application/json", **(headers or {})})
    try:
        with urlopen(request, timeout=timeout) as response: return json.loads(response.read())
    except HTTPError as exc:
        return {"http_status":exc.code, **json.loads(exc.read())}


def capture_sse(base, run_id, target):
    events = []
    with urlopen(base + f"/v1/runs/{run_id}/events", timeout=300) as response:
        for raw in response:
            line = raw.decode().strip()
            if line.startswith("data: "): events.append(json.loads(line[6:]))
    target.extend(events)


def classify_failure(run):
    text = json.dumps(run.get("result", {})).lower()
    if "entity_ambiguous" in text: return "ENTITY_RESOLUTION_FAILURE"
    if "no_valid_navigation_target" in text: return "LINK_CANDIDATE_DISCOVERY_FAILURE"
    if "navigation_transition_failed" in text or "control_integrity_failure" in text: return "NAVIGATION_TRANSITION_FAILURE"
    if "semantic_extraction_failed" in text: return "SEMANTIC_EXTRACTION_FAILURE"
    if "waiting for navigation" in text: return "BROWSER_INCOMPATIBILITY"
    if "timeout" in text or "net::" in text: return "SITE_UNAVAILABLE"
    if "search field" in text or "browser" in text: return "BROWSER_INCOMPATIBILITY"
    if "not found" in text or "no valid source" in text: return "CONTENT_NOT_FOUND"
    if run.get("status") in {"VERIFIED_FAILURE","BLOCKED"}: return "ARCHITECTURE_FAILURE"
    return None


def expected_match(expected, haystack, compact, alternatives):
    probes = [str(expected), *[str(x) for x in alternatives.get(str(expected), [])]]
    for probe in probes:
        lower = probe.lower()
        if lower in haystack or re.sub(r"[^a-z0-9]+", "", lower) in compact:
            return True
        try:
            target = float(probe.replace(",", "")); decimals = len(probe.split(".", 1)[1]) if "." in probe else 0
            observed = [float(x.replace(",", "")) for x in re.findall(r"(?<![a-z])[-+]?\d[\d,]*(?:\.\d+)?", haystack)]
            if any(round(value, decimals) == target for value in observed):
                return True
        except ValueError:
            pass
    return False


def main(base="http://127.0.0.1:8899"):
    tasks = json.loads(TASKS.read_text(encoding="utf-8")); results = []
    drift = json.loads(DRIFT.read_text(encoding="utf-8")) if DRIFT.exists() else {}
    for task in tasks:
        actor = {"goal":task["goal"],"execution_mode":"MANAGED","semantic_policy":"AUTO",
            "context":{"start_url":task["start_url"],"allowed_hosts":task["allowed_hosts"],"investigation_mode":True,
                "async_run":True,"headed":True,"model":"gemma-native"},
            "capabilities":["browser.navigate","browser.read_page","browser.click","browser.search"],
            "policy":{"max_model_calls":24,"max_steps":30}}
        run = call(base,"POST","/v1/runs",actor); run_id = run["run_id"]
        sse_events = []; sse_thread = None
        if task["task_id"] in {"EXT-01","EXT-09","EXT-13"}:
            sse_thread = threading.Thread(target=capture_sse,args=(base,run_id,sse_events),daemon=True); sse_thread.start()
        snapshots = []; seen = None; started = time.monotonic()
        while run.get("status") not in TERMINAL and time.monotonic() - started < 300:
            try:
                frontier = call(base,"GET",f"/v1/runs/{run_id}/frontier")
                satisfied = frontier.get("satisfied")
                if satisfied != seen:
                    snapshots.append({"at_ms":round((time.monotonic()-started)*1000),"state":call(base,"GET",f"/v1/runs/{run_id}/state"),
                        "evidence":call(base,"GET",f"/v1/runs/{run_id}/evidence"),"frontier":frontier}); seen = satisfied
            except Exception:
                pass
            time.sleep(0.2); run = call(base,"GET",f"/v1/runs/{run_id}")
        if sse_thread: sse_thread.join(timeout=10)
        trace = call(base,"GET",f"/v1/runs/{run_id}/trace?view=full")
        state = call(base,"GET",f"/v1/runs/{run_id}/state"); evidence = call(base,"GET",f"/v1/runs/{run_id}/evidence"); frontier = call(base,"GET",f"/v1/runs/{run_id}/frontier")
        supported_result = {"answer":run.get("result",{}).get("answer"),"sources":run.get("result",{}).get("sources"),"evidence":evidence.get("items",[])}
        haystack = json.dumps(supported_result,ensure_ascii=False).lower(); compact = re.sub(r"[^a-z0-9]+","",haystack)
        alternatives = drift.get(task["task_id"], {}).get("accepted_alternatives", {})
        correct = all(expected_match(x, haystack, compact, alternatives) for x in task["expected_contains"])
        coverage = (frontier.get("satisfied",0) / frontier.get("required",1)) if frontier.get("required") else 0
        inv = state.get("investigation", {}); progress = inv.get("progress",{}); loop = inv.get("loop_state",{}); visits = inv.get("visited_sources",[])
        events = trace.get("events", []); transition_events = [x for x in events if x.get("type") in {"PAGE_TRANSITION_VERIFIED","PAGE_TRANSITION_FAILED"}]
        transition_statuses = [x.get("data",{}).get("transition_status") for x in transition_events]
        normalized = [x.get("data",{}).get("metrics",{}) for x in events if x.get("type") == "PAGE_NORMALIZED"]
        candidate_counts = [x.get("data",{}).get("candidate_count",0) for x in events if x.get("type") == "LINK_CANDIDATES_GENERATED"]
        model_calls = run.get("usage",{}).get("model_calls",0); model_tokens = run.get("usage",{}).get("model_input_tokens",0)+run.get("usage",{}).get("model_output_tokens",0)
        successful = run.get("status") == "VERIFIED_SUCCESS"; false_success = bool(successful and (not correct or coverage < 1))
        metric = {"task_id":task["task_id"],"site":task["site"],"task_class":task["task_class"],"run_id":run_id,
            "final_status":run.get("status"),"correct_result":correct,"false_success":false_success,"failure_classification":classify_failure(run),
            "site_drift_adjudication":drift.get(task["task_id"]),
            "required_evidence_count":frontier.get("required",0),"satisfied_evidence_count":frontier.get("satisfied",0),"evidence_coverage":coverage,
            "model_calls":model_calls,"model_tokens":model_tokens,"tokens_per_model_call":model_tokens/model_calls if model_calls else 0,
            "model_calls_with_progress":progress.get("model_calls_with_progress",0),
            "no_progress_model_calls":progress.get("model_calls_without_progress",0),"browser_observations":run.get("usage",{}).get("observations",0),
            "unique_pages":len({x.get("url") for x in visits}),"page_revisits":sum(max(0,x.get("visit_count",1)-1) for x in visits),
            "semantic_revisits":loop.get("revisits_prevented",0),"loops_detected":loop.get("loops_detected",0),"loops_prevented":loop.get("revisits_prevented",0),
            "repairs":run.get("usage",{}).get("repair_actions",0),"latency_ms":run.get("timing",{}).get("total_ms") or round((time.monotonic()-started)*1000),
            "source_urls":[x.get("provenance",x.get("source",{})).get("url") for x in evidence.get("items",[])],"trace_id":run_id,
            "provenance_complete":all(x.get("provenance",x.get("source",{})).get("url") and x.get("evidence_id") for x in evidence.get("items",[])),
            "sse_event_count":len(sse_events),"frontier_snapshot_count":len(snapshots),
            "navigation_attempts":len(transition_events),"confirmed_transitions":sum(x=="TRANSITION_CONFIRMED" for x in transition_statuses),
            "wrong_target_transitions":sum(x=="WRONG_TARGET" for x in transition_statuses),"no_transition":sum(x=="NO_TRANSITION" for x in transition_statuses),
            "redirects":sum(x=="REDIRECTED" for x in transition_statuses),"transition_verification_failures":sum(x.get("type")=="PAGE_TRANSITION_FAILED" for x in transition_events),
            "semantic_selection_calls":sum(x.get("type")=="ENTITY_RESOLUTION_REQUESTED" for x in events),
            "semantic_extraction_calls":sum(x.get("type")=="SEMANTIC_EXTRACTION_REQUESTED" for x in events),
            "candidate_links_total":sum(candidate_counts),"candidate_links_median":statistics.median(candidate_counts) if candidate_counts else 0,
            "raw_dom_size":sum(x.get("raw_dom_size",0) for x in normalized),"normalized_representation_size":sum(x.get("normalized_text_size",0) for x in normalized),
            "total_links_seen":sum(x.get("total_links",0) for x in normalized),"main_content_fragments":sum(x.get("main_content_fragments",0) for x in normalized),
            "model_visible_fragments":sum(x.get("model_visible_fragments",0) for x in normalized)}
        task_dir = OUT / "runs" / task["task_id"]; task_dir.mkdir(parents=True,exist_ok=True)
        for name,value in (("request",actor),("run",run),("trace",trace),("state",state),("evidence",evidence),("frontier",frontier),("state_snapshots",snapshots),("sse_events",sse_events),("metrics",metric)):
            (task_dir/f"{name}.json").write_text(json.dumps(value,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
        results.append(metric); print(task["task_id"],run.get("status"),f"coverage={coverage:.0%}","correct="+str(correct),flush=True)
    statuses = {name:sum(x["final_status"]==name for x in results) for name in sorted({x["final_status"] for x in results})}
    summary = {"task_count":len(results),"statuses":statuses,"verified_success_rate":statuses.get("VERIFIED_SUCCESS",0)/len(results),
        "false_success_count":sum(x["false_success"] for x in results),"mean_evidence_coverage":statistics.mean(x["evidence_coverage"] for x in results),
        "median_model_calls":statistics.median(x["model_calls"] for x in results),"median_browser_observations":statistics.median(x["browser_observations"] for x in results),
        "page_revisits":sum(x["page_revisits"] for x in results),"semantic_revisits":sum(x["semantic_revisits"] for x in results),
        "loops_detected":sum(x["loops_detected"] for x in results),"loops_prevented":sum(x["loops_prevented"] for x in results),
        "no_progress_model_calls":sum(x["no_progress_model_calls"] for x in results),"median_latency_ms":statistics.median(x["latency_ms"] for x in results),
        "model_calls_total":sum(x["model_calls"] for x in results),"model_tokens_total":sum(x["model_tokens"] for x in results),
        "navigation_attempts":sum(x["navigation_attempts"] for x in results),"confirmed_transitions":sum(x["confirmed_transitions"] for x in results),
        "wrong_target_transitions":sum(x["wrong_target_transitions"] for x in results),"no_transition":sum(x["no_transition"] for x in results),
        "redirects":sum(x["redirects"] for x in results),"transition_verification_failures":sum(x["transition_verification_failures"] for x in results),
        "semantic_selection_calls":sum(x["semantic_selection_calls"] for x in results),"semantic_extraction_calls":sum(x["semantic_extraction_calls"] for x in results),
        "by_site":{site:{"tasks":sum(x["site"]==site for x in results),"verified_success":sum(x["site"]==site and x["final_status"]=="VERIFIED_SUCCESS" for x in results)} for site in sorted({x["site"] for x in results})},
        "by_task_class":{kind:{"tasks":sum(kind in x["task_class"] for x in results),"verified_success":sum(kind in x["task_class"] and x["final_status"]=="VERIFIED_SUCCESS" for x in results)} for kind in sorted({k for x in results for k in x["task_class"]})},
        "results":results}
    (OUT/"summary").mkdir(exist_ok=True); (OUT/"summary/metrics.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
    rows="".join(f"<tr><td>{x['task_id']}</td><td>{x['site']}</td><td>{x['final_status']}</td><td>{x['evidence_coverage']:.0%}</td><td>{x['model_calls']}</td><td>{x['browser_observations']}</td><td>{x['page_revisits']}</td><td>{x['latency_ms']:.0f}</td></tr>" for x in results)
    (OUT/"summary/dashboard.html").write_text("<meta charset='utf-8'><title>ACRE external read-only v0.1</title><h1>ACRE Public v1 external read-only</h1><table border='1'><tr><th>Task</th><th>Site</th><th>Status</th><th>Coverage</th><th>Models</th><th>Browser</th><th>Revisits</th><th>ms</th></tr>"+rows+"</table>",encoding="utf-8")
    print(json.dumps({k:v for k,v in summary.items() if k!="results"},indent=2))


if __name__ == "__main__": main()
