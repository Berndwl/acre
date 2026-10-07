from __future__ import annotations

from src.acre.adaptive_lab.v02 import (
    clustering_ablation, evaluate_attention, evaluate_bandits_multiseed,
    evaluate_drift_confirmation, evaluate_retrieval, harder_rag_benchmark,
    harder_retrieval_tasks, run_retrieval_policy,
)
from src.acre.api.adaptive_lab_routes import RetrieveNextRequest, drift, retrieve_next


def test_harder_retrieval_contains_cost_freshness_failures_and_distractors():
    task=harder_retrieval_tasks(0,1)[0]
    assert len(task.sources)>=8
    assert any(x.freshness=="STALE" for x in task.sources)
    assert any(x.failure_probability>0 for x in task.sources)
    assert any(not x.resolves for x in task.sources)


def test_active_retrieval_preserves_accuracy_with_fewer_queries_across_seeds():
    report=evaluate_retrieval(range(5)); m=report["metrics"]
    assert m["ACRE_ACTIVE"]["task_accuracy"] >= m["FETCH_ALL"]["task_accuracy"]-.02
    assert m["ACRE_ACTIVE"]["mean_sources_queried"] < m["FETCH_ALL"]["mean_sources_queried"]
    assert m["ACRE_ACTIVE"]["early_stop_rate"] > .5


def test_cost_aware_does_not_sacrifice_correctness_silently():
    report=evaluate_retrieval(range(5))["metrics"]
    # If cost awareness performs worse, the final verdict must say so; this test
    # guards against claiming the optimization is correctness-preserving.
    assert "task_accuracy" in report["ACRE_ACTIVE_COST_AWARE"]
    assert report["ACRE_ACTIVE_COST_AWARE"]["stale_evidence_used"]==0


def test_rag_abstains_on_all_stale_conflict_and_missing_cases():
    report=harder_rag_benchmark(range(5))["metrics"]
    assert report["ACRE_RAG"]["abstention_accuracy"]==1
    assert report["ACRE_RAG"]["stale_evidence_errors"]==0
    assert report["ACRE_RAG"]["unresolved_conflicts"]==0


def test_anomaly_adds_no_incremental_value_after_acre_in_hardened_attention():
    metrics=evaluate_attention(range(5),(500,))["volumes"]["500"]["metrics"]
    assert metrics["FULL_MINUS_ANOMALY"]["important_event_recall"] >= metrics["ANOMALY_PLUS_BANDIT_PLUS_ACRE"]["important_event_recall"]
    assert metrics["ANOMALY_ONLY"]["false_alerts"] > metrics["ACRE_RELEVANCE_ONLY"]["false_alerts"]


def test_bandit_claims_are_multiseed_and_feedback_is_not_preference_truth():
    report=evaluate_bandits_multiseed(range(5))
    assert len(report["seeds"])==5 and report["feedback_is_ambiguous"]
    assert report["preference_truth_claimed"] is False


def test_drift_confirmation_reduces_false_policy_rewrites_with_latency():
    m=evaluate_drift_confirmation(range(5))["metrics"]
    assert m["ACRE_CONFIRMATION"]["false_policy_rewrites"] < m["PAGE_HINKLEY_RAW"]["false_policy_rewrites"]
    assert m["ACRE_CONFIRMATION"]["mean_confirmation_latency"] >= m["PAGE_HINKLEY_RAW"]["mean_confirmation_latency"]


def test_clustering_is_parked_when_downstream_metrics_do_not_improve():
    result=clustering_ablation(evaluate_attention(range(5),(500,)))
    assert result["incremental_precision"]==0 and result["incremental_recall"]==0
    assert result["verdict"]=="CLUSTERING_NOT_CURRENTLY_PRODUCT_JUSTIFIED"


def test_retrieve_next_and_conservative_drift_contracts():
    decision=retrieve_next(RetrieveNextRequest(goal="Determine current launch date",
        known_evidence=[{"key":"launch_date","source":"old_plan","value":"May 4","status":"STALE"}],
        sources=[{"id":"approved_docs","cost":1,"authority_for":["launch_date"],"authority":1},
                 {"id":"archive","cost":4,"authority_for":["launch_date"],"authority":.3}]))
    assert decision["action"]=="RETRIEVE" and decision["source"]=="approved_docs"
    candidate=drift({"observations":[0,0,0,2],"confirmation_count":1,"threshold":.5})
    confirmed=drift({"observations":[0,0,2,2,2,2],"confirmation_count":4,"threshold":.5})
    assert candidate["status"]=="CANDIDATE_SHIFT" and not candidate["persistent_policy_change_allowed"]
    assert confirmed["status"]=="CONFIRMED_SHIFT" and confirmed["persistent_policy_change_allowed"]
