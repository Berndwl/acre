"""Reproducible CLI and evaluation runner for Track 1 H9 (Graph-NLI)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any, Dict, List

# Ensure repository root and src are on sys.path
REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from research.track1.h09_nli.comparators import (
    BaseComparator,
    ExactStringComparator,
    NormalizedRuleComparator,
    EmbeddingCosineComparator,
    CrossEncoderWithoutContext,
    GraphNLIAttributeConditioned,
    GLiNERDecideComparator,
)
from research.track1.h09_nli.contracts import ConflictTestCase
from research.track1.h09_nli.dataset import (
    generate_extended_dataset,
    load_dataset_manifest,
    save_dataset_manifest,
)
from research.track1.h09_nli.evaluator import evaluate_comparator
from research.track1.h09_nli.graph_bridge import build_conflict_graph
from research.track1.h09_nli.viewer import generate_html_viewer, inspect_case_cli


def get_available_comparators(include_gliner: bool = True) -> Dict[str, BaseComparator]:
    comps: Dict[str, BaseComparator] = {
        "exact_string": ExactStringComparator(),
        "normalized_rules": NormalizedRuleComparator(),
        "embedding_cosine": EmbeddingCosineComparator(),
        "cross_encoder_no_context": CrossEncoderWithoutContext(),
        "graph_nli_attribute_conditioned": GraphNLIAttributeConditioned(),
    }
    if include_gliner:
        comps["gliner_decide"] = GLiNERDecideComparator()
    return comps


def run_benchmark(
    split: str = "test",
    comparators_filter: List[str] = None,
    output_dir: Path = None,
) -> Dict[str, Any]:
    output_dir = output_dir or Path(__file__).parent
    dataset_path = output_dir / "dataset.json"

    if not dataset_path.is_file():
        cases = generate_extended_dataset()
        save_dataset_manifest(cases, dataset_path)
    else:
        cases = load_dataset_manifest(dataset_path)

    if split != "all":
        eval_cases = [c for c in cases if c.split == split]
    else:
        eval_cases = cases

    print(f"\n=======================================================")
    print(f"H9 GRAPH-NLI BENCHMARK RUN (Split: '{split}', N={len(eval_cases)})")
    print(f"=======================================================\n")

    all_comps = get_available_comparators()
    selected_names = comparators_filter or list(all_comps.keys())

    report: Dict[str, Any] = {
        "split": split,
        "n_samples": len(eval_cases),
        "comparators": {},
    }

    for name in selected_names:
        if name not in all_comps:
            print(f"[WARN] Unknown comparator: {name}, skipping.")
            continue
        comp = all_comps[name]
        print(f"-> Evaluating '{name}'...")
        metrics, preds = evaluate_comparator(comp, eval_cases)
        report["comparators"][name] = {
            "metrics": metrics.to_dict(),
            "cases": [c.to_dict() for c in eval_cases],
            "predictions": [p.to_dict() for p in preds],
        }
        print(
            f"   Acc: {metrics.accuracy_4class*100:5.1f}% | "
            f"Macro-F1: {metrics.macro_f1_4class*100:5.1f}% | "
            f"FAR (False Alarms): {metrics.false_alarm_rate*100:5.1f}% | "
            f"MCR (Missed): {metrics.missed_conflict_rate*100:5.1f}% | "
            f"P50 Latency: {metrics.latency_p50_ms:6.2f} ms"
        )

    # Save outputs
    eval_json_path = output_dir / "eval_results.json"
    eval_json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n[OK] Results written to: {eval_json_path}")

    html_path = output_dir / "case_viewer.html"
    generate_html_viewer(report, html_path)
    print(f"[OK] Standalone HTML case inspector generated: {html_path}")

    # Generate sample canonical graph for demonstration
    sample_case = next((c for c in eval_cases if c.ground_truth.value == "CONTRADICTS"), eval_cases[0])
    graph_comp = all_comps["graph_nli_attribute_conditioned"]
    pred = graph_comp.compare(sample_case)
    sample_graph = build_conflict_graph(sample_case, pred, graph_comp.name)
    graph_json_path = output_dir / "sample_conflict_graph.json"
    graph_json_path.write_text(json.dumps(sample_graph.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[OK] Sample CanonicalSemanticGraph exported to: {graph_json_path}")

    return report


def main():
    parser = argparse.ArgumentParser(description="H9 Graph-NLI Benchmark Runner")
    parser.add_argument("--split", choices=["test", "dev", "train", "all"], default="test",
                        help="Dataset split to evaluate")
    parser.add_argument("--comparators", nargs="*", default=None,
                        help="List of comparators to evaluate (default: all)")
    parser.add_argument("--inspect", type=str, default=None,
                        help="Specific Case ID to inspect across comparators")
    parser.add_argument("--smoke", action="store_true",
                        help="Run smoke test on first 5 cases")
    args = parser.parse_args()

    track_dir = Path(__file__).parent

    if args.inspect:
        dataset_path = track_dir / "dataset.json"
        if not dataset_path.is_file():
            cases = generate_extended_dataset()
            save_dataset_manifest(cases, dataset_path)
        else:
            cases = load_dataset_manifest(dataset_path)

        target = next((c for c in cases if c.id == args.inspect), None)
        if not target:
            print(f"Error: Case ID '{args.inspect}' not found.")
            sys.exit(1)

        comps = get_available_comparators()
        preds = {name: comp.compare(target) for name, comp in comps.items()}
        inspect_case_cli(target, preds)
        return

    if args.smoke:
        print("[SMOKE TEST] Running fast smoke evaluation...")
        cases = generate_extended_dataset()[:5]
        comps = get_available_comparators()
        for name, comp in comps.items():
            metrics, _ = evaluate_comparator(comp, cases)
            print(f"  {name:30s} -> Acc: {metrics.accuracy_4class*100:.1f}%, P50: {metrics.latency_p50_ms:.2f}ms")
        print("[SMOKE TEST] Completed successfully.")
        return

    run_benchmark(split=args.split, comparators_filter=args.comparators, output_dir=track_dir)


if __name__ == "__main__":
    main()
