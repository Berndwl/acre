from types import SimpleNamespace

import pytest

from src.acre.developer_platform.contracts import PlatformCapability
from src.acre.developer_platform.decision_maker import (
    DecisionCandidate, DecisionRequest, EmbeddingGemma2ChoiceProvider, MediaPipeDecisionMakerReranker,
    MediaPipeEmbeddingGemma2DecisionProvider, decision_provider_from_env,
)
from src.acre.developer_platform.discovery import CapabilityDiscoveryService, CapabilityGroupRegistry
from src.acre.developer_platform.embeddings import EmbeddingGemma2Embeddings
from src.acre.developer_platform.runtime import DeveloperPlatformRuntime
from src.acre.developer_platform.contracts import RunRecord


class Registry:
    def __init__(self):
        self.items = {}

    def register(self, item):
        self.items[item.id] = item

    def get(self, item_id):
        return self.items.get(item_id)

    def objects(self):
        return list(self.items.values())


class RoleAwareEmbeddings:
    model = "role-aware-test"

    def __init__(self):
        self.cache_namespace = "role-aware-test:v1:2d"
        self.calls = []

    def embed(self, texts, *, role="GENERIC"):
        self.calls.append((role, list(texts)))
        rows = []
        for text in texts:
            lower = text.lower()
            if role == "QUERY":
                rows.append([1.0, 0.0] if "shipment" in lower else [0.0, 1.0])
            else:
                rows.append([1.0, 0.0] if "tracking" in lower else [0.0, 1.0])
        return rows


def make_service(embeddings=None, shadow_reranker=None):
    registry = Registry()
    registry.register(PlatformCapability(
        "carrier.tracking", "Retrieve carrier tracking events", domain="logistics",
        operation_class="READ", entities=["shipment"], tags=["tracking"],
    ))
    registry.register(PlatformCapability(
        "customer.profile", "Retrieve a customer profile", domain="customer",
        operation_class="READ", entities=["customer"], tags=["profile"],
    ))
    return CapabilityDiscoveryService(
        registry, CapabilityGroupRegistry(), embeddings or RoleAwareEmbeddings(),
        shadow_reranker=shadow_reranker,
    )


def test_semantic_retrieval_uses_native_roles_and_provider_namespaced_caches():
    embeddings = RoleAwareEmbeddings()
    service = make_service(embeddings)

    first = service.discover("find shipment", strategy="SEMANTIC", top_k=2)
    assert first["candidates"][0]["capability_id"] == "carrier.tracking"
    assert [call[0] for call in embeddings.calls] == ["DOCUMENT", "QUERY"]
    assert first["retrieval"]["embedding_namespace"] == "role-aware-test:v1:2d"

    service.discover("find shipment", strategy="SEMANTIC", top_k=2)
    assert len(embeddings.calls) == 2

    embeddings.cache_namespace = "role-aware-test:v2:2d"
    service.discover("find shipment", strategy="SEMANTIC", top_k=2)
    assert [call[0] for call in embeddings.calls[-2:]] == ["DOCUMENT", "QUERY"]


def test_embeddinggemma_uses_task_prompts_and_normalizes_after_matryoshka_truncation():
    class Rows:
        def tolist(self):
            return [[3.0, 4.0] + [99.0] * 766]

    class Model:
        def __init__(self):
            self.calls = []

        def encode(self, texts, **kwargs):
            self.calls.append((list(texts), kwargs))
            return Rows()

    provider = EmbeddingGemma2Embeddings(dimensions=256, precision="fp32")
    provider._model = Model()
    query = provider.embed(["where is the shipment"], role="QUERY")
    document = provider.embed(["carrier timeline"], role="DOCUMENT")

    assert provider._model.calls[0][1]["prompt_name"] == "SearchQuery"
    assert provider._model.calls[1][1]["prompt_name"] == "Document"
    assert len(query[0]) == len(document[0]) == 256
    assert sum(value * value for value in query[0]) == pytest.approx(1.0)


def test_embeddinggemma_rejects_unsafe_fp16_and_unsupported_dimensions():
    with pytest.raises(ValueError, match="FP16"):
        EmbeddingGemma2Embeddings(precision="fp16")
    with pytest.raises(ValueError, match="dimensions"):
        EmbeddingGemma2Embeddings(dimensions=384)


def test_text_only_profile_is_explicit_and_has_its_own_cache_namespace(monkeypatch):
    import sys
    calls = []
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(float32="fp32", bfloat16="bf16"))
    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(SentenceTransformer=lambda *args, **kwargs: calls.append(kwargs) or object()))
    default = EmbeddingGemma2Embeddings(device="cpu",precision="fp32")
    text = EmbeddingGemma2Embeddings(device="cpu",precision="fp32",text_only=True)
    default._load()
    text._load()
    assert "config_kwargs" not in calls[0]
    assert calls[1]["config_kwargs"] == {"vision_config":None,"audio_config":None}
    assert text.cache_namespace == default.cache_namespace + ":text-only"


def test_embeddinggemma_choice_is_bounded_role_aware_and_labels_similarity_confidence():
    embeddings = RoleAwareEmbeddings()
    provider = EmbeddingGemma2ChoiceProvider(embeddings, ambiguity_margin=0.01, temperature=0.1)
    result = provider.choose(
        DecisionRequest("The shipment has no recent tracking event.", "Choose the appropriate next step."),
        [
            DecisionCandidate("REQUEST_DOCUMENT", "Ask the customer for another document."),
            DecisionCandidate("CHECK_TRACKING", "Investigate missing carrier tracking events."),
        ],
    )

    assert result.selected_id == "CHECK_TRACKING"
    assert set(result.probabilities) == {"REQUEST_DOCUMENT", "CHECK_TRACKING"}
    assert sum(result.probabilities.values()) == pytest.approx(1.0)
    assert result.prediction_set == ["CHECK_TRACKING"]
    assert result.confidence_kind == "NORMALIZED_SIMILARITY"
    assert [role for role, _ in embeddings.calls] == ["QUERY", "DOCUMENT"]

    provider.choose(
        DecisionRequest("The shipment remains blocked.", "Choose the appropriate next step."),
        [
            DecisionCandidate("REQUEST_DOCUMENT", "Ask the customer for another document."),
            DecisionCandidate("CHECK_TRACKING", "Investigate missing carrier tracking events."),
        ],
    )
    assert [role for role, _ in embeddings.calls] == ["QUERY", "DOCUMENT", "QUERY"]


def test_decision_provider_reuses_the_embeddinggemma_retrieval_instance(monkeypatch):
    monkeypatch.setenv("ACRE_DECISION_PROVIDER", "EMBEDDINGGEMMA2")
    embeddings = EmbeddingGemma2Embeddings(dimensions=256, local_files_only=True)

    provider = decision_provider_from_env(embeddings)

    assert isinstance(provider, EmbeddingGemma2ChoiceProvider)
    assert provider.embeddings is embeddings


class FakeQuestion:
    def __init__(self, **kwargs):
        self.kwargs = kwargs


class FakeDecisionApi:
    ChoiceQuestion = FakeQuestion


class FakeMaker:
    def __init__(self):
        self.prewarmed = []

    def prewarm_choice(self, question):
        self.prewarmed.append(question)

    def evaluate_choice(self, context, question):
        return SimpleNamespace(
            selected_key="carrier.tracking",
            confidence=.82,
            probabilities={"carrier.tracking":.82, "customer.profile":.18},
            prediction_set=["carrier.tracking"],
        )


def test_mediapipe_decision_is_bounded_and_reuses_prewarmed_question():
    maker = FakeMaker()
    provider = MediaPipeEmbeddingGemma2DecisionProvider(
        "unused-in-injected-test.litertlm",
        maker_factory=lambda _path, _tokens: (maker, FakeDecisionApi),
    )
    candidates = [
        DecisionCandidate("carrier.tracking", "Read shipment and carrier tracking events."),
        DecisionCandidate("customer.profile", "Read customer profile fields."),
    ]
    request = DecisionRequest("Where did the shipment stop?")

    first = provider.choose(request, candidates)
    second = provider.choose(request, candidates)

    assert first.selected_id == second.selected_id == "carrier.tracking"
    assert first.probabilities["carrier.tracking"] == pytest.approx(.82)
    assert len(maker.prewarmed) == 1
    assert set(maker.prewarmed[0].kwargs["criteria"]) == {"carrier.tracking", "customer.profile"}


def test_out_of_scope_decision_id_is_rejected():
    class InventingMaker(FakeMaker):
        def evaluate_choice(self, context, question):
            return SimpleNamespace(selected_key="admin.delete", confidence=.99, probabilities={"admin.delete":.99})

    provider = MediaPipeEmbeddingGemma2DecisionProvider(
        "unused.litertlm",
        maker_factory=lambda _path, _tokens: (InventingMaker(), FakeDecisionApi),
    )
    with pytest.raises(RuntimeError, match="out-of-scope"):
        provider.choose(DecisionRequest("read shipment"), [
            DecisionCandidate("carrier.tracking", "Read tracking."),
            DecisionCandidate("customer.profile", "Read profile."),
        ])


def test_decision_shadow_records_comparison_but_never_changes_retrieval_order():
    class ReverseShadow:
        model_id = "shadow-test"

        def rerank(self, query, candidates, limit):
            rows = list(reversed(candidates))[:limit]
            return [
                {"capability_id": row["capability_id"], "raw_score": float(len(rows) - index), "rank": index + 1}
                for index, row in enumerate(rows)
            ]

    service = make_service(shadow_reranker=ReverseShadow())
    baseline = make_service().discover("find shipment", strategy="SEMANTIC", top_k=2)
    shadowed = service.discover("find shipment", strategy="SEMANTIC", top_k=2)

    assert [row["capability_id"] for row in shadowed["candidates"]] == [
        row["capability_id"] for row in baseline["candidates"]
    ]
    shadow = shadowed["retrieval"]["decision_shadow"]
    assert shadow["invoked"] is True and shadow["failed"] is False
    assert shadow["affects_selection"] is False
    assert shadow["candidate_order"] == list(reversed([row["capability_id"] for row in baseline["candidates"]]))


def test_mediapipe_reranker_preserves_candidate_ids_and_scores():
    maker = FakeMaker()
    provider = MediaPipeEmbeddingGemma2DecisionProvider(
        "unused.litertlm", maker_factory=lambda _path, _tokens: (maker, FakeDecisionApi),
    )
    reranker = MediaPipeDecisionMakerReranker(provider)
    result = reranker.rerank("shipment", [
        {"capability_id":"customer.profile", "text":"Read profile."},
        {"capability_id":"carrier.tracking", "text":"Read tracking."},
    ], 2)
    assert [row["capability_id"] for row in result] == ["carrier.tracking", "customer.profile"]
    assert result[0]["raw_score"] == pytest.approx(.82)


def test_missing_decision_asset_falls_back_without_changing_candidates(monkeypatch, tmp_path):
    monkeypatch.setenv("ACRE_CAPABILITY_RERANK_PROVIDER", "MEDIAPIPE_DECISION")
    monkeypatch.setenv("ACRE_DECISION_MODEL_PATH", str(tmp_path / "missing.litertlm"))
    service = make_service()
    baseline = service.discover("find shipment", strategy="SEMANTIC", top_k=2)
    result = service.discover(
        "find shipment", strategy="SEMANTIC", top_k=1,
        reranking={"mode":"ALWAYS", "retrieve_top_n":2, "final_top_k":1, "timeout_seconds":1},
    )
    assert result["retrieval"]["reranking"]["failed"] is True
    assert result["retrieval"]["reranking"]["fallback"] == "HYBRID"
    assert result["candidates"][0]["capability_id"] == baseline["candidates"][0]["capability_id"]


def test_runtime_emits_non_authoritative_shadow_trace():
    runtime = DeveloperPlatformRuntime()
    run = RunRecord("run_test", "req_test", "local", "read shipment", "MANAGED", [], "NO_MODEL", {}, {})
    runtime._decision_shadow_events(run, {"decision_shadow": {
        "enabled":True, "invoked":True, "failed":False, "model":"shadow-test", "latency_ms":3.2,
        "candidate_order":["carrier.tracking"], "scores":{"carrier.tracking":.8},
        "agrees_with_retrieval":True,
    }}, "initial_goal")
    assert run.trace[-1].type == "CAPABILITY_DECISION_SHADOW_COMPLETED"
    assert run.trace[-1].data["affects_selection"] is False
    assert run.trace[-1].provenance["source"] == "MODEL_PROPOSAL"
