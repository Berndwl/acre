"""Canonical ACRE Public API v1 application."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
import logging
from pathlib import Path
from typing import Iterable, Set, Tuple

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.routing import APIRoute
from starlette.concurrency import run_in_threadpool

from src.acre.api.developer_platform_routes import router as platform_router
from src.acre.api.public_decision_routes import router as decision_router
from src.acre.api.goal_routes import router as goal_router
from src.acre.demos.shapeshift import ShapeShiftCompareRequest
from src.acre.reference_app.api import router as genui_router
from src.acre.reference_app.edge.api import router as genui_edge_router
from src.acre.reference_app.web.app_html import GENUI_REFERENCE_APP_HTML
from src.acre.ui.developer_platform_playground import DEVELOPER_PLATFORM_PLAYGROUND
from src.acre.ui.examples_gallery import examples_gallery
from src.acre.ui.shapeshift_demo import SHAPESHIFT_DEMO


PUBLIC_OPERATIONS: Set[Tuple[str, str]] = {
    ("POST", "/v1/runs"), ("GET", "/v1/runs/{run_id}"), ("POST", "/v1/runs/{run_id}/cancel"),
    ("POST", "/v1/runs/{run_id}/input"), ("POST", "/v1/runs/{run_id}/resume"), ("GET", "/v1/runs/{run_id}/trace"),
    ("GET", "/v1/runs/{run_id}/events"), ("GET", "/v1/runs/{run_id}/state"),
    ("GET", "/v1/runs/{run_id}/evidence"), ("GET", "/v1/runs/{run_id}/frontier"),
    ("POST", "/v1/actions/prepare"), ("GET", "/v1/actions/{action_id}"),
    ("POST", "/v1/actions/{action_id}/execute"), ("POST", "/v1/actions/{action_id}/result"),
    ("POST", "/v1/actions/{action_id}/verify"), ("POST", "/v1/actions/{action_id}/repair"),
    ("POST", "/v1/actions/{action_id}/authorize"),
    ("GET", "/v1/capabilities"), ("POST", "/v1/capabilities"),
    ("GET", "/v1/capabilities/{capability_id}"), ("PUT", "/v1/capabilities/{capability_id}"),
    ("DELETE", "/v1/capabilities/{capability_id}"),
    ("POST", "/v1/capabilities/discover"),
    ("GET", "/v1/capability-groups"), ("POST", "/v1/capability-groups"),
    ("GET", "/v1/capability-groups/{group_id}"), ("PUT", "/v1/capability-groups/{group_id}"),
    ("DELETE", "/v1/capability-groups/{group_id}"),
    ("GET", "/v1/executors"), ("POST", "/v1/executors"),
    ("GET", "/v1/executors/{executor_id}"), ("PUT", "/v1/executors/{executor_id}"),
    ("DELETE", "/v1/executors/{executor_id}"), ("POST", "/v1/next"),
    ("POST", "/v1/goals"), ("GET", "/v1/goals"), ("GET", "/v1/goals/{goal_id}"),
    ("PATCH", "/v1/goals/{goal_id}"), ("POST", "/v1/goals/{goal_id}/pause"),
    ("POST", "/v1/goals/{goal_id}/resume"), ("POST", "/v1/goals/{goal_id}/cancel"),
    ("GET", "/v1/goals/{goal_id}/state"), ("GET", "/v1/goals/{goal_id}/frontier"),
    ("GET", "/v1/goals/{goal_id}/plan"), ("GET", "/v1/goals/{goal_id}/evidence"),
    ("GET", "/v1/goals/{goal_id}/hypotheses"), ("GET", "/v1/goals/{goal_id}/knowledge"),
    ("GET", "/v1/goals/{goal_id}/skills"), ("POST", "/v1/goals/{goal_id}/skills/{skill_id}/validate"),
    ("GET", "/v1/goals/{goal_id}/runs"), ("GET", "/v1/goals/{goal_id}/trace"),
    ("GET", "/v1/goals/{goal_id}/events"), ("POST", "/v1/goals/{goal_id}/events"),
    ("POST", "/v1/goals/events"),
}

TAGS = [
    {"name":"Runs","description":"Start and manage verified ACRE goal execution."},
    {"name":"Goals","description":"Create and control persistent objectives that spawn bounded Runs."},
    {"name":"Goal Introspection","description":"Inspect persistent frontier, evidence, plans, knowledge and child Runs."},
    {"name":"Goal Events","description":"Feed untrusted world changes into goal attention and reconciliation."},
    {"name":"Trace","description":"Inspect structured execution provenance and subscribe to live events."},
    {"name":"Investigation","description":"Inspect state, evidence and unresolved information requirements."},
    {"name":"Actions","description":"Prepare, execute, verify and repair individual actions."},
    {"name":"Capabilities","description":"Register the operations available to ACRE."},
    {"name":"Capability Groups","description":"Organize flat capability scopes without granting authorization."},
    {"name":"Executors","description":"Configure how managed capabilities interact with external systems."},
    {"name":"Advanced","description":"Low-level ACRE control primitives."},
    {"name":"System","description":"Service health and metadata."},
]


def _selected(source: APIRouter, allowed: Iterable[Tuple[str, str]]) -> APIRouter:
    selected = APIRouter(); allowed_set = set(allowed)
    for route in source.routes:
        if isinstance(route, APIRoute) and any((method, route.path) in allowed_set for method in route.methods):
            selected.routes.append(route)
    return selected


def _research_app() -> FastAPI:
    research = FastAPI(title="ACRE Research API", version="1")

    def legacy_app(component: str):
        try:
            from src.playground.app import app as legacy
            return legacy
        except Exception as exc:
            raise HTTPException(503, detail={"error":{"code":"RESEARCH_RUNTIME_UNAVAILABLE","message":f"{component} dependencies are unavailable.","details":{"type":type(exc).__name__}}})

    def call_legacy(path: str, method: str, payload: dict | None = None):
        legacy = legacy_app(path)
        endpoint = next(x.endpoint for x in legacy.routes if getattr(x, "path", None) == path and method in getattr(x, "methods", set()))
        return endpoint(payload) if payload is not None else endpoint()

    @research.post("/v4/compile", tags=["Research V4"])
    def research_compile(payload: dict): return call_legacy("/compile", "POST", payload)

    @research.post("/v4/reason", tags=["Research V4"])
    def research_reason(payload: dict): return call_legacy("/reason", "POST", payload)

    @research.post("/v4/solve", tags=["Research V4"])
    def research_solve(payload: dict): return call_legacy("/solve", "POST", payload)

    @research.get("/v5/world", tags=["Research V5"])
    def research_world(): return call_legacy("/world", "GET")

    @research.get("/benchmarks", tags=["Research Benchmarks"])
    def research_benchmarks(): return {"status":"AVAILABLE_IN_REPOSITORY","public_contract":False}
    return research


def create_app(enable_research: bool | None = None) -> FastAPI:
    research_enabled = enable_research if enable_research is not None else os.environ.get("ACRE_ENABLE_RESEARCH_API", "false").lower() == "true"
    @asynccontextmanager
    async def lifespan(_app):
        from src.acre.reference_app.edge.review_api import store as review_store
        await run_in_threadpool(review_store().restore_runs)
        from src.acre.reference_app.edge.chat_api import service as chat_service
        await run_in_threadpool(chat_service().restore)
        if os.getenv("ACRE_GENUI_EDGE_PREWARM", "0").lower() in {"1", "true", "yes"}:
            from src.acre.reference_app.edge.engine import ENGINE
            try:
                await run_in_threadpool(ENGINE.warmup)
            except RuntimeError as exc:
                logging.getLogger(__name__).warning("%s; lexical GenUI remains available", exc)
        yield

    app = FastAPI(title="ACRE Public API", version="1.1.0", openapi_version="3.1.0", openapi_tags=TAGS, lifespan=lifespan,
        description="ACRE is a verified control runtime. Use POST /v1/runs for bounded execution or POST /v1/goals for a persistent objective.")
    product = _selected(platform_router, PUBLIC_OPERATIONS)
    advanced = _selected(decision_router, {("POST", "/v1/next")})
    for route in advanced.routes: route.tags = ["Advanced"]
    product.routes.extend(advanced.routes)
    goals = _selected(goal_router, PUBLIC_OPERATIONS)
    product.routes.extend(goals.routes)
    app.include_router(product)
    app.include_router(genui_router, include_in_schema=False)
    app.include_router(genui_edge_router, include_in_schema=False)
    from src.acre.reference_app.showcase import router as showcase_router
    app.include_router(showcase_router, include_in_schema=False)
    from src.acre.reference_app.showcase_workflows import router as showcase_workflows_router
    app.include_router(showcase_workflows_router, include_in_schema=False)
    from src.acre.reference_app.showcase_playground import router as showcase_playground_router
    app.include_router(showcase_playground_router, include_in_schema=False)
    from src.acre.reference_app.sota_api import router as sota_router
    app.include_router(sota_router, include_in_schema=False)

    @app.exception_handler(HTTPException)
    async def stable_http_error(_request: Request, exc: HTTPException):
        if isinstance(exc.detail, dict) and "error" in exc.detail:
            return JSONResponse(status_code=exc.status_code, content=exc.detail)
        if isinstance(exc.detail, dict) and "code" in exc.detail:
            detail = exc.detail
            return JSONResponse(status_code=exc.status_code, content={"error":{
                "code":detail.get("code", "INVALID_REQUEST"),
                "message":detail.get("message", "Request failed."),
                "details":detail.get("details", {}),
                "request_id":detail.get("request_id", "unavailable"),
            }})
        return JSONResponse(status_code=exc.status_code, content={"error":{"code":"INVALID_REQUEST","message":str(exc.detail),"details":{},"request_id":"unavailable"}})

    @app.exception_handler(RequestValidationError)
    async def stable_validation_error(_request: Request, exc: RequestValidationError):
        first = exc.errors()[0] if exc.errors() else {}; location = ".".join(str(x) for x in first.get("loc",[]) if x != "body")
        message = first.get("msg","Request validation failed"); message = f"{location}: {message}" if location else message
        return JSONResponse(status_code=422, content={"error":{"code":"INVALID_REQUEST","message":message,"details":{},"request_id":"unavailable"}})

    @app.get("/health", tags=["System"])
    def health():
        return {"status":"online","service":"ACRE Public API","api_version":"v1.1","runtime_version":"acre-developer-platform-v0.1",
            "execution_modes":["MANAGED","BYO_EXECUTOR"],"research_api_enabled":research_enabled}

    @app.get("/playground", response_class=HTMLResponse, include_in_schema=False)
    def playground(): return HTMLResponse(DEVELOPER_PLATFORM_PLAYGROUND)

    @app.get("/examples", response_class=HTMLResponse, include_in_schema=False)
    def examples(): return HTMLResponse(examples_gallery())

    @app.get("/demos/shapeshift", response_class=HTMLResponse, include_in_schema=False)
    def shapeshift_demo(): return HTMLResponse(SHAPESHIFT_DEMO)

    @app.post("/demos/shapeshift/compare", include_in_schema=False)
    def shapeshift_compare(request: ShapeShiftCompareRequest):
        from src.acre.demos.shapeshift import compare
        return compare(request.text)

    @app.get("/demos/retrieval-ui", response_class=HTMLResponse, include_in_schema=False)
    def retrieval_ui_demo():
        from src.acre.ui.retrieval_ui_demo import RETRIEVAL_UI_DEMO
        return HTMLResponse(RETRIEVAL_UI_DEMO)

    @app.get("/genui", response_class=HTMLResponse, include_in_schema=False)
    def genui_reference_app():
        return HTMLResponse(GENUI_REFERENCE_APP_HTML)

    @app.get("/demos/genui-reference", response_class=HTMLResponse, include_in_schema=False)
    def genui_reference_demo():
        return HTMLResponse(GENUI_REFERENCE_APP_HTML)

    @app.post("/demos/retrieval-ui/compare", include_in_schema=False)
    def retrieval_ui_compare(payload: Dict[str, Any]):
        from src.acre.retrieval_ui.engine import RetrievalUiEngine
        engine = RetrievalUiEngine()
        query = str(payload.get("query") or "")
        return engine.compare_lanes(query)

    @app.post("/demos/retrieval-ui/feedback", include_in_schema=False)
    def retrieval_ui_feedback(payload: Dict[str, Any]):
        from src.acre.retrieval_ui.engine import RetrievalUiEngine
        engine = RetrievalUiEngine()
        query = str(payload.get("query") or "")
        intent = str(payload.get("confirmed_intent") or "")
        return engine.record_user_feedback(query, intent)

    @app.get("/examples/{slug}", response_class=HTMLResponse, include_in_schema=False)
    def example_detail(slug: str):
        from src.acre.developer_platform.examples_registry import EXAMPLES_BY_SLUG
        if slug not in EXAMPLES_BY_SLUG:
            raise HTTPException(404, detail={"error":{"code":"EXAMPLE_NOT_FOUND","message":"Example was not found."}})
        return HTMLResponse(examples_gallery(slug))

    @app.get("/sdk/acre-browser.js", include_in_schema=False)
    def browser_sdk():
        path = Path(__file__).resolve().parents[3] / "sdk" / "typescript" / "browser" / "index.js"
        return FileResponse(path, media_type="application/javascript", headers={"Cache-Control":"no-cache"})

    if research_enabled: app.mount("/research", _research_app())
    return app


app = create_app()
