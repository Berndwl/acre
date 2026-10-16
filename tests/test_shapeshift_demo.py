from types import SimpleNamespace

import pytest

from src.acre.capability_lab.provider import LMStudioCapabilityProvider
from src.acre.demos.shapeshift import (
    CAPABILITY_ID, CARD_IDS, acre_embedding_only, acre_llm, direct_llm, ensure_demo_capability,
    parse_card,
)
from src.acre.developer_platform.app import create_app
from src.acre.developer_platform.registry import CAPABILITIES
from src.acre.developer_platform.runtime import DEVELOPER_PLATFORM
from src.acre.ui.shapeshift_demo import SHAPESHIFT_DEMO


def test_shared_parser_computes_cards_without_model_authored_values():
    split = parse_card("split", "split €240 between 3 people")
    todo = parse_card("todo", "buy milk, eggs, bread and coffee")
    calculation = parse_card("calc", "18% of 3450")

    assert split["per_person"] == 80
    assert todo["items"] == ["milk", "eggs", "bread", "coffee"]
    assert calculation["result"] == pytest.approx(621)


def test_demo_capability_is_read_only_and_not_discoverable():
    ensure_demo_capability()
    capability = CAPABILITIES.get(CAPABILITY_ID)

    assert capability is not None
    assert capability.side_effect == "READ_ONLY"
    assert capability.discovery_enabled is False
    assert capability.authoritative_for == ["shapeshift.input"]


def test_demo_routes_are_separate_from_the_public_openapi_contract():
    app = create_app(False)
    paths = {getattr(route, "path", "") for route in app.routes}

    assert "/demos/shapeshift" in paths
    assert "/demos/shapeshift/compare" in paths
    assert "/demos/shapeshift" not in app.openapi()["paths"]
    assert "anishfn/shapeshift" in SHAPESHIFT_DEMO
    assert 'id="embedding-lane"' in SHAPESHIFT_DEMO


def test_direct_and_acre_lanes_share_parser_but_acre_adds_evidence_and_trace(monkeypatch):
    model_modes = []

    def fake_call(_self, _prompt, mode, max_tokens=192, response_format=None):
        model_modes.append(mode)
        if mode == "SHAPESHIFT_DIRECT_LLM":
            parsed = {"intent":"todo", "reason":"The input contains a shopping list."}
        else:
            parsed = {"status":"ANSWERED", "selected_fact_ids":["fact_1"], "missing_requirements":[]}
        return {"valid":True, "parsed":parsed, "model":"fake-gemma", "prompt_tokens":10,
                "output_tokens":5, "error":None, "finish_reason":"stop"}

    class FakeDecisionProvider:
        def choose(self, _request, candidates):
            assert {item.id for item in candidates} == CARD_IDS
            probabilities = {item.id:(0.9 if item.id == "todo" else 0.1 / (len(candidates) - 1)) for item in candidates}
            return SimpleNamespace(
                selected_id="todo", confidence=0.9, probabilities=probabilities,
                prediction_set=["todo"], provider="fake-embeddinggemma2",
                confidence_kind="NORMALIZED_SIMILARITY",
            )

    monkeypatch.setattr(LMStudioCapabilityProvider, "_call", fake_call)
    previous = DEVELOPER_PLATFORM._decision_provider
    DEVELOPER_PLATFORM._decision_provider = FakeDecisionProvider()
    try:
        direct = direct_llm("buy milk, eggs and bread")
        acre = acre_llm("buy milk, eggs and bread")
        embedding_only = acre_embedding_only("buy milk, eggs and bread")
    finally:
        DEVELOPER_PLATFORM._decision_provider = previous

    assert direct["intent"] == acre["intent"] == "todo"
    assert embedding_only["intent"] == "todo"
    assert direct["card"]["items"] == acre["card"]["items"]
    assert embedding_only["card"]["items"] == acre["card"]["items"]
    assert direct["evidence_refs"] == [] and direct["trace"] == []
    assert acre["evidence_refs"]
    assert acre["decision_status"] == "DECIDED"
    assert "EVIDENCE_RECORDED" in acre["trace"]
    assert "DECISION_FINALIZATION_COMPLETED" in acre["trace"]
    assert "RESPONSE_FINALIZATION_COMPLETED" in acre["trace"]
    assert embedding_only["answer"] is None
    assert embedding_only["uses_generative_llm"] is False
    assert "RESPONSE_FINALIZATION_COMPLETED" not in embedding_only["trace"]
    assert model_modes == ["SHAPESHIFT_DIRECT_LLM", "PLATFORM_RESPONSE_FINALIZATION"]
