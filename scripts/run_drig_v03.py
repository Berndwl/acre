"""Run ACRE Decision-Relevant Information Gain v0.3 experiments."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.acre.discovery_lab.drig import ALL_DOMAINS, BASELINES, SCALE_CONDITIONS, run_domain, selector_hash, synthesize
from src.acre.discovery_lab.drig_artifacts import write_drig_run


RESULTS = ROOT / "results" / "drig_v03"
SEEDS = list(range(301, 321))
COSTS = {"targeted_check": 1.0, "fresh_check": 1.3, "global_check": 8.0, "small_llm_tokens": 180, "strong_llm_tokens": 420, "interruption_is_explicit": True}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("all", "development", "held-out", "ablations"), default="all", nargs="?")
    args = parser.parse_args()
    results = {}
    if args.phase in {"all", "development"}:
        for domain in ("vision", "causal"):
            result = run_domain(domain, SEEDS)
            results[domain] = result
            print(write_drig_run(RESULTS, domain, result, SEEDS, COSTS))
        freeze = {"selector_sha256": selector_hash(), "development_domains": ["vision", "causal"], "held_out_domains": ["debugging", "troubleshooting", "lifeops"], "selector_tuning_after_freeze": False}
        RESULTS.mkdir(parents=True, exist_ok=True)
        (RESULTS / "selector_freeze.json").write_text(json.dumps(freeze, indent=2), encoding="utf-8")
    if args.phase in {"all", "held-out"}:
        freeze = json.loads((RESULTS / "selector_freeze.json").read_text(encoding="utf-8"))
        if freeze["selector_sha256"] != selector_hash():
            raise RuntimeError("DRIG selector changed after the development freeze")
        for domain in ("debugging", "troubleshooting", "lifeops"):
            result = run_domain(domain, SEEDS)
            results[domain] = result
            print(write_drig_run(RESULTS, domain, result, SEEDS, COSTS))
    if args.phase == "all":
        transfer = synthesize(results, selector_hash())
        print(write_drig_run(RESULTS, "transfer", transfer, SEEDS, COSTS))
    if args.phase in {"all", "ablations"}:
        llm_policies = ("B4_LLM_ONLY", "B5_ACRE_NO_LLM", "B6_LLM_PLUS_ACRE", "B8_ACRE_ALWAYS_INVESTIGATE", "B7_ORACLE")
        llm_results = {d: run_domain(d, SEEDS, llm_policies) for d in ALL_DOMAINS}
        llm = synthesize(llm_results, selector_hash())
        llm.update({"track": "llm_ablation", "summary": "Mandatory LLM-only, ACRE-no-LLM, LLM+ACRE, always-investigate and oracle ablations across all five domains."})
        print(write_drig_run(RESULTS, "llm_ablation", llm, SEEDS, COSTS))
        scale_results = {d: run_domain(d, SEEDS, SCALE_CONDITIONS + ("B7_ORACLE",)) for d in ALL_DOMAINS}
        scale = synthesize_scale(scale_results)
        print(write_drig_run(RESULTS, "scale_ablation", scale, SEEDS, COSTS))


def synthesize_scale(results):
    rows = []
    for domain, result in results.items():
        for condition in result["conditions"]:
            rows.append((domain, condition))
    aggregates = {}
    for policy in SCALE_CONDITIONS + ("B7_ORACLE",):
        subset = [row for _, row in rows if row["condition"] == policy]
        aggregates[policy] = {
            "success": sum(x["task_success"]["mean"] for x in subset) / len(subset),
            "information_cost": sum(x["total_information_cost"]["mean"] for x in subset) / len(subset),
            "llm_calls_per_success": sum(x["llm_calls_per_success"] for x in subset) / len(subset),
            "latency": sum(x["latency"]["mean"] for x in subset) / len(subset),
        }
    return {"track": "scale_ablation", "status": "EXECUTED_AFTER_FIXED_MODEL", "hypothesis_verdict": "INCONCLUSIVE", "aggregate_conditions": aggregates, "summary": "Secondary deterministic model-scale proxy comparison, run after the fixed selector experiments."}


if __name__ == "__main__":
    main()
