import json
from pathlib import Path

from fastapi.routing import APIRoute
from starlette.routing import Mount

from src.acre.developer_platform.app import create_app
from src.acre.developer_platform.runtime import DEVELOPER_PLATFORM
from src.acre.api.developer_platform_routes import CapabilityRequest, ExecutorRequest, ResultRequest, RunRequest


ROOT = Path(__file__).resolve().parents[1]


def setup_function():
    DEVELOPER_PLATFORM.reset()


def _operations(schema):
    return sorted(f"{method.upper()} {path}" for path, item in schema["paths"].items()
        for method, operation in item.items() if isinstance(operation, dict) and "responses" in operation)


def _endpoint(app, method, path):
    def walk(routes):
        for route in routes:
            if isinstance(route, APIRoute): yield route
            elif hasattr(route, "original_router"): yield from walk(route.original_router.routes)
    return next(x.endpoint for x in walk(app.routes) if x.path == path and method in x.methods)


def test_public_route_snapshot_is_exactly_frozen_contract():
    schema = create_app(False).openapi()
    expected = json.loads((ROOT / "openapi/public-v1-routes.json").read_text(encoding="utf-8"))
    assert _operations(schema) == expected
    assert len(expected) == 55


def test_openapi_31_tags_operation_ids_and_refs_are_valid():
    schema = create_app(False).openapi(); assert schema["openapi"].startswith("3.1")
    operations = [op for item in schema["paths"].values() for op in item.values() if isinstance(op, dict) and "responses" in op]
    operation_ids = [x["operationId"] for x in operations]
    assert len(operation_ids) == len(set(operation_ids))
    valid_tags = {x["name"] for x in schema["tags"]}
    assert valid_tags == {"Runs","Trace","Investigation","Actions","Capabilities","Capability Groups","Executors","Advanced","System",
                          "Goals","Goal Introspection","Goal Events"}
    assert all(set(x.get("tags", [])) <= valid_tags for x in operations)
    raw = json.dumps(schema).lower()
    assert not any(term in raw for term in ("v4.1 static reasoning", "v5 world model", "/world", "/compile", "/reason", "/solve", "benchmark gold"))
    for ref in _refs(schema):
        assert ref.startswith("#/components/schemas/")
        assert ref.rsplit("/", 1)[-1] in schema["components"]["schemas"]


def _refs(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "$ref": yield item
            else: yield from _refs(item)
    elif isinstance(value, list):
        for item in value: yield from _refs(item)


def test_swagger_redoc_and_health_use_public_schema():
    app = create_app(False); paths = {getattr(x, "path", None) for x in app.routes}
    assert _endpoint(app, "GET", "/health")()["api_version"] == "v1.1"
    assert app.openapi_url == "/openapi.json" and app.docs_url == "/docs" and app.redoc_url == "/redoc"
    assert {"/docs", "/redoc", "/openapi.json"} <= paths


def test_research_routes_are_off_by_default_and_separate_when_enabled():
    public = create_app(False); public_paths = {getattr(x, "path", None) for x in public.routes}
    assert not ({"/compile", "/reason", "/solve", "/world", "/world/scenarios", "/research"} & public_paths)
    research = create_app(True); mount = next(x for x in research.routes if isinstance(x, Mount) and x.path == "/research")
    child_schema = mount.app.openapi()
    assert "/v4/compile" in child_schema["paths"] and "/v5/world" in child_schema["paths"]
    assert not any(path.startswith("/research") for path in research.openapi()["paths"])


def test_managed_byo_verification_repair_trace_and_sse_through_public_v1():
    app = create_app(False); create = _endpoint(app, "POST", "/v1/runs")
    get_trace = _endpoint(app, "GET", "/v1/runs/{run_id}/trace"); get_events = _endpoint(app, "GET", "/v1/runs/{run_id}/events")
    submit = _endpoint(app, "POST", "/v1/actions/{action_id}/result")
    payload={"goal":"Mark order 1842 as shipped.","execution_mode":"MANAGED",
        "capabilities":["orders.get","orders.mark_shipped"],"context":{"capability_arguments":{"orders.get":{"order_id":1842},"orders.mark_shipped":{"order_id":1842}}}}
    managed = create(RunRequest(**payload), None, None)
    assert managed["status"] == "VERIFIED_SUCCESS"
    assert get_trace(managed["run_id"], "full")["events"]
    assert get_events(managed["run_id"]).media_type == "text/event-stream"

    DEVELOPER_PLATFORM.reset()
    payload["context"]["scenario"] = "FALSE_SUCCESS"
    repaired = create(RunRequest(**payload), None, None)
    assert repaired["status"] == "VERIFIED_SUCCESS" and repaired["usage"]["repair_actions"] == 1

    DEVELOPER_PLATFORM.reset()
    payload["execution_mode"] = "BYO_EXECUTOR"; payload["context"].pop("scenario", None)
    byo = create(RunRequest(**payload), None, None)
    while byo["status"] == "WAITING_FOR_EXECUTOR":
        action = byo["pending_action"]
        observed = {"order.status":"SHIPPED" if action["purpose"] == "VERIFY" else "PROCESSING"}
        byo = submit(action["action_id"], ResultRequest(executor_result={"status":"SUCCESS"}, observed_state=observed))
    assert byo["status"] == "VERIFIED_SUCCESS"


def test_capability_and_executor_crud_are_public_and_secret_safe():
    app = create_app(False)
    post_executor=_endpoint(app,"POST","/v1/executors"); get_executor=_endpoint(app,"GET","/v1/executors/{executor_id}")
    put_executor=_endpoint(app,"PUT","/v1/executors/{executor_id}"); delete_executor=_endpoint(app,"DELETE","/v1/executors/{executor_id}")
    post_cap=_endpoint(app,"POST","/v1/capabilities"); get_cap=_endpoint(app,"GET","/v1/capabilities/{capability_id}")
    put_cap=_endpoint(app,"PUT","/v1/capabilities/{capability_id}"); delete_cap=_endpoint(app,"DELETE","/v1/capabilities/{capability_id}")
    executor = {"id":"contract-test-executor","type":"HTTP","configuration":{"base_url":"http://localhost","api_token":"hidden"},"credential_ref":"secret_ref"}
    post_executor(ExecutorRequest(**executor)); assert "hidden" not in json.dumps(get_executor("contract-test-executor"))
    executor["configuration"] = {"base_url":"http://127.0.0.1"}
    put_executor("contract-test-executor", ExecutorRequest(**executor))
    capability = {"id":"contract.test","description":"Contract test","executor":{"executor_id":"contract-test-executor","operation":"read"}}
    post_cap(CapabilityRequest(**capability)); assert get_cap("contract.test")["capability"]["id"] == "contract.test"
    capability["description"] = "Updated contract test"
    put_cap("contract.test", CapabilityRequest(**capability))
    assert delete_cap("contract.test")["status"] == "DELETED"
    assert delete_executor("contract-test-executor")["status"] == "DELETED"
