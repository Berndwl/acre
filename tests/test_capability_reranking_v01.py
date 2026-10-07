from copy import deepcopy
from time import sleep

import pytest

from src.acre.api.developer_platform_routes import RunRequest, create_run
from src.acre.developer_platform.contracts import CapabilityGroup, PlatformCapability
from src.acre.developer_platform.discovery import CapabilityDiscoveryService, CapabilityGroupRegistry
from src.acre.developer_platform.registry import CAPABILITIES, CAPABILITY_DISCOVERY, CAPABILITY_GROUPS
from src.acre.developer_platform.runtime import DEVELOPER_PLATFORM


class Registry:
    def __init__(self): self.items = {}
    def register(self, item): self.items[item.id] = item
    def get(self, item_id): return self.items.get(item_id)
    def objects(self): return list(self.items.values())


class Embeddings:
    model = "test-embedding"
    def embed(self, texts):
        return [[float("tracking" in text.lower()), float("customer" in text.lower()), 1.0] for text in texts]


class ReverseReranker:
    model_id = "real-contract-test-reranker"
    def rerank(self, query, candidates, limit):
        rows = list(reversed(candidates))[:limit]
        return [{"capability_id":row["capability_id"],"raw_score":float(len(rows)-i),"rank":i+1} for i,row in enumerate(rows)]


class FailingReranker:
    model_id = "failing-reranker"
    def rerank(self, query, candidates, limit): raise OSError("provider unavailable")


@pytest.fixture
def service():
    registry = Registry(); groups = CapabilityGroupRegistry()
    for item in [
        PlatformCapability("carrier.get_tracking","Retrieve carrier shipment tracking events",domain="logistics",operation_class="READ",entities=["shipment"],tags=["tracking"]),
        PlatformCapability("orders.get","Retrieve customer order state",domain="commerce",operation_class="READ",entities=["order"],tags=["customer"]),
        PlatformCapability("orders.delete","Delete customer order",domain="commerce",operation_class="DELETE",side_effect="HIGH_IMPACT",entities=["order"]),
        PlatformCapability("hidden.read","Hidden tracking capability",domain="logistics",operation_class="READ",discovery_enabled=False),
        PlatformCapability("foreign.read","Foreign tracking capability",domain="logistics",operation_class="READ",workspace_id="foreign"),
    ]: registry.register(item)
    return CapabilityDiscoveryService(registry,groups,Embeddings(),ReverseReranker())


def test_always_rerank_only_reorders_hard_filtered_input(service):
    result = service.discover("find shipment tracking",allowed_operations=["READ"],top_k=1,strategy="HYBRID",
        reranking={"mode":"ALWAYS","retrieve_top_n":2,"final_top_k":1,"timeout_seconds":10})
    ids = [row["capability_id"] for row in result["candidates"]]
    assert ids == ["orders.get"]
    assert not {"orders.delete","hidden.read","foreign.read"} & set(ids)
    assert result["retrieval"]["reranking"]["invoked"] is True
    assert "rerank_score" in result["candidates"][0]


def test_conditional_can_skip_without_loading_provider(service):
    result = service.discover("shipment tracking",top_k=1,strategy="LEXICAL",reranking={"mode":"CONDITIONAL",
        "retrieve_top_n":2,"final_top_k":1,"rule":"MARGIN","top_margin_max":-1})
    assert result["retrieval"]["reranking"]["evaluated"] is True
    assert result["retrieval"]["reranking"]["invoked"] is False
    assert result["candidates"][0]["capability_id"] == "carrier.get_tracking"


def test_provider_failure_falls_back_to_bounded_hybrid(service):
    service.reranker = FailingReranker()
    baseline = service.discover("shipment tracking",top_k=2,strategy="HYBRID")
    failed = service.discover("shipment tracking",top_k=1,strategy="HYBRID",
        reranking={"mode":"ALWAYS","retrieve_top_n":2,"final_top_k":1,"timeout_seconds":10})
    assert failed["retrieval"]["reranking"]["failed"] is True
    assert failed["retrieval"]["reranking"]["fallback"] == "HYBRID"
    assert failed["candidates"][0]["capability_id"] == baseline["candidates"][0]["capability_id"]
    assert len(failed["candidates"]) == 1


def test_invalid_reranker_ids_cannot_reintroduce_capability(service):
    class Inventing:
        model_id = "bad"
        def rerank(self, query, candidates, limit): return [{"capability_id":"orders.delete","raw_score":99,"rank":1}]
    service.reranker = Inventing()
    result = service.discover("shipment tracking",top_k=1,strategy="HYBRID",
        reranking={"mode":"ALWAYS","retrieve_top_n":2,"final_top_k":1,"timeout_seconds":10})
    assert result["retrieval"]["reranking"]["failed"] is True
    assert result["candidates"][0]["capability_id"] != "orders.delete"


def test_timeout_returns_promptly_to_hybrid_fallback(service):
    class Slow:
        model_id = "slow"
        def rerank(self, query, candidates, limit): sleep(.2); return []
    service.reranker = Slow()
    result = service.discover("shipment tracking",top_k=1,strategy="HYBRID",
        reranking={"mode":"ALWAYS","retrieve_top_n":2,"final_top_k":1,"timeout_seconds":.01})
    assert result["retrieval"]["reranking"]["failed"] is True
    assert "TimeoutError" in result["retrieval"]["reranking"]["error"]
    assert result["candidates"]


def test_runtime_emits_rerank_trace_and_rediscovery_per_frontier(monkeypatch):
    old_caps, old_groups, old_reranker = dict(CAPABILITIES.items), dict(CAPABILITY_GROUPS.items), CAPABILITY_DISCOVERY.reranker
    try:
        DEVELOPER_PLATFORM.reset(); CAPABILITIES.items.clear(); CAPABILITY_GROUPS.items.clear(); CAPABILITY_DISCOVERY.invalidate()
        for capability_id, description in [("code.read_file","Read source code"),("confluence.get_page","Read architecture documentation")]:
            CAPABILITIES.register(PlatformCapability(capability_id,description,domain="engineering",operation_class="READ",
                executor_id="controlled-local",operation="read_fixture",tags=["architecture","code"],semantic_roles=["OBSERVE"]))
        CAPABILITY_GROUPS.register(CapabilityGroup("engineering.all","Engineering",capability_ids=["code.read_file","confluence.get_page"]),CAPABILITIES)
        CAPABILITY_DISCOVERY.reranker = ReverseReranker()
        body = create_run(RunRequest(goal="Explain legacy mapper from code and architecture documentation",execution_mode="MANAGED",
            semantic_policy="NO_MODEL",capability_mode="GROUPS",capability_groups=["engineering.all"],
            capability_policy={"retrieval_strategy":"LEXICAL","allowed_operations":["READ"],"max_auto_candidates":2,
                "reranking":{"mode":"ALWAYS","retrieve_top_n":2,"final_top_k":2,"timeout_seconds":10}},
            context={"plan":["code.read_file","confluence.get_page"],"fixture_state":{"answer":"legacy migration"}}),None,None)
        kinds = [row.type for row in DEVELOPER_PLATFORM.runs[body["run_id"]].trace]
        assert body["status"] == "VERIFIED_SUCCESS"
        assert kinds.count("CAPABILITY_RERANK_COMPLETED") >= 3  # initial + one cycle per frontier
        assert kinds.count("CAPABILITY_DISCOVERY_STARTED") >= 3
    finally:
        CAPABILITIES.items.clear(); CAPABILITIES.items.update(old_caps); CAPABILITY_GROUPS.items.clear(); CAPABILITY_GROUPS.items.update(old_groups)
        CAPABILITY_DISCOVERY.reranker = old_reranker; CAPABILITY_DISCOVERY.invalidate(); DEVELOPER_PLATFORM.reset()
