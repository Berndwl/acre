"""Tests for Retrieval-First Generative UI in ACRE."""

from types import SimpleNamespace
from typing import List, Sequence

import pytest

from src.acre.retrieval_ui.arbitrator import AcreUiArbitrator
from src.acre.retrieval_ui.components import (
    ALL_COMPONENTS, ATOMIC_COMPONENTS, COMPOSITE_PATTERNS, COMPONENT_REGISTRY,
)
from src.acre.retrieval_ui.composer import (
    DeterministicComposer, parse_component_slots, safe_arithmetic_eval,
)
from src.acre.retrieval_ui.decomposer import MultiIntentDecomposer
from src.acre.retrieval_ui.engine import RetrievalUiEngine
from src.acre.retrieval_ui.feedback import FeedbackMemoryStore
from src.acre.retrieval_ui.retriever import ComponentRetriever


class MockEmbeddings:
    """Deterministic embedding provider for fast isolated unit testing."""

    def __init__(self, dim: int = 16) -> None:
        self.dim = dim
        self.calls: List[str] = []

    def embed(self, texts: Sequence[str], *, role: str = "GENERIC") -> List[List[float]]:
        rows = []
        for text in texts:
            self.calls.append(f"{role}:{text[:20]}")
            lower = text.lower()
            vec = [0.0] * self.dim
            # Map keyword cues to specific dimensions
            if "split" in lower or "verdeel" in lower:
                vec[0] = 1.0
            elif "calc" in lower or "%" in lower or "bereken" in lower or "*" in lower:
                vec[1] = 1.0
            elif "buy" in lower or "todo" in lower or "boodschappen" in lower or "milk" in lower:
                vec[2] = 1.0
            elif "timer" in lower or "focus" in lower or "min" in lower:
                vec[3] = 1.0
            elif "flight" in lower or "trip" in lower or "paris" in lower:
                vec[4] = 1.0
            elif "hotel" in lower or "expense" in lower or "spent" in lower:
                vec[5] = 1.0
            elif "groepsreis" in lower or "group trip" in lower:
                vec[0] = 0.5
                vec[4] = 0.5
                vec[5] = 0.5
            else:
                vec[15] = 1.0
            rows.append(vec)
        return rows


def test_catalog_integrity():
    assert len(ATOMIC_COMPONENTS) == 19
    assert len(COMPOSITE_PATTERNS) >= 4
    all_ids = [c.id for c in ALL_COMPONENTS]
    assert len(all_ids) == len(set(all_ids)), "Duplicate component IDs found in catalog"

    for c in ALL_COMPONENTS:
        assert c.title
        assert c.description
        assert len(c.prototypes) >= 2
        assert c.id in COMPONENT_REGISTRY


def test_safe_arithmetic_evaluation():
    assert safe_arithmetic_eval("18% of 3450") == 621.0
    assert safe_arithmetic_eval("21% van 1000") == 210.0
    assert safe_arithmetic_eval("42 * 7 + 19") == 313.0
    assert safe_arithmetic_eval("1500 / 12") == 125.0
    assert safe_arithmetic_eval("invalid text without math") is None


def test_slot_parsing():
    split_data = parse_component_slots("split", "split €240 between 3 people")
    assert split_data["amount"] == 240.0
    assert split_data["people"] == 3
    assert split_data["per_person"] == 80.0
    assert split_data["currency"] == "EUR"

    todo_data = parse_component_slots("todo", "buy milk, eggs, bread and coffee")
    assert todo_data["items"] == ["milk", "eggs", "bread", "coffee"]

    timer_data = parse_component_slots("timer", "25 min focus timer")
    assert timer_data["duration"]["value"] == 25.0
    assert timer_data["duration"]["unit"] in ("min", "minutes")


def test_retriever_ranking_with_mock():
    mock_emb = MockEmbeddings(dim=16)
    retriever = ComponentRetriever(mock_emb, dimensions=16)

    res = retriever.retrieve("split 300 between 3", top_k=3)
    assert res.top_candidate is not None
    assert res.top_candidate.component_id == "split"
    assert res.top_candidate.score > 0.0

    calc_res = retriever.retrieve("18% of 500", top_k=3)
    assert calc_res.top_candidate.component_id == "calc"


def test_decomposer_single_vs_multi():
    mock_emb = MockEmbeddings(dim=16)
    retriever = ComponentRetriever(mock_emb, dimensions=16)
    decomposer = MultiIntentDecomposer(retriever)

    # Single-intent
    single = decomposer.decompose("split 240 between 4 people")
    assert single.is_multi_intent is False
    assert len(single.spans) == 1
    assert single.spans[0].primary_intent == "split"

    # Multi-intent with conjunction 'and'
    multi = decomposer.decompose("split €100 between 2 people and set a timer for 15 min")
    assert multi.is_multi_intent is True
    assert len(multi.spans) == 2
    assert multi.spans[0].primary_intent == "split"
    assert multi.spans[1].primary_intent == "timer"


def test_decomposer_merges_identical_consecutive_spans():
    mock_emb = MockEmbeddings(dim=16)
    retriever = ComponentRetriever(mock_emb, dimensions=16)
    decomposer = MultiIntentDecomposer(retriever)

    # Both parts are todo/shopping
    merged = decomposer.decompose("buy milk and eggs and also buy bread and coffee")
    assert merged.is_multi_intent is False
    assert len(merged.spans) == 1
    assert merged.spans[0].primary_intent == "todo"


def test_composer_layouts():
    composer = DeterministicComposer()

    # Single card
    single = composer.compose_single("calc", "10 * 5", 0.95)
    assert single.layout_type == "SINGLE_CARD"
    assert len(single.cards) == 1
    assert single.cards[0].card_data["result"] == 50.0

    # Stacked cards
    stacked = composer.compose_stacked([("split", "split 100 2", 0.9), ("timer", "10 min", 0.85)])
    assert stacked.layout_type == "STACKED_CARDS"
    assert len(stacked.cards) == 2

    # Choose modal
    choose = composer.compose_choose_modal("poll", "event", "dinner or movies?", 0.61, 0.58)
    assert choose.layout_type == "CHOOSE_MODAL"
    assert len(choose.cards) == 2


def test_arbitrator_policies():
    mock_emb = MockEmbeddings(dim=16)
    retriever = ComponentRetriever(mock_emb, dimensions=16)
    decomposer = MultiIntentDecomposer(retriever)
    composer = DeterministicComposer()

    class FakeDecisionProvider:
        provider_id = "fake-decision"
        def choose(self, _req, candidates):
            probs = {c.id: (0.9 if c.id == "split" else 0.1 / (len(candidates) - 1)) for c in candidates}
            return SimpleNamespace(
                selected_id="split", confidence=0.9, probabilities=probs,
                prediction_set=["split"], provider="fake-decision",
            )

    arbitrator = AcreUiArbitrator(
        retriever=retriever,
        decomposer=decomposer,
        composer=composer,
        decision_provider=FakeDecisionProvider(),
    )

    # Retrieval only
    res_ret = arbitrator.arbitrate("split 100 between 2", policy="RETRIEVAL_ONLY")
    assert res_ret.final_status == "COMMITTED"
    assert res_ret.selected_intent == "split"
    assert res_ret.shadow_agreement is None

    # Retrieval shadow
    res_shadow = arbitrator.arbitrate("split 100 between 2", policy="RETRIEVAL_SHADOW")
    assert res_shadow.final_status == "COMMITTED"
    assert res_shadow.shadow_agreement is True

    # Decision only
    res_dec = arbitrator.arbitrate("split 100 between 2", policy="DECISION_ONLY")
    assert res_dec.selected_intent == "split"
    assert res_dec.confidence == 0.9


def test_feedback_memory_boost():
    store = FeedbackMemoryStore(boost_weight=0.20, similarity_threshold=0.75)
    query_vec = [1.0] + [0.0] * 15

    # Record user feedback for a query
    store.record_feedback("ambiguous dinner query", "split", query_vec)

    from src.acre.retrieval_ui.retriever import RetrievedCandidate
    cands = [
        RetrievedCandidate("calc", "Calc", 0.70, "10 * 5", False, [], "math"),
        RetrievedCandidate("split", "Split", 0.68, "split 10", False, [], "finance"),
    ]

    # Without feedback, calc is #1 (0.70 vs 0.68)
    augmented, boosts = store.augment_candidates(query_vec, cands)

    # With feedback boost, split should receive boost and rise to #1
    assert "split" in boosts
    assert augmented[0].component_id == "split"
    assert augmented[0].score > 0.70
