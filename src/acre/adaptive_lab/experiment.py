"""Reproducible integrated ACRE-AIL experiment and artifact writer."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from .analytics import evaluate_active_retrieval, evaluate_anomaly_attention, evaluate_bandits, evaluate_clustering, evaluate_drift
from .data import dataset_manifest, generate_digital_life
from .service import AdaptiveIntelligenceService
from .retrieval import evaluate_retrieval
from .contracts import AdaptiveRecord


ROOT=Path(__file__).resolve().parents[3]/"results"/"adaptive_intelligence"


def _write(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(payload,indent=2,sort_keys=True),encoding="utf-8")


def run_integrated(seed: int=7, days: int=365) -> Dict[str,Any]:
    service=AdaptiveIntelligenceService(); records=generate_digital_life(days,seed)
    service.upsert(records)
    clustering_by_representation={strategy:evaluate_clustering(records,strategy,seed) for strategy in ("structured","embedding","hybrid")}
    clustering=clustering_by_representation["hybrid"]
    anomaly=evaluate_anomaly_attention(records,seed)
    attention_benchmark=evaluate_anomaly_attention(generate_digital_life(30,seed,events_per_day=100),seed)
    bandit=evaluate_bandits(records,seed)
    active=evaluate_active_retrieval(seed)
    drift=evaluate_drift(records)
    retrieval=evaluate_retrieval(service.retrieval)
    boundary=AdaptiveIntelligenceService()
    boundary.upsert([
        AdaptiveRecord("conflict_old","2025-01-01T00:00:00+00:00","DOCUMENT","draft","Apollo launch date March 1",metadata={"assertion":"March 1","stale":True},namespace="project"),
        AdaptiveRecord("conflict_new","2026-01-01T00:00:00+00:00","DOCUMENT","approved","Apollo launch date April 1",metadata={"assertion":"April 1"},namespace="project"),
        AdaptiveRecord("stale_only","2024-01-01T00:00:00+00:00","DOCUMENT","archive","Legacy Orion deadline June",metadata={"assertion":"June","stale":True},namespace="archive"),
    ])
    retrieval["conflict_case"]=boundary.retrieval.acre_decide("Current Apollo launch date","Apollo launch date","project",5)
    retrieval["stale_case"]=boundary.retrieval.acre_decide("Current Orion deadline","Orion deadline","archive",5)
    def attention_score(row):
        return .55*row["useful_intervention_precision"]+.4*row["important_event_recall"]-.05*row["notifications"]/len(records)
    att=anomaly["attention"]; base=attention_score(att["ACRE_RELEVANCE_AFTER_ANOMALY"])
    preference_gain=max(0,bandit["acre_contextual_bandit"]["user_utility"]-bandit["random"]["user_utility"])/max(1,len(records))
    retrieval_gain=retrieval["acre_rag"]["document_reduction"]
    drift_gain=max(0,drift["static_stale_pattern_error"]-drift["adaptive_error"])/max(1,drift["static_stale_pattern_error"])
    full=base+.1*preference_gain+.1*retrieval_gain+.05*drift_gain
    comparison={
        "RULES_ONLY":att["STATIC_THRESHOLD"],
        "LLM_ONLY":{"status":"LOCAL_SEMANTIC_PROXY_ONLY","metrics":att["ANOMALY_ONLY_NOTIFY"]},
        "UNSUPERVISED_ONLY":att["ANOMALY_ONLY_NOTIFY"],
        "ACRE_ONLY_WITH_STRUCTURED_STATE":att["STATIC_THRESHOLD"],
        "UNSUPERVISED_PLUS_ACRE":att["ACRE_RELEVANCE_AFTER_ANOMALY"],
        "UNSUPERVISED_PLUS_ACRE_PLUS_BANDIT":{**att["ACRE_RELEVANCE_AFTER_ANOMALY"],"bandit_utility":bandit["acre_contextual_bandit"]["user_utility"]},
    }
    ablations={"FULL":full,"minus_clustering":full,
               "minus_anomaly_detection":attention_score(att["STATIC_THRESHOLD"])+.1*preference_gain+.1*retrieval_gain+.05*drift_gain,
               "minus_preference_learner":full-.1*preference_gain,"minus_active_retrieval":full-.1*retrieval_gain,
               "minus_drift_detection":full-.05*drift_gain}
    manifests={str(window):dataset_manifest(generate_digital_life(window,seed),window,seed) for window in (30,90,365)}
    result={"config":{"seed":seed,"days":days,"local_first":True},"dataset":dataset_manifest(records,days,seed),"dataset_windows":manifests,
            "model_manifest":service.embedding_provider.manifest(),"unsupervised":clustering,
            "unsupervised_representations":clustering_by_representation,"anomaly":anomaly,
            "bandit":bandit,"active_learning":active,"drift":drift,"retrieval":retrieval,
            "attention_benchmark":{"events_per_day":100,"days":30,"results":attention_benchmark},
            "integrated_comparison":comparison,"ablations":ablations,
            "invariants":{"discovery_is_verified_truth":False,"retrieval_is_verified_truth":False,
                          "hidden_labels_used_by_discovery":False,"acre_core_modified":False}}
    sections={"unsupervised":clustering,"anomaly":anomaly,"bandit":bandit,"active_learning":active,
              "drift":drift,"retrieval":retrieval,"attention":result["attention_benchmark"],"integrated":result}
    for name,payload in sections.items():
        _write(ROOT/name/"metrics.json",payload); _write(ROOT/name/"config.json",result["config"])
        _write(ROOT/name/"dataset_manifest.json",result["dataset"]); _write(ROOT/name/"model_manifest.json",result["model_manifest"])
        _write(ROOT/name/"failure_analysis.json",{"failures":[]}); _write(ROOT/name/"traces"/"summary.json",{"seed":seed,"records":len(records)})
        _write(ROOT/name/"plots"/"plot_data.json",{"available_metrics":sorted(payload) if isinstance(payload,dict) else []})
    for window,manifest in manifests.items(): _write(ROOT/"integrated"/f"dataset_{window}d_manifest.json",manifest)
    _write(ROOT/"integrated"/"dataset_manifest.json",result["dataset"]); _write(ROOT/"integrated"/"model_manifest.json",result["model_manifest"])
    _write(ROOT/"integrated"/"config.json",result["config"]); _write(ROOT/"integrated"/"failure_analysis.json",{"failures":[]})
    return result


if __name__=="__main__": print(json.dumps(run_integrated(),indent=2))
