import json

from fastapi import FastAPI

from src.acre.api.developer_platform_routes import (
    CapabilityRequest, ExecutorRequest, RunRequest, create_run, list_executors, router,
    playground, register_capability, register_executor, run_events, run_trace,
)
from src.acre.developer_platform.registry import CAPABILITIES, EXECUTORS
from src.acre.developer_platform.runtime import DEVELOPER_PLATFORM
from src.acre.developer_platform.app import create_app

app = FastAPI()
app.include_router(router)


def setup_function():
    DEVELOPER_PLATFORM.reset()


def _managed(goal="Mark order 1842 as shipped.", scenario="HAPPY"):
    return DEVELOPER_PLATFORM.create_run(goal, "MANAGED", ["orders.get", "orders.mark_shipped"],
        {"scenario":scenario,"capability_arguments":{"orders.get":{"order_id":1842},"orders.mark_shipped":{"order_id":1842}}})


def test_managed_execution_verifies_real_state_not_executor_claim():
    run = _managed()
    assert run.status == "VERIFIED_SUCCESS"
    assert run.result["order.status"] == "SHIPPED"
    assert any(x.type == "EFFECT_VERIFIED" for x in run.trace)


def test_managed_false_success_is_detected_and_repaired():
    run = _managed(scenario="FALSE_SUCCESS")
    assert run.status == "VERIFIED_SUCCESS"
    assert run.usage["repair_actions"] == 1
    assert any(x.type == "VERIFICATION_FAILED" for x in run.trace)
    assert any(x.type == "REPAIR_PLANNED" for x in run.trace)


def test_managed_delayed_effect_is_observed_without_repair():
    run = _managed(scenario="DELAYED")
    assert run.status == "VERIFIED_SUCCESS"
    assert run.usage["repair_actions"] == 0


def test_managed_partial_repairs_only_failed_effect():
    run = DEVELOPER_PLATFORM.create_run("Update city to Eindhoven and postcode 5611AA.", "MANAGED", ["customer.get","profile.update"],
        {"scenario":"PARTIAL","capability_arguments":{"customer.get":{"customer_id":1842},"profile.update":{"city":"Eindhoven","postcode":"5611AA"}}})
    assert run.status == "VERIFIED_SUCCESS"
    assert any(x.type == "PARTIAL_SUCCESS_DETECTED" for x in run.trace)
    repair = [DEVELOPER_PLATFORM.actions[x] for x in run.actions if DEVELOPER_PLATFORM.actions[x].purpose == "REPAIR"][0]
    assert repair.arguments == {"postcode":"5611AA"}


def test_byo_full_read_write_verify_state_machine():
    run = DEVELOPER_PLATFORM.create_run("Mark order 1842 as shipped.", "BYO_EXECUTOR", ["orders.get","orders.mark_shipped"],
        {"capability_arguments":{"orders.get":{"order_id":1842},"orders.mark_shipped":{"order_id":1842}}})
    assert run.status == "WAITING_FOR_EXECUTOR"
    run = DEVELOPER_PLATFORM.submit_result(run.pending_action_id, {"executor_result":{"status":"SUCCESS"},"observed_state":{"order.status":"PROCESSING"}})
    assert DEVELOPER_PLATFORM.actions[run.pending_action_id].capability == "orders.mark_shipped"
    run = DEVELOPER_PLATFORM.submit_result(run.pending_action_id, {"executor_result":{"status":"SUCCESS"}})
    assert DEVELOPER_PLATFORM.actions[run.pending_action_id].purpose == "VERIFY"
    run = DEVELOPER_PLATFORM.submit_result(run.pending_action_id, {"observed_state":{"order.status":"SHIPPED"}})
    assert run.status == "VERIFIED_SUCCESS"


def test_byo_false_success_requests_repair_then_reverification():
    run = DEVELOPER_PLATFORM.create_run("Update customer 1842 city to Eindhoven.", "BYO_EXECUTOR", ["customer.get","customer.update_shipping_address"],
        {"capability_arguments":{"customer.get":{"customer_id":1842},"customer.update_shipping_address":{"customer_id":1842,"city":"Eindhoven"}}})
    run = DEVELOPER_PLATFORM.submit_result(run.pending_action_id, {"observed_state":{"customer.shipping_address.city":"Deventer"}})
    run = DEVELOPER_PLATFORM.submit_result(run.pending_action_id, {"executor_result":{"status":"SUCCESS"}})
    run = DEVELOPER_PLATFORM.submit_result(run.pending_action_id, {"observed_state":{"customer.shipping_address.city":"Deventer"}})
    assert run.status == "WAITING_FOR_EXECUTOR" and DEVELOPER_PLATFORM.actions[run.pending_action_id].purpose == "REPAIR"
    run = DEVELOPER_PLATFORM.submit_result(run.pending_action_id, {"executor_result":{"status":"SUCCESS"}})
    run = DEVELOPER_PLATFORM.submit_result(run.pending_action_id, {"observed_state":{"customer.shipping_address.city":"Eindhoven"}})
    assert run.status == "VERIFIED_SUCCESS"


def test_byo_partial_effect_targets_only_missing_field():
    run = DEVELOPER_PLATFORM.create_run("Update city to Eindhoven and postcode 5611AA.", "BYO_EXECUTOR", ["customer.get","profile.update"],
        {"capability_arguments":{"customer.get":{"customer_id":1842},"profile.update":{"city":"Eindhoven","postcode":"5611AA"}}})
    run = DEVELOPER_PLATFORM.submit_result(run.pending_action_id, {"observed_state":{"customer.shipping_address.city":"Deventer","customer.shipping_address.postcode":"5610AA"}})
    run = DEVELOPER_PLATFORM.submit_result(run.pending_action_id, {"executor_result":{"status":"SUCCESS"}})
    run = DEVELOPER_PLATFORM.submit_result(run.pending_action_id, {"observed_state":{"customer.shipping_address.city":"Eindhoven","customer.shipping_address.postcode":"5610AA"}})
    repair = DEVELOPER_PLATFORM.actions[run.pending_action_id]
    assert repair.purpose == "REPAIR" and repair.arguments == {"postcode":"5611AA"}
    run = DEVELOPER_PLATFORM.submit_result(run.pending_action_id, {"executor_result":{"status":"SUCCESS"}})
    run = DEVELOPER_PLATFORM.submit_result(run.pending_action_id, {"observed_state":{"customer.shipping_address.city":"Eindhoven","customer.shipping_address.postcode":"5611AA"}})
    assert run.status == "VERIFIED_SUCCESS"


def test_ask_user_and_authorization_are_explicit_states():
    ask = DEVELOPER_PLATFORM.create_run("Send the contract to Alex.", "MANAGED", ["email.get_draft","email.send_contract"],
        {"semantic":{"question":"Which Alex?","candidates":[{"id":"alex_de_vries","label":"Alex de Vries"},{"id":"alex_janssen","label":"Alex Janssen"}],
            "capability":"email.send_contract","argument":"recipient_id"},
         "capability_arguments":{"email.get_draft":{"draft_id":"draft_91"},"email.send_contract":{"file_id":"contract_1"}}}, "NO_MODEL")
    assert ask.status == "WAITING_FOR_USER" and len(ask.question["options"]) == 2
    high = DEVELOPER_PLATFORM.create_run("Delete account 912.", "MANAGED", ["admin.delete_account"],
        {"capability_arguments":{"admin.delete_account":{"account_id":"912"}}})
    assert high.status == "WAITING_FOR_AUTHORIZATION"


def test_byo_executor_error_unknown_outcome_and_cancellation():
    run = DEVELOPER_PLATFORM.create_run("Mark order 1842 as shipped.", "BYO_EXECUTOR", ["orders.get","orders.mark_shipped"],
        {"capability_arguments":{"orders.get":{"order_id":1842},"orders.mark_shipped":{"order_id":1842}}})
    failed = DEVELOPER_PLATFORM.submit_result(run.pending_action_id, {"executor_result":{"status":"ERROR"}})
    assert failed.status == "VERIFIED_FAILURE"
    DEVELOPER_PLATFORM.reset()
    run = DEVELOPER_PLATFORM.create_run("Mark order 1842 as shipped.", "BYO_EXECUTOR", ["orders.mark_shipped"],
        {"capability_arguments":{"orders.mark_shipped":{"order_id":1842}}})
    unknown = DEVELOPER_PLATFORM.submit_result(run.pending_action_id, {"executor_result":{"status":"UNKNOWN"}})
    assert unknown.status == "WAITING_FOR_EXECUTOR" and DEVELOPER_PLATFORM.actions[unknown.pending_action_id].purpose == "VERIFY"
    assert DEVELOPER_PLATFORM.cancel(unknown.run_id).status == "CANCELLED"


def test_trace_is_ordered_safe_and_has_no_chain_of_thought_or_secrets():
    run = _managed()
    trace = DEVELOPER_PLATFORM.trace(run.run_id, "full")
    assert [x["sequence"] for x in trace["events"]] == list(range(1, len(trace["events"]) + 1))
    raw = json.dumps(trace).lower()
    assert "chain-of-thought" not in raw and "scratchpad" not in raw and "super-secret" not in raw
    assert trace["chain_of_thought_exposed"] is False


def test_http_run_trace_sse_idempotency_and_error_contract():
    payload = {"goal":"Mark order 1842 as shipped.","execution_mode":"MANAGED","capabilities":["orders.get","orders.mark_shipped"],
        "context":{"capability_arguments":{"orders.get":{"order_id":1842},"orders.mark_shipped":{"order_id":1842}}}}
    first = create_run(RunRequest(**payload), "test-run-key", "req_test")
    second = create_run(RunRequest(**payload), "test-run-key", "req_test_2")
    assert first["run_id"] == second["run_id"]
    run_id = first["run_id"]
    assert run_trace(run_id, "summary")["events"]
    response = run_events(run_id)
    assert response.media_type == "text/event-stream"


def test_capability_executor_registry_and_secret_redaction():
    result = register_executor(ExecutorRequest(id="test-http", type="HTTP", configuration={"base_url":"http://localhost","api_token":"super-secret"}, credential_ref="secret_test"))
    raw = json.dumps(result)
    assert "super-secret" not in raw and result["executor"]["credential_configured"] is True
    cap = register_capability(CapabilityRequest(id="test.read", description="Read test", executor={"executor_id":"test-http","operation":"read"}))
    assert cap["status"] == "REGISTERED" and CAPABILITIES.get("test.read") is not None


def test_managed_browser_capabilities_are_registered_with_one_executor():
    assert EXECUTORS.get("managed-edge") is not None
    for capability_id in ("browser.read_page", "browser.click", "browser.navigate"):
        capability = CAPABILITIES.get(capability_id)
        assert capability is not None
        assert capability.executor_id == "managed-edge"
        assert capability.side_effect == "READ_ONLY"


def test_openapi_and_playground_are_real_surfaces():
    schema = create_app(False).openapi()
    for path in ("/v1/runs","/v1/runs/{run_id}","/v1/runs/{run_id}/trace","/v1/runs/{run_id}/events","/v1/runs/{run_id}/state","/v1/runs/{run_id}/evidence","/v1/runs/{run_id}/frontier","/v1/actions/{action_id}","/v1/actions/{action_id}/result","/v1/executors"):
        assert path in schema["paths"]
    assert "/v1/actions/{action_id}/rollback" not in schema["paths"]
    assert "/v1/state" not in schema["paths"]
    page = playground()
    assert page.status_code == 200 and "Managed" in page.body.decode() and "BYO_EXECUTOR" in page.body.decode()
