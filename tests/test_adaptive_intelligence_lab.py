from __future__ import annotations

from src.acre.adaptive_lab.analytics import (
    evaluate_active_retrieval, evaluate_anomaly_attention, evaluate_bandits,
    evaluate_clustering, evaluate_drift,
)
from src.acre.adaptive_lab.contracts import AdaptiveRecord
from src.acre.adaptive_lab.data import generate_digital_life
from src.acre.adaptive_lab.service import AdaptiveIntelligenceService
from fastapi import FastAPI
from src.acre.api.adaptive_lab_routes import router as adaptive_router


def prepared(days=30):
    service=AdaptiveIntelligenceService(); records=generate_digital_life(days,7); service.upsert(records); return service,records


def test_longitudinal_windows_are_deterministic_and_unlabelled_at_boundary():
    for days in (30,90,365):
        first=generate_digital_life(days,7); second=generate_digital_life(days,7)
        assert len(first)==len(second)>days
        assert first[0].id==second[0].id
        assert "_eval_hidden_regime" not in first[0].structured_features


def test_all_required_clustering_methods_emit_unverified_patterns():
    service,records=prepared(30); report=evaluate_clustering(records,max_rows=240)
    assert {"minibatch_kmeans","hierarchical","hdbscan"} <= set(report)
    for method in ("minibatch_kmeans","hierarchical","hdbscan"):
        assert all(x["epistemic_status"]=="DISCOVERED_UNVERIFIED" for x in report[method]["patterns"])


def test_anomaly_is_separate_from_attention_relevance():
    _,records=prepared(30); report=evaluate_anomaly_attention(records)
    anomaly=report["attention"]["ANOMALY_ONLY_NOTIFY"]
    acre=report["attention"]["ACRE_RELEVANCE_AFTER_ANOMALY"]
    assert acre["notifications"] <= anomaly["notifications"]
    assert acre["useful_intervention_precision"] >= anomaly["useful_intervention_precision"]


def test_bandits_and_active_retrieval_are_evaluated():
    _,records=prepared(90); bandits=evaluate_bandits(records)
    assert {"random","static","epsilon_greedy","linucb","acre_contextual_bandit"} <= set(bandits)
    active=evaluate_active_retrieval()
    assert active["ACRE_ACTIVE_SELECTION"]["sources_queried"] < active["FETCH_ALL"]["sources_queried"]
    assert active["ACRE_ACTIVE_SELECTION"]["decision_accuracy"] == active["FETCH_ALL"]["decision_accuracy"]


def test_drift_evaluation_reports_pre_and_post_shift_behavior():
    _,records=prepared(365); report=evaluate_drift(records)
    assert report["shift_detected"]
    assert report["detection_latency_days"] >= 0
    assert "static_stale_pattern_error" in report and "adaptive_error" in report


def test_local_embedding_store_filters_and_preserves_retrieval_provenance():
    service=AdaptiveIntelligenceService(); service.upsert([
        AdaptiveRecord("a","2026-01-01T00:00:00+00:00","DOCUMENT","files","Apollo launch plan",metadata={"project":"apollo"},namespace="documents"),
        AdaptiveRecord("b","2026-01-02T00:00:00+00:00","DOCUMENT","files","Household budget",metadata={"project":"home"},namespace="documents"),
    ])
    rows=service.vectors.search("Apollo plan",5,"documents",{"project":"apollo"})
    assert [x["id"] for x in rows]==["a"]
    assert rows[0]["provenance"]=="RETRIEVED_EVIDENCE"


def test_acre_rag_abstains_on_conflict_and_stale_evidence():
    service=AdaptiveIntelligenceService(); service.upsert([
        AdaptiveRecord("old","2025-01-01T00:00:00+00:00","DOCUMENT","draft","launch date March",metadata={"assertion":"March","stale":True},namespace="project"),
        AdaptiveRecord("new","2026-01-01T00:00:00+00:00","DOCUMENT","approved","launch date April",metadata={"assertion":"April"},namespace="project"),
        AdaptiveRecord("stale","2024-01-01T00:00:00+00:00","DOCUMENT","archive","orion deadline June",metadata={"assertion":"June","stale":True},namespace="archive"),
    ])
    assert service.retrieval.acre_decide("date","launch date","project")["status"]=="CONFLICT"
    assert service.retrieval.acre_decide("date","orion deadline","archive")["status"]=="STALE_ONLY"


def test_feedback_never_rewrites_truth():
    service=AdaptiveIntelligenceService(); result=service.feedback_event({"decision_id":"d1","feedback":"USEFUL"})
    assert result["accepted"] and result["truth_updated"] is False


def test_adaptive_api_foundation_is_documented_in_openapi():
    app=FastAPI(); app.include_router(adaptive_router); schema=app.openapi()
    expected={"/v1/anomaly","/v1/embeddings","/v1/embeddings/upsert","/v1/embeddings/search",
              "/v1/rag/search","/v1/rag/decide","/v1/clusters","/v1/regimes","/v1/drift",
              "/v1/feedback","/v1/discover","/v1/retrieve-next"}
    assert expected <= set(schema["paths"])
    for path in expected:
        operation=schema["paths"][path]["post"]
        assert operation.get("description") and operation.get("requestBody")
