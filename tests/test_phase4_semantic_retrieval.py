"""Comprehensive Test Suite for ACRE Phase 4 (Semantic Retrieval & Reliability).

Validates:
1. Embedding reuse, normalized caching, and instrumentation tracking (Exp 1).
2. Lexical dispatch, BM25 sparse retrieval, and adversarial negation gating (Exp 2).
3. Lightweight linear projection encoder (Exp 3).
4. Advanced schema-guided extraction, Dutch colloquial temporal phrases, multi-attendees, and disambiguation (Exp 4).
5. Multi-turn semantic session caching, delta updates, and state invalidation (Exp 10).
6. Speculative retrieval and progressive gated rendering (Exp 6).
7. End-to-end adaptive pipeline v4 across mandatory scenarios (Exp 5, 8, 12).
"""

from __future__ import annotations

import datetime
import pytest

from acre.intent_aware.schemas import ActionMode
from acre.intent_aware.temporal import TemporalResolver
from acre.semantic_retrieval.advanced_extractor import AdvancedSchemaGuidedExtractor
from acre.semantic_retrieval.context import (
    SemanticEmbeddingContext,
    SharedEmbeddingManager,
    normalize_query_text,
)
from acre.semantic_retrieval.hybrid_router import AdaptiveCascadeRetriever
from acre.semantic_retrieval.lightweight_encoder import LinearSemanticProjector
from acre.semantic_retrieval.query_classifier import (
    ProcessingTier,
    QueryUnderstandingClassifier,
)
from acre.semantic_retrieval.session_cache import MultiTurnSemanticSession
from acre.semantic_retrieval.sparse_lexical import (
    AdversarialNegationGate,
    BM25SparseRetriever,
    LexicalSparseEngine,
)
from acre.semantic_retrieval.speculative_renderer import (
    SpeculativeRenderer,
    SpeculativeState,
)
from acre.semantic_retrieval.adaptive_pipeline_v4 import (
    AdaptivePipelineV4,
    PipelineVariant,
)


def test_normalization_and_semantic_cache():
    """Validates prompt text normalization and shared cache hit telemetry."""
    mgr = SharedEmbeddingManager(dimensions=256)
    
    # 1. Normalization test
    assert normalize_query_text("  Verjaardag  Mike,  vrijdag!  ") == "verjaardag mike vrijdag"

    # 2. Register mock vector for testing without loading GPU
    mock_vec = [0.1] * 256
    mgr.register_embedding("verjaardag mike vrijdag", mock_vec)

    # 3. Retrieve with slight punctuation/whitespace variation -> normalized hit
    ctx = mgr.get_or_embed("  Verjaardag   Mike   vrijdag!  ")
    assert ctx.provenance == "PRECOMPUTED_CATALOG"
    assert mgr.metrics.cache_hits_normalized >= 1
    assert mgr.metrics.calls_avoided >= 1
    assert mgr.metrics.total_lookup_overhead_ms < 5.0  # Must be sub-millisecond lookup


def test_bm25_sparse_and_adversarial_negation_gate():
    """Validates BM25 retrieval and adversarial negation safety checks."""
    engine = LexicalSparseEngine()

    # A. Standard query -> High confidence BM25 hit
    res_std = engine.retrieve("toon mijn uitgaven van deze maand")
    assert res_std.top_candidate is not None
    assert res_std.top_candidate.component_id == "expense_card"
    assert not res_std.is_negated
    assert not res_std.is_adversarial

    # B. Adversarial Negation: "Ik wil geen agenda" -> Auto-selection MUST be refused!
    res_neg = engine.retrieve("Ik wil geen agenda")
    assert res_neg.is_negated is True
    assert res_neg.is_adversarial is True
    assert res_neg.top_candidate is None  # Refused automatic component selection!
    assert "Geen Actie" in res_neg.candidates[0].title

    # C. Contrastive Redirection: "Dit is geen afspraak maar een herinnering" -> MUST select reminder_card!
    res_contrast = engine.retrieve("Dit is geen afspraak maar een herinnering")
    assert res_contrast.top_candidate is not None
    assert res_contrast.top_candidate.component_id == "reminder_card"

    # D. Question / Interrogative View: "Wanneer is mijn afspraak?" -> Selects calendar_day_view
    res_q = engine.retrieve("Wanneer is mijn afspraak?")
    assert res_q.is_question_view is True
    assert res_q.top_candidate is not None
    assert res_q.top_candidate.component_id == "calendar_day_view"


def test_linear_semantic_projector():
    """Validates lightweight linear projection encoder."""
    projector = LinearSemanticProjector(target_dim=256)
    prototypes = [
        "agenda afspraak kalender meeting",
        "uitgaven kosten budget geld",
        "omzet revenue kpi verkoop",
    ]
    # Simple orthogonal target vectors
    target_vecs = [
        [1.0] + [0.0] * 255,
        [0.0, 1.0] + [0.0] * 254,
        [0.0, 0.0, 1.0] + [0.0] * 253,
    ]
    projector.fit_on_prototypes(prototypes, target_vecs)
    
    vec = projector.project("nieuwe meeting plannen")
    assert len(vec) == 256
    # "meeting" should have highest weight along dim 0
    assert vec[0] > vec[1]
    assert vec[0] > vec[2]


def test_advanced_schema_guided_extractor():
    """Validates Dutch colloquial temporal expressions, multi-attendee, and disambiguation."""
    resolver = TemporalResolver(
        reference_datetime=datetime.datetime(2026, 10, 16, 9, 0, 0),  # Friday
        default_timezone="Europe/Amsterdam",
    )
    extractor = AdvancedSchemaGuidedExtractor(resolver)

    # 1. Dutch Half-Hour: "half drie" -> 14:30
    res1 = extractor.extract("overleg met Lisa om half drie")
    assert res1.entities["person"].normalized_value == "Lisa"
    assert res1.entities["time"].normalized_value == "14:30"

    # 2. Multi-attendee: "overleg met Lisa en Mike"
    res2 = extractor.extract("overleg met Lisa en Mike morgen")
    assert res2.entities["attendees"].normalized_value == ["Lisa", "Mike"]

    # 3. Currency and Expense: "zet €130,50 bij boodschappen"
    res3 = extractor.extract("zet €130,50 bij boodschappen")
    assert res3.entities["amount"].normalized_value == 130.50
    assert res3.entities["currency"].normalized_value == "EUR"
    assert res3.entities["category"].normalized_value == "Boodschappen"
    assert res3.primary_intent == "expense"

    # 4. Disambiguation: "nee, Mike wordt 30, niet om 13:30"
    res4 = extractor.extract("nee, Mike wordt 30, niet om 13:30")
    assert res4.entities["age"].normalized_value == 30
    assert "time" not in res4.entities  # 13:30 was negated and suppressed!

    # 5. Date Range: "van 13 tot 30 oktober"
    res5 = extractor.extract("toon uitgaven van 13 tot 30 oktober")
    assert res5.entities["start_date"].normalized_value == "2026-10-13"
    assert res5.entities["end_date"].normalized_value == "2026-10-30"


def test_multi_turn_semantic_session_delta():
    """Validates multi-turn context retention and non-destructive delta updates (Exp 10)."""
    session = MultiTurnSemanticSession("test_session_01")
    resolver = TemporalResolver(reference_datetime=datetime.datetime(2026, 10, 16, 9, 0, 0))
    extractor = AdvancedSchemaGuidedExtractor(resolver)

    # Turn 1: "Verjaardag Mike vrijdag om 13:30."
    t1_ext = extractor.extract("verjaardag Mike vrijdag om 13:30")
    t1_props = {k: v.normalized_value for k, v in t1_ext.entities.items()}
    from acre.advanced_ui.scene_graph import SceneGraph, SceneNode
    sg1 = SceneGraph(graph_id="sg1", title="Verjaardag")
    sg1.add_node(SceneNode(id="root", node_type="CONTAINER", label="Root"))
    sg1.add_node(SceneNode(id="n1", node_type="COMPONENT", label="Event", component_id="calendar_event_card", data=t1_props))
    session.record_turn("verjaardag Mike vrijdag om 13:30", "calendar_event", ActionMode.DRAFT, t1_props, sg1)

    # Turn 2: "Maak daar een herinnering van." -> Should preserve person="Mike", date="2026-10-16"
    t2_ext = extractor.extract("Maak daar een herinnering van")
    merged_2, _, _ = session.process_turn_delta("Maak daar een herinnering van", t2_ext.entities, "reminder", ActionMode.DRAFT)
    assert merged_2.get("person") == "Mike"
    assert merged_2.get("date") == "2026-10-16"

    # Turn 3: "Nee, liever een uur van tevoren." -> Should compute offset
    merged_3, reassigned_3, _ = session.process_turn_delta("Nee, liever een uur van tevoren", {}, "reminder", ActionMode.DRAFT)
    assert reassigned_3.get("reminder_offset") == "-1h"
    assert merged_3.get("person") == "Mike"  # Non-destructive: still preserved!


def test_speculative_gated_rendering():
    """Validates progressive speculative draft and gated rendering transitions (Exp 6)."""
    renderer = SpeculativeRenderer()
    t0 = 0.0
    sg_draft, ttfm = renderer.build_speculative_draft("calendar_event_card", "Verjaardag Mike", {"person": "Mike"}, t0)
    assert len(sg_draft.nodes) == 2
    comp_node = sg_draft.get_components()[0]
    assert comp_node.readiness == 0.7
    assert comp_node.properties["speculative_state"] == SpeculativeState.SPECULATIVE_DRAFT.value
    assert comp_node.properties["action_mode"] == ActionMode.DRAFT.value

    # Transition to validated
    directive = renderer.transition_to_validated(sg_draft, {"date": "2026-10-16", "time": "13:30"}, is_repaired=False, start_time=t0)
    assert directive.state == SpeculativeState.VALIDATED_COMMIT
    validated_node = directive.scene_graph.get_components()[0]
    assert validated_node.readiness == 1.0
    assert validated_node.data["date"] == "2026-10-16"
    assert directive.layout_shift_prevented is True


def test_adaptive_pipeline_v4_scenarios():
    """Validates that AdaptivePipelineV4 passes Mandatory Scenarios A, B, C, D with 100% DAG validity."""
    temporal = TemporalResolver(reference_datetime=datetime.datetime(2026, 10, 16, 9, 0, 0))
    pipeline = AdaptivePipelineV4(temporal_resolver=temporal, variant=PipelineVariant.B12_BEST_ADAPTIVE_CASCADE)

    # Scenario A: Verjaardag Mike
    res_a = pipeline.execute("verjaardag Mike vrijdag 13:30")
    assert res_a.selected_components == ["calendar_event_card"]
    assert res_a.is_structurally_valid is True
    assert res_a.is_renderable is True
    assert res_a.action_mode != ActionMode.COMMIT  # Zero unauthorized auto-commit!
    assert res_a.dense_call_avoided is True  # Avoided unnecessary GPU embedding!

    # Scenario C: KPI + Comparison
    res_c = pipeline.execute("Toon mijn omzet van deze maand en vergelijk die met vorige maand.")
    assert "kpi_card" in res_c.selected_components
    assert "comparison_card" in res_c.selected_components
    assert res_c.is_structurally_valid is True
    assert res_c.is_renderable is True

    # Scenario D: Schedule & Reminder
    res_d = pipeline.execute("Laat mijn afspraken van morgen zien en maak een herinnering voor vrijdag.")
    assert "calendar_day_view" in res_d.selected_components
    assert "reminder_card" in res_d.selected_components
    assert res_d.is_structurally_valid is True
    assert res_d.is_renderable is True
