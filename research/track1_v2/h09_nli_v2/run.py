"""Reproducible CLI and evaluation runner for Track 1 H9 v2 (Real NLI vs Strong Rules)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Optional

# Ensure repository root and src are on sys.path
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[2]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from research.track1_v2.h09_nli_v2.comparators import (
    BaseComparatorV2,
    ExactStringBaseline,
    NormalizedRulesBaseline,
    EmbeddingRetrievalCosineBaseline,
    NeuralNLIUnconditioned,
    NeuralNLIAttributeConditioned,
    GuardsNLIHybrid,
)
from research.track1_v2.h09_nli_v2.contracts import ComparisonLabel, ConflictTestCaseV2, ComparatorPredictionV2
from research.track1_v2.h09_nli_v2.dataset import (
    build_raw_v2_test_cases,
    load_v2_dataset,
    save_v2_dataset,
)
from research.track1_v2.h09_nli_v2.evaluator import (
    calculate_metrics_v2,
    compute_paired_difference_ci,
    evaluate_comparator_v2,
)
from research.track1_v2.h09_nli_v2.graph_bridge import build_conflict_graph_v2


def get_available_comparators(device: str = "cpu") -> Dict[str, BaseComparatorV2]:
    return {
        "exact_string": ExactStringBaseline(),
        "normalized_rules": NormalizedRulesBaseline(),
        "embedding_cosine": EmbeddingRetrievalCosineBaseline(device=device),
        "neural_nli_unconditioned": NeuralNLIUnconditioned(device=device),
        "neural_nli_attribute_conditioned": NeuralNLIAttributeConditioned(device=device),
        "guards_nli_hybrid": GuardsNLIHybrid(device=device),
    }


def run_benchmark(
    split: str = "test",
    comparators_filter: Optional[List[str]] = None,
    device: str = "cpu",
    smoke: bool = False,
    output_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    output_dir = output_dir or SCRIPT_DIR
    dataset_path = output_dir / "dataset.json"

    # Always ensure dataset.json and split-manifest.json exist
    all_cases = build_raw_v2_test_cases()
    save_v2_dataset(all_cases, output_dir)

    if split != "all":
        eval_cases = [c for c in all_cases if c.split == split]
    else:
        eval_cases = all_cases

    if smoke:
        eval_cases = eval_cases[:5]

    print(f"\n=======================================================")
    print(f"H9 v2 REAL NLI BENCHMARK RUN (Split: '{split}', N={len(eval_cases)}, Device: '{device}')")
    print(f"=======================================================\n")

    all_comps = get_available_comparators(device=device)
    selected_names = comparators_filter or list(all_comps.keys())

    report: Dict[str, Any] = {
        "format": "acre.research.v2.metrics/1",
        "track_id": "h09_nli_v2",
        "split": split,
        "n_samples": len(eval_cases),
        "device": device,
        "comparators": {},
        "paired_comparisons": {},
    }

    all_predictions: Dict[str, List[ComparatorPredictionV2]] = {}

    for name in selected_names:
        if name not in all_comps:
            print(f"[WARN] Unknown comparator: {name}, skipping.")
            continue
        comp = all_comps[name]
        print(f"-> Evaluating '{name}'...")
        metrics, preds = evaluate_comparator_v2(comp, eval_cases)
        all_predictions[name] = preds
        report["comparators"][name] = {
            "metrics": metrics.to_dict(),
            "predictions": [p.to_dict() for p in preds],
        }
        print(
            f"   Acc: {metrics.accuracy_5class*100:5.1f}% | "
            f"Macro-F1: {metrics.macro_f1_5class*100:5.1f}% (95% CI: [{metrics.bootstrap_macro_f1_ci95[0]:.3f}, {metrics.bootstrap_macro_f1_ci95[1]:.3f}]) | "
            f"FAR: {metrics.false_alarm_rate*100:5.1f}% | "
            f"MCR: {metrics.missed_conflict_rate*100:5.1f}% | "
            f"P50 Latency: {metrics.latency_p50_ms:6.2f} ms | "
            f"P95: {metrics.latency_p95_ms:6.2f} ms"
        )

    # Compute paired statistical bootstrap comparisons
    if len(eval_cases) >= 10:
        pairs_to_test = [
            ("neural_nli_attribute_conditioned", "normalized_rules"),
            ("neural_nli_attribute_conditioned", "neural_nli_unconditioned"),
            ("guards_nli_hybrid", "normalized_rules"),
            ("guards_nli_hybrid", "neural_nli_attribute_conditioned"),
            ("normalized_rules", "embedding_cosine"),
        ]
        print("\n--- Paired Bootstrap 95% Confidence Intervals (Difference in Macro-F1) ---")
        for name_a, name_b in pairs_to_test:
            if name_a in all_predictions and name_b in all_predictions:
                diff, ci_l, ci_u = compute_paired_difference_ci(
                    eval_cases,
                    all_predictions[name_a],
                    all_predictions[name_b],
                    n_bootstrap=1000,
                    seed=42,
                )
                report["paired_comparisons"][f"{name_a}_minus_{name_b}"] = {
                    "method_a": name_a,
                    "method_b": name_b,
                    "macro_f1_diff": diff,
                    "ci95_lower": ci_l,
                    "ci95_upper": ci_u,
                    "significant_positive": ci_l > 0.0,
                }
                sig_flag = "SIGNIFICANT" if ci_l > 0.0 else ("SIGNIFICANT_NEGATIVE" if ci_u < 0.0 else "NOT_SIGNIFICANT")
                print(f"   {name_a} vs {name_b}: diff={diff:+.4f}, 95% CI=[{ci_l:+.4f}, {ci_u:+.4f}] -> {sig_flag}")

    # Build and save sample canonical semantic graph
    # Pick the first CONTRADICTS case
    conflict_cases = [c for c in eval_cases if c.ground_truth == ComparisonLabel.CONTRADICTS]
    if conflict_cases and "guards_nli_hybrid" in all_predictions:
        idx = eval_cases.index(conflict_cases[0])
        sample_case = conflict_cases[0]
        sample_pred = all_predictions["guards_nli_hybrid"][idx]
        sample_graph = build_conflict_graph_v2(sample_case, sample_pred, "guards_nli_hybrid")
        sample_graph_path = output_dir / "sample_conflict_graph.json"
        sample_graph_path.write_text(json.dumps(sample_graph.to_dict(), indent=2), encoding="utf-8")
        print(f"\n[INFO] Saved sample conflict graph to {sample_graph_path.name}")

    # Save metrics.json (clean summary metrics without full predictions for readability)
    metrics_summary: Dict[str, Any] = {
        "format": "acre.research.v2.metrics/1",
        "track_id": "h09_nli_v2",
        "split": split,
        "n_samples": len(eval_cases),
        "device": device,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "comparators": {name: data["metrics"] for name, data in report["comparators"].items()},
        "paired_comparisons": report["paired_comparisons"],
    }
    metrics_path = output_dir / "metrics.json"
    metrics_path.write_text(json.dumps(metrics_summary, indent=2), encoding="utf-8")
    print(f"[INFO] Saved metrics summary to {metrics_path.name}")

    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Track 1 H9 v2 Evaluation Runner")
    parser.add_argument("--split", choices=["train", "dev", "test", "all"], default="test", help="Dataset split to evaluate")
    parser.add_argument("--comparators", type=str, default=None, help="Comma-separated comparator list")
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu", help="Compute device for neural inference")
    parser.add_argument("--smoke", action="store_true", help="Run smoke test on 5 cases")
    parser.add_argument("--inspect", type=str, default=None, help="Inspect a specific test case ID")
    args = parser.parse_args()

    if args.inspect:
        cases = build_raw_v2_test_cases()
        matched = [c for c in cases if c.id == args.inspect]
        if not matched:
            print(f"Case '{args.inspect}' not found.")
            sys.exit(1)
        c = matched[0]
        print(f"Case ID: {c.id} (Category: {c.category}, Split: {c.split})")
        print(f"Entity: {c.entity} | Attribute: {c.attribute} ({c.attribute_description})")
        print(f"Claim A: \"{c.claim_a.quote}\" [{c.claim_a.doc_id}] @ {c.claim_a.timestamp}")
        print(f"Claim B: \"{c.claim_b.quote}\" [{c.claim_b.doc_id}] @ {c.claim_b.timestamp}")
        print(f"Ground Truth: {c.ground_truth.value}")
        print(f"Explanation: {c.explanation}")
        print(f"Adjudication Rule: {c.adjudication_rule}")
        return

    comps = [c.strip() for c in args.comparators.split(",")] if args.comparators else None
    run_benchmark(split=args.split, comparators_filter=comps, device=args.device, smoke=args.smoke)


if __name__ == "__main__":
    main()
