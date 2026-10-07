from copy import deepcopy

import pytest
from fastapi import HTTPException

from src.acre.api.developer_platform_routes import (
    CapabilityDiscoveryRequest, CapabilityGroupRequest, RunRequest,
    create_capability_group, create_run, delete_capability_group,
    discover_capabilities, get_capability_group, list_capability_groups,
    update_capability_group, ResultRequest, action_result,
)
from src.acre.developer_platform.app import create_app
from src.acre.developer_platform.contracts import PlatformCapability
from src.acre.developer_platform.registry import CAPABILITIES, CAPABILITY_DISCOVERY, CAPABILITY_GROUPS
from src.acre.developer_platform.runtime import DEVELOPER_PLATFORM


@pytest.fixture(autouse=True)
def isolated_registry():
    capabilities = dict(CAPABILITIES.items); groups = dict(CAPABILITY_GROUPS.items)
    DEVELOPER_PLATFORM.reset(); CAPABILITY_DISCOVERY.invalidate()
    yield
    CAPABILITIES.items.clear(); CAPABILITIES.items.update(capabilities)
    CAPABILITY_GROUPS.items.clear(); CAPABILITY_GROUPS.items.update(groups)
    CAPABILITY_DISCOVERY.invalidate(); DEVELOPER_PLATFORM.reset()


def register(capability_id, operation="READ", *, workspace="local", enabled=True, side_effect=None):
    return CAPABILITIES.register(PlatformCapability(
        id=capability_id, description=f"{operation.title()} authoritative customer order information", domain="commerce",
        argument_schema={"type":"object","properties":{}}, side_effect=side_effect or ("READ_ONLY" if operation == "READ" else "SIDE_EFFECT"),
        executor_id="controlled-local", operation="read_fixture", workspace_id=workspace,
        operation_class=operation, entities=["order"], tags=["customer"], semantic_roles=["OBSERVE"] if operation == "READ" else [],
        discovery_enabled=enabled,
    ))


def test_public_contract_expands_to_exactly_35_operations():
    schema = create_app(False).openapi()
    operations = {(method.upper(), path) for path, item in schema["paths"].items() for method, value in item.items() if isinstance(value, dict) and "responses" in value}
    assert len(operations) == 35
    assert {("GET","/v1/capability-groups"),("POST","/v1/capability-groups"),("GET","/v1/capability-groups/{group_id}"),
        ("PUT","/v1/capability-groups/{group_id}"),("DELETE","/v1/capability-groups/{group_id}"),("POST","/v1/capabilities/discover")} <= operations


def test_group_crud_validates_members_and_does_not_delete_capabilities():
    register("test.orders.read"); register("test.orders.update", "UPDATE")
    request = CapabilityGroupRequest(id="commerce.test", name="Test orders", capability_ids=["test.orders.read"])
    created = create_capability_group(request); assert created["capability_group"]["capability_ids"] == ["test.orders.read"]
    assert get_capability_group("commerce.test")["capability_group"]["name"] == "Test orders"
    updated = update_capability_group("commerce.test", request.model_copy(update={"capability_ids":["test.orders.read","test.orders.update"]}))
    assert len(updated["capability_group"]["capability_ids"]) == 2
    assert list_capability_groups()["capability_groups"]
    delete_capability_group("commerce.test"); assert CAPABILITIES.get("test.orders.read") is not None
    with pytest.raises(HTTPException): create_capability_group(request.model_copy(update={"id":"bad","capability_ids":["missing"]}))


def test_discovery_hard_filters_crud_disabled_and_workspace_before_ranking():
    register("scope.read"); register("scope.create", "CREATE"); register("scope.delete", "DELETE")
    register("scope.hidden", enabled=False); register("scope.other", workspace="other")
    response = discover_capabilities(CapabilityDiscoveryRequest(query="show customer order", strategy="LEXICAL", top_k=20))
    ids = {row["capability_id"] for row in response["candidates"]}
    assert "scope.read" in ids
    assert not {"scope.create","scope.delete","scope.hidden","scope.other"} & ids
    enabled = discover_capabilities(CapabilityDiscoveryRequest(query="customer order", strategy="LEXICAL", top_k=20,
        allowed_operations=["READ","CREATE"], denied_operations=["DELETE"]))
    assert "scope.create" in {row["capability_id"] for row in enabled["candidates"]}


def test_groups_auto_hybrid_and_explicit_modes_keep_distinct_semantics():
    register("mode.read"); register("mode.update", "UPDATE")
    create_capability_group(CapabilityGroupRequest(id="mode.group", name="Mode", capability_ids=["mode.read","mode.update"]))
    explicit = create_run(RunRequest(goal="update customer order", execution_mode="BYO_EXECUTOR", capabilities=["mode.update"], semantic_policy="NO_MODEL"), None, None)
    assert explicit["capability_mode"] == "EXPLICIT" and explicit["capabilities"] == ["mode.update"]
    groups = create_run(RunRequest(goal="show customer order", execution_mode="BYO_EXECUTOR", capability_mode="GROUPS",
        capability_groups=["mode.group"], capability_policy={"retrieval_strategy":"LEXICAL"}, semantic_policy="NO_MODEL"), None, None)
    assert set(groups["capabilities"]) == {"mode.read","mode.update"}
    auto = create_run(RunRequest(goal="show customer order", execution_mode="BYO_EXECUTOR", capability_mode="AUTO",
        capability_policy={"retrieval_strategy":"LEXICAL"}, semantic_policy="NO_MODEL"), None, None)
    assert "mode.read" in auto["capabilities"] and "mode.update" not in auto["capabilities"]
    hybrid = create_run(RunRequest(goal="show customer order", execution_mode="BYO_EXECUTOR", capability_mode="HYBRID",
        capabilities=["mode.update"], capability_groups=["mode.group"], capability_policy={"allowed_operations":["READ"],"retrieval_strategy":"LEXICAL"}, semantic_policy="NO_MODEL"), None, None)
    assert "mode.read" in hybrid["capabilities"] and "mode.update" not in hybrid["capabilities"]


def test_deny_wins_and_delete_needs_explicit_policy():
    register("policy.read"); register("policy.delete", "DELETE", side_effect="HIGH_IMPACT")
    denied = CAPABILITY_DISCOVERY.discover("delete customer order", strategy="LEXICAL", top_k=20,
        allowed_operations=["READ","DELETE"], denied_operations=["DELETE"], allow_high_impact=True)
    assert "policy.delete" not in {row["capability_id"] for row in denied["candidates"]}
    allowed = CAPABILITY_DISCOVERY.discover("delete customer order", strategy="LEXICAL", top_k=20,
        allowed_operations=["DELETE"], allow_high_impact=True)
    assert "policy.delete" in {row["capability_id"] for row in allowed["candidates"]}


def test_semantic_failure_falls_back_to_lexical_without_policy_bypass(monkeypatch):
    register("fallback.read"); register("fallback.delete", "DELETE")
    monkeypatch.setattr(CAPABILITY_DISCOVERY.embeddings, "embed", lambda _texts: (_ for _ in ()).throw(OSError("offline")))
    result = CAPABILITY_DISCOVERY.discover("show customer order", strategy="HYBRID", top_k=20)
    assert result["retrieval"]["fallback_used"] is True and result["retrieval"]["strategy"] == "LEXICAL"
    assert "fallback.delete" not in {row["capability_id"] for row in result["candidates"]}


def test_registry_update_delete_and_500_scale_are_bounded():
    for index in range(500):
        CAPABILITIES.register(PlatformCapability(id=f"scale.read_{index}",description=f"Read record number {index}",domain="scale",
            operation_class="READ",entities=["record"],tags=[str(index)]))
    first = CAPABILITY_DISCOVERY.discover("read record number 381", strategy="LEXICAL", top_k=8)
    assert first["retrieval"]["candidate_pool"] >= 500 and len(first["candidates"]) == 8
    item = CAPABILITIES.get("scale.read_381"); item.description = "Retrieve the unique albatross record"; CAPABILITIES.register(item)
    assert CAPABILITY_DISCOVERY.discover("unique albatross", strategy="LEXICAL", top_k=1)["candidates"][0]["capability_id"] == "scale.read_381"
    CAPABILITIES.delete("scale.read_381")
    assert "scale.read_381" not in {row["capability_id"] for row in CAPABILITY_DISCOVERY.discover("unique albatross", strategy="LEXICAL", top_k=20)["candidates"]}


def test_frontier_requirement_drives_fresh_discovery_during_verified_byo_run():
    create_capability_group(CapabilityGroupRequest(id="orders.workflow",name="Orders",capability_ids=["orders.get","orders.mark_shipped"]))
    run = create_run(RunRequest(goal="Mark order 1842 as shipped",execution_mode="BYO_EXECUTOR",semantic_policy="NO_MODEL",
        capability_mode="GROUPS",capability_groups=["orders.workflow"],capability_policy={"allowed_operations":["READ","UPDATE"],"retrieval_strategy":"LEXICAL"}),None,None)
    run = action_result(run["pending_action"]["action_id"],ResultRequest(executor_result={"status":"SUCCESS"},observed_state={"order.id":1842,"order.status":"PROCESSING"}))
    run = action_result(run["pending_action"]["action_id"],ResultRequest(executor_result={"status":"SUCCESS"},observed_state={}))
    run = action_result(run["pending_action"]["action_id"],ResultRequest(executor_result={"status":"SUCCESS"},observed_state={"order.id":1842,"order.status":"SHIPPED"}))
    history = run["capability_discovery"]["history"]
    assert run["status"] == "VERIFIED_SUCCESS"
    assert [row["frontier_requirement"] for row in history] == ["orders.get","orders.mark_shipped"]
    assert history[0]["query"] != history[1]["query"]
