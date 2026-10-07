from collections import Counter
import json
import os
from pathlib import Path
import socket
import subprocess
from threading import Thread
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest
import uvicorn
from playwright.sync_api import sync_playwright

from src.acre.capability_lab.provider import LMStudioCapabilityProvider
from src.acre.developer_platform.app import PUBLIC_OPERATIONS, create_app
from src.acre.developer_platform.examples_registry import EXAMPLES, EXAMPLES_BY_SLUG
from src.acre.developer_platform.runtime import DEVELOPER_PLATFORM


API_ROOT = ""


@pytest.fixture(scope="module", autouse=True)
def public_http_server():
    global API_ROOT
    sock = socket.socket(); sock.bind(("127.0.0.1", 0)); port = sock.getsockname()[1]; sock.close()
    server = uvicorn.Server(uvicorn.Config(create_app(False), host="127.0.0.1", port=port, log_level="error"))
    thread = Thread(target=server.run, daemon=True); thread.start(); API_ROOT = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            with urlopen(API_ROOT + "/health", timeout=0.2): break
        except Exception: time.sleep(0.02)
    yield
    server.should_exit = True; thread.join(timeout=5)


def _http(method, path, payload=None):
    body = json.dumps(payload).encode() if payload is not None else None
    request = Request(API_ROOT + path, data=body, method=method, headers={"Content-Type":"application/json"})
    try:
        with urlopen(request, timeout=10) as response:
            raw = response.read().decode(); content_type = response.headers.get("content-type", "")
            return response.status, json.loads(raw) if "json" in content_type else raw
    except HTTPError as exc:
        raw = exc.read().decode(); return exc.code, json.loads(raw) if raw.startswith("{") else raw


def setup_function():
    DEVELOPER_PLATFORM.reset()


def _run(slug):
    status, data = _http("POST", "/v1/runs", EXAMPLES_BY_SLUG[slug]["request"])
    assert status == 200, data
    assert data["run_id"].startswith("run_")
    return data


def test_registry_has_exactly_25_complete_unique_examples():
    assert len(EXAMPLES) == 25
    assert len({x["id"] for x in EXAMPLES}) == 25
    assert len({x["slug"] for x in EXAMPLES}) == 25
    required = {"id", "slug", "title", "category", "description", "goal", "execution_mode",
                "capabilities", "environment", "badges", "request", "why_acre"}
    assert all(required <= set(x) for x in EXAMPLES)
    assert all(x["request"]["goal"] == x["goal"] for x in EXAMPLES)


def test_registry_meets_diversity_and_behavior_targets():
    categories = Counter(x["category"] for x in EXAMPLES)
    assert len(categories) >= 7
    assert max(categories.values()) <= 6
    assert sum("READ ONLY" in x["badges"] or x["environment"] == "REAL_EXTERNAL_READ_ONLY" for x in EXAMPLES) >= 5
    assert sum("WRITE" in x["badges"] for x in EXAMPLES) >= 5
    assert sum("MODEL" in x["expected_demo_features"] for x in EXAMPLES) >= 5
    assert sum("ZERO_MODEL" in x["expected_demo_features"] for x in EXAMPLES) >= 5
    assert sum("REPAIR" in x["expected_demo_features"] or "TARGETED_REPAIR" in x["expected_demo_features"] for x in EXAMPLES) >= 2
    assert sum("WAITING_FOR_USER" in x["expected_demo_features"] for x in EXAMPLES) >= 1
    assert sum(x["execution_mode"] == "BYO_EXECUTOR" for x in EXAMPLES) == 1


def test_gallery_and_deep_links_are_internal_and_public_contract_stays_frozen():
    gallery_status, gallery = _http("GET", "/examples")
    detail_status, detail = _http("GET", "/examples/crm-false-success")
    missing_status, _ = _http("GET", "/examples/not-real")
    assert gallery_status == detail_status == 200
    assert "ACRE Examples" in gallery and "crm-false-success" in gallery
    assert "POST /v1/runs" in detail and "EXPERIMENTAL_UNCOMPILED" in detail
    assert 'import { AcreClient } from "/sdk/acre-browser.js"' in detail
    assert "Run with ACRE SDK" in detail and "@acre/sdk/browser" in detail
    sdk_status, sdk = _http("GET", "/sdk/acre-browser.js")
    assert sdk_status == 200 and "export class AcreClient" in sdk
    assert missing_status == 404
    _, schema = _http("GET", "/openapi.json")
    operations = {(method.upper(), path) for path, row in schema["paths"].items() for method in row}
    assert operations - {("GET", "/health")} == PUBLIC_OPERATIONS
    assert len(operations) == 29
    assert "/examples" not in schema["paths"]
    assert "/sdk/acre-browser.js" not in schema["paths"]


def test_gallery_live_demo_really_executes_through_browser_sdk():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page()
        page.goto(API_ROOT + "/examples/calendar-availability")
        page.wait_for_selector("dialog[open]")
        assert page.locator(".sdk-strip").inner_text().startswith("Executed live through")
        page.locator("#run").click()
        page.wait_for_function("document.querySelector('#status').textContent === 'VERIFIED_SUCCESS'")
        assert "@acre/sdk/browser" in page.locator("#summary").inner_text()
        assert "RUN CREATED" in page.locator("#miniTrace").inner_text()
        browser.close()


def test_byo_gallery_live_demo_uses_local_registry_automatically():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page()
        page.goto(API_ROOT + "/examples/byo-order-fulfillment")
        page.locator("#run").click()
        page.wait_for_function("document.querySelector('#status').textContent === 'VERIFIED_SUCCESS'")
        assert "@acre/sdk/browser" in page.locator("#summary").inner_text()
        assert page.locator("#byoSuccess").is_hidden()
        page.locator('[data-tab="code"]').click()
        assert "acre.local.register" in page.locator("#code").inner_text()
        browser.close()


def test_typescript_local_capability_example_uses_real_public_api_only():
    env = {**os.environ, "ACRE_URL": API_ROOT}
    script = Path(__file__).resolve().parents[1] / "examples" / "typescript-local-capabilities" / "index.ts"
    completed = subprocess.run(["node", str(script)], capture_output=True, text=True, env=env, timeout=20, check=True)
    result = json.loads(completed.stdout.strip().splitlines()[-1])
    assert result["status"] == "VERIFIED_SUCCESS"
    assert [item.split(":", 1)[0] for item in result["calls"]] == ["read", "write", "read"]
    status, trace = _http("GET", f"/v1/runs/{result['run_id']}/trace?view=full")
    assert status == 200
    types = [event["type"] for event in trace["events"]]
    assert "VERIFICATION_STARTED" in types and "EFFECT_VERIFIED" in types


def test_false_success_and_partial_repair_execute_through_public_http():
    false = _run("crm-false-success")
    assert false["status"] == "VERIFIED_SUCCESS"
    assert false["usage"]["repair_actions"] == 1
    _, trace_payload = _http("GET", false["links"]["trace"] + "?view=full")
    false_trace = trace_payload["events"]
    assert any(x["type"] == "VERIFICATION_FAILED" for x in false_trace)
    assert any(x["type"] == "REPAIR_EXECUTED" for x in false_trace)

    partial = _run("crm-partial-repair")
    assert partial["status"] == "VERIFIED_SUCCESS"
    _, trace_payload = _http("GET", partial["links"]["trace"] + "?view=full")
    trace = trace_payload["events"]
    assert any(x["type"] == "PARTIAL_SUCCESS_DETECTED" for x in trace)
    repair = next(x for x in partial["actions"] if x["purpose"] == "REPAIR")
    assert repair["arguments"] == {"postcode": "3511AA"}


def test_ask_user_no_action_and_zero_model_runs_are_real():
    ask = _run("ambiguous-alex")
    assert ask["status"] == "WAITING_FOR_USER"
    resumed_status, resumed = _http("POST", f"/v1/runs/{ask['run_id']}/input", {"selection": "alex_jansen"})
    assert resumed_status == 200 and resumed["status"] == "VERIFIED_SUCCESS"

    no_action = _run("support-safe-priority")
    assert no_action["status"] == "VERIFIED_SUCCESS"
    assert no_action["usage"]["actions"] == 0 and no_action["usage"]["model_calls"] == 0
    _, no_action_trace = _http("GET", no_action["links"]["trace"])
    assert any(event["type"] == "NO_ACTION" for event in no_action_trace["events"])

    for slug in ("calendar-availability", "inventory-stockout-risk", "configuration-safety"):
        run = _run(slug)
        assert run["status"] == "VERIFIED_SUCCESS"
        assert run["usage"]["model_calls"] == 0


def test_no_model_examples_derive_results_instead_of_receiving_gold_answers():
    requests = {slug: EXAMPLES_BY_SLUG[slug]["request"] for slug in (
        "calendar-availability", "invoice-three-way-match", "inventory-stockout-risk", "catalog-conflict", "configuration-safety"
    )}
    serialized = json.dumps(requests)
    for forbidden in ('"calendar.requested_slot_free"', '"finance.match"', '"inventory.at_risk"', '"catalog.status"', '"config.safe"'):
        assert forbidden not in serialized

    calendar = _run("calendar-availability")
    invoice = _run("invoice-three-way-match")
    inventory = _run("inventory-stockout-risk")
    catalog = _run("catalog-conflict")
    config = _run("configuration-safety")
    assert calendar["result"]["calendar.requested_slot_free"] is True
    assert invoice["result"]["finance.match"] is True
    assert inventory["result"]["inventory.at_risk"] == ["A1"]
    assert catalog["result"]["catalog.status"] == "CONFLICT" and catalog["result"]["catalog.publish_safe"] is False
    assert config["result"]["config.safe"] is False and config["result"]["config.failed_preconditions"] == ["maintenance_window"]


def test_controlled_writes_verify_and_sessions_are_isolated(monkeypatch):
    def bounded_model(_self, prompt, mode, _max_tokens=192):
        parsed = ({"arguments":{"title":"Team review","duration_minutes":60}}
                  if mode == "PLATFORM_BIND_ARGUMENTS" else {"selected_candidate":"invoice_2026_09_final.pdf"})
        return {"valid":True,"parsed":parsed,"model":"test-bounded-model","prompt_tokens":10,"output_tokens":5,"error":None}
    monkeypatch.setattr(LMStudioCapabilityProvider, "_call", bounded_model)
    first = _run("filesystem-organize-invoices")
    second = _run("filesystem-organize-invoices")
    assert first["status"] == second["status"] == "VERIFIED_SUCCESS"
    assert first["run_id"] != second["run_id"]
    assert first["result"]["files.moved"] == second["result"]["files.moved"] == ["invoice_2026_09_final.pdf"]

    calendar = _run("calendar-schedule-review")
    assert calendar["status"] == "VERIFIED_SUCCESS"
    assert calendar["usage"]["model_calls"] == 1
    assert calendar["result"]["calendar.first_available_slot"] == "tomorrow 14:00"
    assert calendar["result"]["calendar.event"]["start"] == "tomorrow 14:00"
    assert calendar["result"]["calendar.event_exists"] is True
    _, calendar_trace = _http("GET", calendar["links"]["trace"] + "?view=full")
    created = calendar_trace["events"][0]["data"]
    assert created["semantic_contract"]["task"] == "BIND_ARGUMENTS"
    assert created["deterministic_argument_bindings"] == {"calendar.create_event":{"start":"calendar.first_available_slot"}}


def test_byo_example_reaches_waiting_for_executor_through_public_http():
    run = _run("byo-order-fulfillment")
    assert run["status"] == "WAITING_FOR_EXECUTOR"
    assert run["pending_action"]["capability"] == "orders.get"


def test_unavailable_model_provider_becomes_terminal_run_failure(monkeypatch):
    monkeypatch.setattr(DEVELOPER_PLATFORM, "_derive_general_investigation",
        lambda _run: (_ for _ in ()).throw(RuntimeError("URLError: [WinError 10061] connection actively refused")))
    payload = EXAMPLES_BY_SLUG["python-dict-get"]["request"].copy()
    payload["context"] = {**payload["context"], "async_run": False}
    status, run = _http("POST", "/v1/runs", payload)
    assert status == 200
    assert run["status"] == "VERIFIED_FAILURE"
    assert run["result"] == {
        "reason": "MODEL_PROVIDER_UNAVAILABLE",
        "message": "The local semantic model provider is unavailable.",
    }
    _, trace = _http("GET", run["links"]["trace"] + "?view=full")
    assert trace["events"][-1]["type"] == "RUN_FAILED"
    assert trace["events"][-1]["data"]["code"] == "MODEL_PROVIDER_UNAVAILABLE"
