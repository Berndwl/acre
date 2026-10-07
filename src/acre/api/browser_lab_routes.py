"""Read-only API for preserved browser/computer-use experiment evidence."""

from __future__ import annotations
import json
from pathlib import Path
from typing import Any, Dict
from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse

from src.acre.browser_lab.benchmark import ROOT, task_suite
from src.acre.ui.browser_lab_dashboard import render_browser_lab

router=APIRouter(tags=["ACRE Browser & Computer Use Lab"])


def _results() -> Dict[str,Any]:
    path=ROOT/"full_results.json"
    if not path.exists(): return {"status":"NOT_RUN"}
    return json.loads(path.read_text(encoding="utf-8"))


@router.get("/computer-use-lab",response_class=HTMLResponse,include_in_schema=False)
@router.get("/computer-use-lab/{page}",response_class=HTMLResponse,include_in_schema=False)
def dashboard(page: str="overview") -> HTMLResponse:
    pages={"overview","active-perception","tool-calling","verified-execution","ui-shift","visual","skills","security","results"}
    if page not in pages: raise HTTPException(404,"Unknown computer-use lab page")
    return HTMLResponse(render_browser_lab(page))


@router.get("/v1/browser-lab/latest",summary="Read preserved browser-use metrics")
def latest() -> Dict[str,Any]: return _results()


@router.get("/v1/browser-lab/tasks",summary="List the controlled structured-browser tasks")
def tasks() -> Dict[str,Any]:
    rows=[vars(x) for x in task_suite()]
    return {"count":len(rows),"tasks":rows}


@router.get("/v1/browser-lab/trace",summary="Read concise real-browser evidence")
def trace() -> Dict[str,Any]:
    return _results().get("real_browser_trace",{})
