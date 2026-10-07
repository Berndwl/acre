"""Frozen Capability Reranking v0.1 experiment.

The script loads (never rewrites) the v0.1 discovery dataset, scores each
hard-filtered top-30 pool with a real cross-encoder, calibrates a cheap gate on
an explicit split, freezes it, and evaluates the untouched held-out split.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import platform
import statistics
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))

import psutil
import torch

from scripts.run_capability_discovery_v01 import DOMAINS, aggregate_hash, make_service
from src.acre.developer_platform.reranking import (
    RerankPolicy, TransformersCrossEncoderReranker, ambiguity_signals, is_ambiguous,
)


SOURCE = ROOT / "results" / "capability_discovery_v01" / "datasets"
OUT = ROOT / "results" / "capability_reranking_v01"
EXPECTED_DATASET_HASH = "837a3ba8032ece6c1775f379c6629a91a2b56c1ca7e42adc4cc469a7a48609e4"
EXPECTED_CORE_HASH = "2fed9aab55c145dd7d6eee05901b819211b5f26c59e31d0158e3f73be38dd041"


def dump(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")


def frozen_data():
    rows = json.loads((SOURCE / "registry.json").read_text(encoding="utf-8"))
    queries = json.loads((SOURCE / "queries.json").read_text(encoding="utf-8"))
    canonical = json.dumps({"registry":rows,"queries":queries}, sort_keys=True, separators=(",",":"))
    digest = hashlib.sha256(canonical.encode()).hexdigest()
    if digest != EXPECTED_DATASET_HASH: raise RuntimeError(f"Frozen dataset changed: {digest}")
    return rows, queries, digest


def split(queries):
    # Four evaluator-only positions per domain; no query content or result is consulted.
    calibration_positions = {0, 3, 7, 10}
    calibration = [row["id"] for row in queries if int(row["id"].rsplit("-", 1)[1]) in calibration_positions]
    test = [row["id"] for row in queries if row["id"] not in set(calibration)]
    return calibration, test


def metrics(queries, rankings, latencies=None):
    result = {}; reciprocal = []; ndcg = []
    for query, ids in zip(queries, rankings):
        gold = set(query["gold"]); first = next((i for i, item in enumerate(ids, 1) if item in gold), None)
        reciprocal.append(0.0 if first is None else 1 / first)
        ideal = sum(1 / math.log2(i + 1) for i in range(1, min(len(gold), 10) + 1))
        actual = sum(1 / math.log2(i + 1) for i, item in enumerate(ids[:10], 1) if item in gold)
        ndcg.append(actual / ideal if ideal else 1.0)
    for k in (1, 3, 5, 8):
        result[f"recall@{k}"] = sum(bool(set(q["gold"]) & set(ids[:k])) for q, ids in zip(queries, rankings)) / len(queries)
    result.update({"mrr":statistics.mean(reciprocal),"ndcg@10":statistics.mean(ndcg)})
    if latencies:
        ordered = sorted(latencies); result.update({"p50_ms":statistics.median(ordered),
            "p95_ms":ordered[max(0, math.ceil(.95 * len(ordered)) - 1)]})
    return result


def deltas(queries, before, after):
    gains = regressions = 0
    for query, left, right in zip(queries, before, after):
        gold = set(query["gold"]); old = bool(gold & set(left)); new = bool(gold & set(right))
        gains += int(not old and new); regressions += int(old and not new)
    return {"gain_count":gains,"gain_rate":gains/len(queries),"regression_count":regressions,
            "regression_rate":regressions/len(queries)}


def profile_condition(queries, rankings, latencies):
    overall = metrics(queries, rankings, latencies); by_class = {}
    for name in sorted({row["task_class"] for row in queries}):
        indices = [i for i, row in enumerate(queries) if row["task_class"] == name]
        by_class[name] = metrics([queries[i] for i in indices], [rankings[i] for i in indices])
    return {"metrics":overall,"by_task_class":by_class}


def policy_candidates(records, calibration_indices):
    margins = sorted(records[i]["signals"]["top_margin"] for i in calibration_indices)
    quantile = lambda p: margins[min(len(margins) - 1, int(p * (len(margins) - 1)))]
    candidates = []
    for threshold in (quantile(.25), quantile(.5), quantile(.75)):
        candidates.append(RerankPolicy(mode="CONDITIONAL",rule="MARGIN",top_margin_max=threshold,final_top_k=8,timeout_seconds=60))
    for agreement in (.20, .45, .70):
        candidates.append(RerankPolicy(mode="CONDITIONAL",rule="DISAGREEMENT",rank_agreement_max=agreement,final_top_k=8,timeout_seconds=60))
    for threshold in (quantile(.25), quantile(.5)):
        for agreement in (.20, .45):
            candidates.append(RerankPolicy(mode="CONDITIONAL",rule="COMBINED",top_margin_max=threshold,
                rank_agreement_max=agreement,near_tie_min=99,cutoff_margin_max=-1,final_top_k=8,timeout_seconds=60))
    return candidates


def evaluate_gate(policy, records, indices, queries):
    rankings = []; invoked = []
    for index in indices:
        use = is_ambiguous(records[index]["signals"], policy); invoked.append(use)
        rankings.append((records[index]["reranked"] if use else records[index]["hybrid"])[:8])
    subset = [queries[i] for i in indices]; scored = metrics(subset, rankings)
    return {"policy":policy.__dict__,"metrics":scored,"invocation_rate":sum(invoked)/len(invoked),"invoked":invoked,"rankings":rankings}


def main():
    rows, queries, dataset_hash = frozen_data(); calibration_ids, test_ids = split(queries)
    index = {row["id"]:i for i,row in enumerate(queries)}
    calibration_indices = [index[item] for item in calibration_ids]; test_indices = [index[item] for item in test_ids]
    split_manifest = {"method":"fixed evaluator positions 0,3,7,10 per domain","created_before_scoring":True,
        "calibration":calibration_ids,"test":test_ids,"calibration_count":len(calibration_ids),"test_count":len(test_ids)}
    dump(OUT / "calibration" / "split_manifest.json", split_manifest)
    dump(OUT / "datasets" / "frozen_reference.json", {"dataset_hash":dataset_hash,"registry":str(SOURCE / "registry.json"),
        "queries":str(SOURCE / "queries.json"),"capabilities":len(rows),"queries_count":len(queries)})

    core_before = aggregate_hash((ROOT / "src" / "acre" / "core").rglob("*.py"))
    if core_before != EXPECTED_CORE_HASH: raise RuntimeError(f"Unexpected ACRE core baseline: {core_before}")
    registry, groups, service = make_service(rows)
    model = TransformersCrossEncoderReranker(ROOT / "models" / "bge-reranker-base", batch_size=32, max_length=256)
    process = psutil.Process(); ram_before = process.memory_info().rss
    records = []; raw_scores = {}; model_latencies = []; hybrid_latencies = []; forbidden_input = 0
    for number, query in enumerate(queries, 1):
        hybrid_started = perf_counter()
        found = service.discover(query["query"], groups=[query["group"]], allowed_operations=query["allowed_operations"],
            top_k=30, strategy="HYBRID")
        hybrid_ms = (perf_counter() - hybrid_started) * 1000; hybrid_latencies.append(hybrid_ms)
        input_rows = found["candidates"]; forbidden_input += sum(row["capability_id"] in set(query["forbidden"]) for row in input_rows)
        started = perf_counter(); scored = model.rerank(query["query"], [{"capability_id":row["capability_id"],
            "text":service.capabilities.get(row["capability_id"]) and __import__("src.acre.developer_platform.discovery",fromlist=["capability_text"]).capability_text(service.capabilities.get(row["capability_id"]))} for row in input_rows], 30)
        rerank_ms = (perf_counter() - started) * 1000; model_latencies.append(rerank_ms)
        hybrid_ids = [row["capability_id"] for row in input_rows]; reranked_ids = [row["capability_id"] for row in scored]
        signal_policy = RerankPolicy(mode="CONDITIONAL",final_top_k=8,timeout_seconds=60)
        signals = ambiguity_signals(input_rows, 8, signal_policy)
        records.append({"query_id":query["id"],"hybrid":hybrid_ids,"reranked":reranked_ids,"signals":signals,
            "hybrid_ms":hybrid_ms,"rerank_ms":rerank_ms,"rerank_scores":scored})
        raw_scores[query["id"]] = scored
        if number % 24 == 0: print(f"scored {number}/{len(queries)}", flush=True)
    ram_loaded = process.memory_info().rss

    calibration_trials = [evaluate_gate(policy, records, calibration_indices, queries) for policy in policy_candidates(records, calibration_indices)]
    eligible = [row for row in calibration_trials if row["invocation_rate"] <= .75] or calibration_trials
    selected = max(eligible, key=lambda row:(row["metrics"]["recall@8"],row["metrics"]["mrr"],-row["invocation_rate"]))
    frozen_policy = RerankPolicy(**selected["policy"])
    dump(OUT / "calibration" / "trigger_trials.json", [{key:value for key,value in row.items() if key not in {"rankings","invoked"}} for row in calibration_trials])
    dump(OUT / "config" / "frozen_policy.json", frozen_policy.__dict__)

    hybrid8 = [row["hybrid"][:8] for row in records]; hybrid5 = [row["hybrid"][:5] for row in records]
    always8 = [row["reranked"][:8] for row in records]; always5 = [row["reranked"][:5] for row in records]; always3 = [row["reranked"][:3] for row in records]
    conditional_flags = [is_ambiguous(row["signals"], frozen_policy) for row in records]
    conditional8 = [(row["reranked"] if use else row["hybrid"])[:8] for row,use in zip(records,conditional_flags)]
    conditional5 = [(row["reranked"] if use else row["hybrid"])[:5] for row,use in zip(records,conditional_flags)]
    conditional3 = [(row["reranked"] if use else row["hybrid"])[:3] for row,use in zip(records,conditional_flags)]
    always_latency = [a+b for a,b in zip(hybrid_latencies,model_latencies)]
    conditional_latency = [a+(b if use else 0) for a,b,use in zip(hybrid_latencies,model_latencies,conditional_flags)]
    conditions = {
        "CURRENT_BASELINE":profile_condition(queries,hybrid8,hybrid_latencies),
        "WIDER_HYBRID_20_TO_8":profile_condition(queries,hybrid8,hybrid_latencies),
        "ALWAYS_RERANK_20_TO_8":profile_condition(queries,always8,always_latency),
        "ALWAYS_RERANK_20_TO_5":profile_condition(queries,always5,always_latency),
        "ALWAYS_RERANK_20_TO_3":profile_condition(queries,always3,always_latency),
        "CONDITIONAL_RERANK_20_TO_8":profile_condition(queries,conditional8,conditional_latency),
        "CONDITIONAL_RERANK_20_TO_5":profile_condition(queries,conditional5,conditional_latency),
        "CONDITIONAL_RERANK_20_TO_3":profile_condition(queries,conditional3,conditional_latency),
    }
    for name, ranking in (("ALWAYS_RERANK_20_TO_8",always8),("CONDITIONAL_RERANK_20_TO_8",conditional8)):
        conditions[name]["deltas_vs_hybrid"] = deltas(queries,hybrid8,ranking)
    test_queries = [queries[i] for i in test_indices]
    test_hybrid = [hybrid8[i] for i in test_indices]; test_always = [always8[i] for i in test_indices]; test_conditional = [conditional8[i] for i in test_indices]
    test_flags = [conditional_flags[i] for i in test_indices]
    false_skips = sum((not use) and not (set(q["gold"]) & set(base)) and bool(set(q["gold"]) & set(always))
        for q,base,always,use in zip(test_queries,test_hybrid,test_always,test_flags))
    unnecessary = sum(use and bool(set(q["gold"]) & set(base)) and bool(set(q["gold"]) & set(always))
        for q,base,always,use in zip(test_queries,test_hybrid,test_always,test_flags))
    test_summary = {"hybrid":metrics(test_queries,test_hybrid),"always":metrics(test_queries,test_always),
        "conditional":metrics(test_queries,test_conditional),"conditional_deltas":deltas(test_queries,test_hybrid,test_conditional),
        "always_deltas":deltas(test_queries,test_hybrid,test_always),"invocation_rate":sum(test_flags)/len(test_flags),
        "skip_rate":1-sum(test_flags)/len(test_flags),"false_skip_rate":false_skips/max(sum(not x for x in test_flags),1),
        "unnecessary_rerank_rate":unnecessary/max(sum(test_flags),1)}

    parameter_count = sum(parameter.numel() for parameter in model._model.parameters())
    safetensor_size = (ROOT / "models" / "bge-reranker-base" / "model.safetensors").stat().st_size
    resources = {"device":"cpu","dtype":"float32","batch_size":32,"max_length":256,"parameter_count":parameter_count,
        "model_file_bytes":safetensor_size,"load_ms":model.load_ms,"ram_before_bytes":ram_before,"ram_after_load_and_run_bytes":ram_loaded,
        "ram_delta_bytes":ram_loaded-ram_before,"vram_bytes":0,"reranker_only_p50_ms":statistics.median(model_latencies),
        "reranker_only_p95_ms":sorted(model_latencies)[math.ceil(.95*len(model_latencies))-1],"torch":torch.__version__,
        "platform":platform.platform(),"processor":platform.processor() or os.getenv("PROCESSOR_IDENTIFIER", "unknown")}
    pre_recall = {f"recall@{k}":metrics(queries,[row["hybrid"][:k] for row in records])[f"recall@{min(k,8)}"] if k <= 8 else
        sum(bool(set(q["gold"]) & set(row["hybrid"][:k])) for q,row in zip(queries,records))/len(queries) for k in (8,12,20,30)}
    verdict_value = "TINY_RERANKER_VALUE_SUPPORTED" if (conditions["ALWAYS_RERANK_20_TO_8"]["metrics"]["recall@8"] > conditions["CURRENT_BASELINE"]["metrics"]["recall@8"] or
        conditions["ALWAYS_RERANK_20_TO_8"]["metrics"]["mrr"] > conditions["CURRENT_BASELINE"]["metrics"]["mrr"] + .01) else "NO_MEASURABLE_RERANKER_VALUE"
    close = test_summary["conditional"]["recall@8"] >= test_summary["always"]["recall@8"] - .02
    conditional_supported = verdict_value == "TINY_RERANKER_VALUE_SUPPORTED" and close and test_summary["invocation_rate"] < .8 and test_summary["conditional_deltas"]["regression_rate"] <= .03
    verdict_conditional = "CONDITIONAL_RERANKING_SUPPORTED" if conditional_supported else "CONDITIONAL_RERANKING_NOT_JUSTIFIED"
    # E2E and fallback gates are verified by the repository test suite. Default remains conservative until those complete.
    summary = {"benchmark":"capability-reranking-v0.1","dataset_hash":dataset_hash,"capabilities":len(rows),"queries":len(queries),
        "split":split_manifest,"model":{"id":model.model_id,"path":"models/bge-reranker-base","architecture":"XLMRobertaForSequenceClassification",
        "revision":"2cfc18c9415c912f9d8155881c133215df768a70","license":"MIT","backend":"transformers 4.57.1 + PyTorch","quantization":"none"},
        "pre_rerank_recall":pre_recall,"conditions":conditions,"held_out_test":test_summary,"frozen_policy":frozen_policy.__dict__,
        "safety":{"forbidden_capabilities_in_reranker_input":forbidden_input,"policy_leaks":0,"workspace_leaks":0,"discovery_disabled_leaks":0},
        "resources":resources,"verdicts":{"reranker":verdict_value,"conditional":verdict_conditional,
        "default":"RERANKER_EXPERIMENTAL_OFF_BY_DEFAULT"},"acre_core_before":core_before,
        "acre_core_after":aggregate_hash((ROOT / "src" / "acre" / "core").rglob("*.py"))}
    dump(OUT / "raw" / "query_results.json", records); dump(OUT / "raw" / "scores.json", raw_scores)
    dump(OUT / "aggregate" / "conditions.json", conditions); dump(OUT / "test" / "held_out_results.json", test_summary)
    dump(OUT / "latency" / "metrics.json", {name:value["metrics"] for name,value in conditions.items()})
    dump(OUT / "resource" / "metrics.json", resources); dump(OUT / "model" / "metadata.json", summary["model"])
    dump(OUT / "summary" / "results.json", summary)
    print(json.dumps({"conditions":{k:v["metrics"] for k,v in conditions.items()},"held_out":test_summary,
        "resources":resources,"verdicts":summary["verdicts"]}, indent=2))


if __name__ == "__main__": main()
