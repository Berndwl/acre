"""HTTP surface for ACRE Discovery & Perception Lab."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import HTMLResponse

from src.acre.discovery_lab.lab import DISCOVERY_LAB
from src.acre.ui.discovery_lab_dashboard import render_discovery_lab
from src.acre.ui.drig_dashboard import render_drig_dashboard
from src.acre.ui.drig_v04_dashboard import render_drig_v04_dashboard


router = APIRouter(tags=["ACRE Discovery & Perception Lab"])

LDIG_PAGES = {
    "latent-discovery-v2": ("Latent Discovery v2", "Do useful regimes survive overlapping, nonlinear and irrelevant structure?", "latent_discovery"),
    "information-gain": ("Information Gain", "Can goal-relevant VOI beat confidence and generic entropy?", "information_gain"),
    "rl-teacher-v2": ("RL Teacher v2", "Do preregistered curricula improve valid fresh-seed learning?", "rl_teacher"),
    "world-model-v2": ("World Model Economics", "Can trusted imagination reduce costly real interaction?", "world_model"),
    "transfer-v2": ("Transfer Hardening", "Does one discovery pipeline remain useful across three data families?", "transfer"),
}
RESULTS_ROOT = Path(__file__).resolve().parents[3] / "results" / "ldig_v02"
DRIG_RESULTS_ROOT = Path(__file__).resolve().parents[3] / "results" / "drig_v03"
DRIG_V04_RESULTS_ROOT = Path(__file__).resolve().parents[3] / "results" / "drig_v04"
DRIG_DOMAINS = {"vision", "debugging", "troubleshooting", "causal", "lifeops"}


@router.get("/discovery-lab", response_class=HTMLResponse, include_in_schema=False)
def dashboard() -> HTMLResponse:
    return HTMLResponse(render_discovery_lab())


@router.get("/discovery-lab/{slug}", response_class=HTMLResponse, include_in_schema=False)
def detail(slug: str) -> HTMLResponse:
    if slug == "decision-information":
        return HTMLResponse(render_drig_dashboard("vision"))
    if slug not in {x["slug"] for x in DISCOVERY_LAB.catalog()} | set(LDIG_PAGES):
        raise HTTPException(404, "Unknown Discovery Lab playground")
    return HTMLResponse(render_discovery_lab(slug))


@router.get("/v1/discovery-lab/playgrounds")
def catalog() -> Dict[str, Any]:
    items = DISCOVERY_LAB.catalog()
    return {"items": items, "count": len(items), "core_frozen": True}


@router.post("/v1/discovery-lab/evaluate/{slug}")
def evaluate(slug: str, payload: Dict[str, Any] = Body(default={})) -> Dict[str, Any]:
    try:
        seeds = [int(x) for x in payload.get("seeds", [1, 7, 21, 42, 84])]
        return DISCOVERY_LAB.evaluate(slug, seeds, demo_path=payload.get("demo_path"), cs2_available=payload.get("cs2_available", False), rl_available=payload.get("rl_available", False))
    except KeyError as exc:
        raise HTTPException(404, "Unknown Discovery Lab playground") from exc


@router.get("/v1/discovery-lab/provenance")
def provenance() -> Dict[str, Any]:
    from src.acre.discovery_lab.contracts import DiscoveryProvenance, FailureType
    return {"provenance": [x.value for x in DiscoveryProvenance], "failure_taxonomy": [x.value for x in FailureType]}


@router.get("/v1/discovery-lab/ldig")
def ldig_catalog() -> Dict[str, Any]:
    items=[]
    for slug,(name,question,track) in LDIG_PAGES.items():
        directory=RESULTS_ROOT/track; runs=sorted([x for x in directory.iterdir() if x.is_dir() and x.name != "_conditions"],reverse=True) if directory.exists() else []
        status="NOT_RUN"
        if runs and (runs[0]/"metrics.json").exists(): status=json.loads((runs[0]/"metrics.json").read_text(encoding="utf-8")).get("status","UNKNOWN")
        items.append({"slug":slug,"name":name,"question":question,"status":status,"research_track":"ACRE-LDIG"})
    return {"items":items,"count":len(items),"core_frozen":True}


@router.get("/v1/discovery-lab/ldig/{slug}/latest")
def ldig_latest(slug: str) -> Dict[str, Any]:
    if slug not in LDIG_PAGES: raise HTTPException(404,"Unknown LDIG page")
    track=LDIG_PAGES[slug][2]; directory=RESULTS_ROOT/track; runs=sorted([x for x in directory.iterdir() if x.is_dir() and x.name != "_conditions"],reverse=True) if directory.exists() else []
    if not runs or not (runs[0]/"metrics.json").exists(): return {"status":"NOT_RUN","hypothesis_verdict":"INCONCLUSIVE","conditions":[]}
    return json.loads((runs[0]/"metrics.json").read_text(encoding="utf-8"))


@router.get("/discovery-lab/decision-information", response_class=HTMLResponse, include_in_schema=False)
def drig_dashboard() -> HTMLResponse:
    return HTMLResponse(render_drig_dashboard("vision"))


@router.get("/discovery-lab/decision-information/{domain}", response_class=HTMLResponse, include_in_schema=False)
def drig_detail(domain: str) -> HTMLResponse:
    if domain == "real-models":
        return HTMLResponse(render_drig_v04_dashboard())
    if domain not in DRIG_DOMAINS:
        raise HTTPException(404, "Unknown DRIG domain")
    return HTMLResponse(render_drig_dashboard(domain))


@router.get("/v1/discovery-lab/drig")
def drig_catalog() -> Dict[str, Any]:
    return {"items": [{"domain": domain, **_latest_drig(domain, include_example=False)} for domain in sorted(DRIG_DOMAINS)], "count": len(DRIG_DOMAINS), "core_frozen": True}


@router.get("/v1/discovery-lab/drig/{domain}/latest")
def drig_latest(domain: str) -> Dict[str, Any]:
    if domain not in DRIG_DOMAINS:
        raise HTTPException(404, "Unknown DRIG domain")
    return _latest_drig(domain, include_example=True)


@router.get("/v1/discovery-lab/drig-v04/latest")
def drig_v04_latest() -> Dict[str, Any]:
    readiness = json.loads((DRIG_V04_RESULTS_ROOT / "model_readiness.json").read_text(encoding="utf-8"))
    matrix = []
    for track in ("small", "large"):
        run = sorted((DRIG_V04_RESULTS_ROOT / track).iterdir(), reverse=True)[0] if track == "large" else sorted((DRIG_V04_RESULTS_ROOT / track).iterdir(), reverse=True)[-2]
        # The primary small run is prompt A/seed 401; prompt robustness runs are separately preserved.
        if track == "small":
            candidates = sorted((DRIG_V04_RESULTS_ROOT / track).iterdir())
            run = next(x for x in candidates if json.loads((x / "config.json").read_text()).get("seeds") == [401])
        metrics = json.loads((run / "metrics.json").read_text(encoding="utf-8"))
        for suffix in ("ONLY", "PLUS_ACRE"):
            rows = [x for x in metrics["conditions"] if x["condition"].endswith(suffix)]
            matrix.append({"condition": f"{track.upper()}_{suffix}", "success": sum(x["task_success"]["mean"] for x in rows) / len(rows), "observation_cost": sum(x["observation_cost"]["mean"] for x in rows) / len(rows), "calls": sum(x["model_calls"]["mean"] for x in rows) / len(rows), "tokens": sum(x["total_tokens"]["mean"] for x in rows) / len(rows), "latency_ms": sum(x["end_to_end_latency_ms"]["mean"] for x in rows) / len(rows)})
    routing_run = sorted((DRIG_V04_RESULTS_ROOT / "routing").iterdir(), reverse=True)[0]
    routing_metrics = json.loads((routing_run / "metrics.json").read_text(encoding="utf-8"))
    routing = [{"condition": x["condition"], "success": x["task_success"]["mean"], "calls": x["model_calls"]["mean"], "tokens": x["total_tokens"]["mean"]} for x in routing_metrics["conditions"]]
    cost_run = sorted((DRIG_V04_RESULTS_ROOT / "cost_sensitivity").iterdir(), reverse=True)[0]
    cost = json.loads((cost_run / "metrics.json").read_text(encoding="utf-8"))
    return {"verdict": "SUPPORTED", "readiness": readiness, "matrix": matrix, "routing": routing, "break_even": cost["break_even"], "selector_frozen": True, "core_frozen": True}


def _latest_drig(domain: str, include_example: bool) -> Dict[str, Any]:
    directory = DRIG_RESULTS_ROOT / domain
    runs = sorted([x for x in directory.iterdir() if x.is_dir()], reverse=True) if directory.exists() else []
    if not runs:
        return {"status": "NOT_RUN", "domain_classification": "INCONCLUSIVE", "conditions": []}
    run = runs[0]
    metrics = json.loads((run / "metrics.json").read_text(encoding="utf-8"))
    manifest = json.loads((run / "selector_manifest.json").read_text(encoding="utf-8"))
    metrics["selector_hash"] = manifest["sha256"]
    if include_example:
        traces = sorted((run / "episode_traces").glob("*.json"))
        if traces:
            metrics["example_trace"] = json.loads(traces[0].read_text(encoding="utf-8"))
        failure_path = run / "first_causal_errors.csv"
        if failure_path.exists():
            import csv
            with failure_path.open(encoding="utf-8", newline="") as handle:
                metrics["example_failures"] = list(csv.DictReader(handle))[:10]
    return metrics
