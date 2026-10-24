"""Retrieval, protocol and state-preservation regressions for the new shadcn path."""
import json

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from acre.reference_app.edge.catalog import CATALOG, EXAMPLES
from acre.reference_app.edge.contracts import GenerateRequest, UISpec
from acre.reference_app.edge.engine import EdgeEngine


def generate(engine, prompt, previous=None, **kwargs):
    return engine.generate(GenerateRequest(prompt=prompt, previous=previous, retrieval="lexical", **kwargs))


@pytest.mark.parametrize("example,expected", list(zip(EXAMPLES, [["Metrics", "BarChart"], ["Form"], ["Tasks"], ["Pricing"]])))
def test_examples_select_real_patterns(example, expected):
    result = generate(EdgeEngine(), example["prompt"])
    assert result["diagnostics"]["selected"] == expected
    assert result["diagnostics"]["llm_calls"] == 0
    UISpec.model_validate(result["spec"])


def test_followup_preserves_user_interaction_and_removal():
    engine = EdgeEngine()
    spec = UISpec.model_validate(generate(engine, "Maak een takenlijst")["spec"])
    spec.blocks[0].content.items[1].done = True
    result = generate(engine, "Voeg een tabel toe", previous=spec)
    assert [block["content"]["component"] for block in result["spec"]["blocks"]] == ["Tasks", "DataTable"]
    assert result["spec"]["blocks"][0]["content"]["items"][1]["done"] is True
    removed = generate(engine, "Verwijder de tabel", previous=UISpec.model_validate(result["spec"]))
    assert len(removed["spec"]["blocks"]) == 1
    assert spec.blocks[0].content.items[1].done is True


def test_layout_only_followup_and_unknown_question_preserve_state():
    engine = EdgeEngine()
    spec = UISpec.model_validate(generate(engine, "Toon een dashboard")["spec"])
    result = generate(engine, "Zet ze naast elkaar", previous=spec)
    assert result["spec"]["layout"] == "grid"
    assert len(result["spec"]["blocks"]) == 2
    unknown = generate(engine, "Hello how are you?", previous=spec)
    assert unknown["diagnostics"]["status"] == "needs_clarification"
    assert unknown["spec"] == spec.model_dump()


@pytest.mark.parametrize("prompt,component,first", [
    ("Toon grafiek: Jan=12, Feb=18", "BarChart", {"label": "Jan", "value": 12.0}),
    ("Toon kerncijfers: omzet=1250, klanten=20", "Metrics", {"label": "omzet", "value": "1250", "detail": "Uit je invoer"}),
    ("Maak takenlijst: Ontwerp, Bouw, Test", "Tasks", {"label": "Ontwerp", "done": False}),
])
def test_explicit_user_values_are_grounded(prompt, component, first):
    block = generate(EdgeEngine(), prompt)["spec"]["blocks"][0]
    assert block["source"] == "input"
    assert block["content"]["component"] == component
    assert block["content"]["items"][0] == first


def test_markdown_table_is_user_data():
    block = generate(EdgeEngine(), "Toon tabel:\nNaam | Status\n--- | ---\nNoor | Actief")["spec"]["blocks"][0]
    assert block["source"] == "input"
    assert block["content"]["rows"] == [["Noor", "Actief"]]


def test_edit_updates_targeted_values_and_retains_other_components():
    engine = EdgeEngine()
    spec = UISpec.model_validate(generate(engine, "Toon grafiek en takenlijst")["spec"])
    spec.blocks[1].content.items[0].done = True
    result = generate(engine, 'Wijzig grafiek "Nieuwe omzet": Jan=40, Feb=60', previous=spec)
    assert result["spec"]["blocks"][0]["title"] == "Nieuwe omzet"
    assert result["spec"]["blocks"][0]["content"]["items"][0]["value"] == 40.0
    assert result["spec"]["blocks"][1]["content"]["items"][0]["done"] is True


def test_provided_data_overrides_demo_and_is_not_fabricated():
    result = generate(EdgeEngine(), "Toon tabel", data={"DataTable": {"component": "DataTable", "columns": ["Naam"], "rows": [["Eigen klant"]]}})
    block = result["spec"]["blocks"][0]
    assert block["source"] == "provided"
    assert block["content"]["rows"] == [["Eigen klant"]]


@pytest.mark.parametrize("payload", [
    {"prompt": " "},
    {"prompt": "x", "data": {"DataTable": {"component": "DataTable", "columns": ["A"], "rows": [["x", "y"]]}}},
    {"prompt": "x", "data": {"Tasks": {"component": "Summary", "text": "x"}}},
    {"prompt": "x", "previous": {"blocks": [{"id": "x", "title": "x", "content": {"component": "Script", "src": "https://evil.invalid"}}]}},
    {"prompt": "x", "data": {"Form": {"component": "Form", "fields": [{"name": "a", "label": "A", "onClick": "eval()"}]}}},
    {"prompt": "x", "data": {"BarChart": {"component": "BarChart", "items": [{"label": "a", "value": float("nan")}]}}},
])
def test_contract_rejects_malformed_or_executable_payloads(payload):
    with pytest.raises(ValidationError):
        GenerateRequest.model_validate(payload)


class FakeEmbeddings:
    dimensions = 8
    model = "test-model"
    cache_namespace = "test-provider-v1"

    def __init__(self):
        self.calls = []

    def embed(self, texts, role="GENERIC"):
        self.calls.append((list(texts), role))
        return np.eye(8).tolist() if role == "DOCUMENT" else [np.eye(8)[2].tolist() for _ in texts]


def test_roles_semantic_retrieval_cache_and_disk_index(tmp_path):
    provider = FakeEmbeddings()
    path = tmp_path / "catalog.npz"
    engine = EdgeEngine(provider=provider, index_path=path)
    engine.prepare(persist=True)
    request = GenerateRequest(prompt="visualise performance over time")
    first, second = engine.generate(request), engine.generate(request)
    assert first["diagnostics"]["mode"] == "hybrid"
    assert first["diagnostics"]["selected"] == ["BarChart"]
    assert second["diagnostics"]["cache_hit"] is True
    assert [role for _, role in provider.calls] == ["DOCUMENT", "QUERY"]
    restored = EdgeEngine(provider=provider, index_path=path)
    restored.prepare()
    assert len(provider.calls) == 2
    provider.cache_namespace = "test-provider-v2"
    restored.prepare()
    assert provider.calls[-1][1] == "DOCUMENT"
    assert len(provider.calls) == 3


def test_provider_failure_is_visible_and_backed_off(tmp_path):
    class Broken(FakeEmbeddings):
        def embed(self, *args, **kwargs):
            self.calls.append("failure")
            raise RuntimeError("Sensitive internal details must not go to client")
    provider = Broken()
    engine = EdgeEngine(provider=provider, index_path=tmp_path / "none.npz")
    for _ in range(2):
        result = engine.generate(GenerateRequest(prompt="Toon een tabel"))
        assert result["diagnostics"]["mode"] == "lexical"
        assert result["diagnostics"]["model"] is None
        assert result["diagnostics"]["fallback"] == "RuntimeError"
        assert "Sensitive" not in json.dumps(result)
    assert len(provider.calls) == 1


def test_similar_high_semantic_scores_abstain(tmp_path):
    class Ambiguous(FakeEmbeddings):
        def embed(self, texts, role="GENERIC"):
            if role == "DOCUMENT":
                return np.eye(8).tolist()
            return [[0.7] * 8 for _ in texts]
    result = EdgeEngine(provider=Ambiguous(), index_path=tmp_path / "none.npz").generate(GenerateRequest(prompt="Hello how are you?"))
    assert result["diagnostics"]["selected"] == []
    assert result["diagnostics"]["status"] == "needs_clarification"


def test_stream_contract_assets_schema_and_rejection(monkeypatch):
    from acre.reference_app.edge import api
    monkeypatch.setattr(api, "ENGINE", EdgeEngine())
    app = FastAPI()
    app.include_router(api.router)
    with TestClient(app) as client:
        assert client.get("/genui/v2").status_code == 200
        assert client.get("/api/genui/v2/assets/edge.js").status_code == 200
        assert client.get("/api/genui/v2/assets/unknown.js").status_code == 404
        assert len(client.get("/api/genui/v2/catalog").json()["components"]) == len(CATALOG)
        schema = client.get("/api/genui/v2/schema").json()
        assert "discriminator" in json.dumps(schema)
        response = client.post("/api/genui/v2/stream", json={"prompt": "Toon kerncijfers en grafiek", "retrieval": "lexical"})
        assert response.headers["content-type"].startswith("application/x-ndjson")
        events = [json.loads(line) for line in response.text.splitlines()]
        assert [event["type"] for event in events] == ["start", "message", "layout", "block", "block", "done"]
        assert len(events[-1]["spec"]["blocks"]) == 2
        assert client.post("/api/genui/v2/generate", json={"prompt": " "}).status_code == 422
