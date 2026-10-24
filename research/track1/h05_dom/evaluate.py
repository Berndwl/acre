"""Evaluation harness, metrics computation, and ablation suite for H5 (DOM-VG)."""
from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from .dataset import DOMNode, FieldAnnotation, PageData
from .models import (
    DOMOnlyScorer,
    DOMVGScorer,
    EmbeddingExtractor,
    MultimodalScorer,
    TextGeometryScorer,
    TextOnlyScorer,
    compute_spatial_geometry_features,
)


@dataclass
class EvaluationMetrics:
    model_name: str
    split: str
    condition: str
    n_queries: int
    grounding_accuracy: float
    exact_match: float
    precision: float
    recall: float
    f1: float
    mean_rank: float
    avg_latency_ms: float


def evaluate_page(
    page: PageData,
    scorer: Any,
    screenshot_path: str,
) -> List[Dict[str, Any]]:
    """Evaluates all field annotations on a single page for a given scorer."""
    node_map = {n.node_id: n for n in page.nodes}
    candidates = [node_map[cid] for cid in page.candidate_node_ids if cid in node_map]

    results = []
    for ann in page.annotations:
        anchor = node_map.get(ann.label_anchor_node_id)
        gt_node = node_map.get(ann.value_node_id)
        if not anchor or not gt_node:
            continue

        # If gt_node is somehow missing from candidates, ensure it is in the evaluation pool
        # to test true ranking performance among candidate set
        eval_pool = list(candidates)
        if gt_node not in eval_pool:
            eval_pool.append(gt_node)

        # Score candidates
        t0 = time.perf_counter()
        scores = []
        for cand in eval_pool:
            if isinstance(scorer, DOMOnlyScorer):
                s = scorer.score_pair(anchor, cand)
            elif isinstance(scorer, TextOnlyScorer):
                s = scorer.score_pair(anchor, cand)
            elif isinstance(scorer, TextGeometryScorer):
                s = scorer.score_pair(anchor, cand)
            elif isinstance(scorer, MultimodalScorer):
                s = scorer.score_pair(anchor, cand, screenshot_path)
            elif isinstance(scorer, DOMVGScorer):
                s = scorer.score_pair(anchor, cand, screenshot_path)
            else:
                raise ValueError(f"Unknown scorer {type(scorer)}")
            scores.append((s, cand))

        latency_ms = (time.perf_counter() - t0) * 1000.0

        # Sort descending by score
        scores.sort(key=lambda x: x[0], reverse=True)
        top_cand = scores[0][1]

        # Rank of ground truth candidate (1-based)
        gt_rank = 1 + [cand.node_id for _, cand in scores].index(gt_node.node_id)

        is_grounded = (top_cand.node_id == gt_node.node_id)
        is_em = (top_cand.text.strip().lower() == gt_node.text.strip().lower())

        results.append({
            "field_name": ann.field_name,
            "is_grounded": is_grounded,
            "is_em": is_em,
            "gt_rank": gt_rank,
            "latency_ms": latency_ms,
            "top_cand_id": top_cand.node_id,
            "gt_node_id": gt_node.node_id,
            "top_cand_text": top_cand.text,
            "gt_text": gt_node.text,
        })

    return results


def aggregate_metrics(model_name: str, split: str, condition: str, query_results: List[Dict[str, Any]]) -> EvaluationMetrics:
    if not query_results:
        return EvaluationMetrics(
            model_name=model_name,
            split=split,
            condition=condition,
            n_queries=0,
            grounding_accuracy=0.0,
            exact_match=0.0,
            precision=0.0,
            recall=0.0,
            f1=0.0,
            mean_rank=0.0,
            avg_latency_ms=0.0,
        )

    n = len(query_results)
    acc = sum(1 for r in query_results if r["is_grounded"]) / n
    em = sum(1 for r in query_results if r["is_em"]) / n
    mean_rank = sum(r["gt_rank"] for r in query_results) / n
    avg_latency = sum(r["latency_ms"] for r in query_results) / n

    # Binary top-1 classification metrics
    # In single-choice setting with 1 ground truth per query, precision == recall == accuracy == F1
    # For field-level macro-F1:
    fields = set(r["field_name"] for r in query_results)
    f1_list = []
    for f in fields:
        f_res = [r for r in query_results if r["field_name"] == f]
        f_acc = sum(1 for r in f_res if r["is_grounded"]) / len(f_res)
        f1_list.append(f_acc)
    macro_f1 = float(np.mean(f1_list))

    return EvaluationMetrics(
        model_name=model_name,
        split=split,
        condition=condition,
        n_queries=n,
        grounding_accuracy=float(acc),
        exact_match=float(em),
        precision=float(acc),
        recall=float(acc),
        f1=macro_f1,
        mean_rank=float(mean_rank),
        avg_latency_ms=float(avg_latency),
    )


def run_full_benchmark(
    pages: List[PageData],
    extractor: EmbeddingExtractor,
    cache_dir: Path,
) -> Dict[str, Any]:
    """Runs complete comparative evaluation across all 5 models and all splits."""
    train_pages = [p for p in pages if p.split == "train"]
    dev_pages = [p for p in pages if p.split == "dev"]
    test_pages = [p for p in pages if p.split == "test"]

    print(f"Preparing models... (Train: {len(train_pages)}, Dev: {len(dev_pages)}, Test: {len(test_pages)} pages)")

    # 1. Instantiate models
    dom_scorer = DOMOnlyScorer()
    text_scorer = TextOnlyScorer(extractor)
    text_geom_scorer = TextGeometryScorer(extractor)
    mm_scorer = MultimodalScorer(extractor)
    dom_vg_scorer = DOMVGScorer(extractor)

    # 2. Train / calibrate models on Train Split
    print("Training Text+Geometry weights on Train split...")
    train_pairs: List[Tuple[DOMNode, DOMNode, float]] = []
    domvg_features: List[np.ndarray] = []
    domvg_labels: List[float] = []

    for p in train_pages:
        node_map = {n.node_id: n for n in p.nodes}
        cands = [node_map[cid] for cid in p.candidate_node_ids if cid in node_map]
        for ann in p.annotations:
            anchor = node_map.get(ann.label_anchor_node_id)
            gt_node = node_map.get(ann.value_node_id)
            if not anchor or not gt_node:
                continue

            # Positive pair
            train_pairs.append((anchor, gt_node, 1.0))
            feat_pos = dom_vg_scorer.extract_features(anchor, gt_node, p.screenshot_path)
            domvg_features.append(feat_pos)
            domvg_labels.append(1.0)

            # Negative pairs (up to 3 negatives per anchor)
            negatives = [c for c in cands if c.node_id != gt_node.node_id][:3]
            for neg in negatives:
                train_pairs.append((anchor, neg, 0.0))
                feat_neg = dom_vg_scorer.extract_features(anchor, neg, p.screenshot_path)
                domvg_features.append(feat_neg)
                domvg_labels.append(0.0)

    # Fit Text+Geometry
    text_geom_scorer.train_weights(train_pairs)
    # Fit DOM-VG Head
    print("Training DOM-VG Gated Fusion Head on Train split...")
    dom_vg_scorer.fit_on_train(domvg_features, domvg_labels, epochs=30)

    # Save embedding cache after training
    extractor.save_cache()

    models = [dom_scorer, text_scorer, text_geom_scorer, mm_scorer, dom_vg_scorer]
    all_results: Dict[str, Any] = {
        "models": [m.name for m in models],
        "metrics_by_model": {},
        "summary": {},
    }

    # Evaluate on Test Split (and Dev split)
    eval_splits = {"test": test_pages, "dev": dev_pages}
    conditions = ["clean", "css_reading_order_mutation", "dom_wrapper_obfuscation", "spatial_shift_mutation"]

    for model in models:
        m_name = model.name
        print(f"\nEvaluating {m_name}...")
        all_results["metrics_by_model"][m_name] = {}

        for s_name, s_pages in eval_splits.items():
            all_results["metrics_by_model"][m_name][s_name] = {}

            split_all_queries = []
            mutated_queries = []

            for cond in conditions:
                cond_pages = [p for p in s_pages if p.condition == cond]
                cond_queries = []
                for p in cond_pages:
                    res = evaluate_page(p, model, p.screenshot_path)
                    cond_queries.extend(res)

                metrics = aggregate_metrics(m_name, s_name, cond, cond_queries)
                all_results["metrics_by_model"][m_name][s_name][cond] = asdict(metrics)
                split_all_queries.extend(cond_queries)
                if cond != "clean":
                    mutated_queries.extend(cond_queries)

                print(f"  [{s_name.upper()} - {cond}] Grounding Acc: {metrics.grounding_accuracy:.3f}, EM: {metrics.exact_match:.3f}, F1: {metrics.f1:.3f}")

            # Overall & Mutated summary
            overall_m = aggregate_metrics(m_name, s_name, "overall", split_all_queries)
            mutated_m = aggregate_metrics(m_name, s_name, "mutated_combined", mutated_queries)
            clean_m = all_results["metrics_by_model"][m_name][s_name]["clean"]

            retention = mutated_m.f1 / max(1e-4, clean_m["f1"])

            all_results["metrics_by_model"][m_name][s_name]["overall"] = asdict(overall_m)
            all_results["metrics_by_model"][m_name][s_name]["mutated_combined"] = asdict(mutated_m)
            all_results["metrics_by_model"][m_name][s_name]["retention_ratio"] = float(retention)

            print(f"  => [{s_name.upper()} MUTATED COMBINED] F1: {mutated_m.f1:.3f}, Retention: {retention:.3f}")

    # Compute comparison and falsification criterion on TEST split
    test_dom_vg_mut = all_results["metrics_by_model"]["Volledige Combinatie (DOM-VG)"]["test"]["mutated_combined"]
    test_text_mut = all_results["metrics_by_model"]["Text-Only Embedding Scorer"]["test"]["mutated_combined"]
    test_dom_mut = all_results["metrics_by_model"]["DOM-Only Heuristic"]["test"]["mutated_combined"]
    test_geom_mut = all_results["metrics_by_model"]["Text + Geometrie (Text+Spatial)"]["test"]["mutated_combined"]
    test_mm_mut = all_results["metrics_by_model"]["Text + Beeldregio (Multimodal Crop)"]["test"]["mutated_combined"]

    delta_f1_vs_text = (test_dom_vg_mut["f1"] - test_text_mut["f1"]) * 100.0
    delta_f1_vs_dom = (test_dom_vg_mut["f1"] - test_dom_mut["f1"]) * 100.0

    # Also compute Text+Geom vs Text:
    delta_geom_vs_text = (test_geom_mut["f1"] - test_text_mut["f1"]) * 100.0
    # And DOM-VG vs Text+Geom:
    delta_vg_vs_geom = (test_dom_vg_mut["f1"] - test_geom_mut["f1"]) * 100.0

    criterion_threshold = 8.0
    criterion_met = (delta_f1_vs_text >= criterion_threshold)

    all_results["summary"] = {
        "test_f1_clean": {
            "DOM-Only": all_results["metrics_by_model"]["DOM-Only Heuristic"]["test"]["clean"]["f1"],
            "Text-Only": all_results["metrics_by_model"]["Text-Only Embedding Scorer"]["test"]["clean"]["f1"],
            "Text+Geometry": all_results["metrics_by_model"]["Text + Geometrie (Text+Spatial)"]["test"]["clean"]["f1"],
            "Multimodal-Crop": all_results["metrics_by_model"]["Text + Beeldregio (Multimodal Crop)"]["test"]["clean"]["f1"],
            "DOM-VG": all_results["metrics_by_model"]["Volledige Combinatie (DOM-VG)"]["test"]["clean"]["f1"],
        },
        "test_f1_mutated_combined": {
            "DOM-Only": test_dom_mut["f1"],
            "Text-Only": test_text_mut["f1"],
            "Text+Geometry": test_geom_mut["f1"],
            "Multimodal-Crop": test_mm_mut["f1"],
            "DOM-VG": test_dom_vg_mut["f1"],
        },
        "delta_f1_DOM_VG_vs_Text": delta_f1_vs_text,
        "delta_f1_DOM_VG_vs_DOM": delta_f1_vs_dom,
        "delta_f1_Geom_vs_Text": delta_geom_vs_text,
        "delta_f1_DOM_VG_vs_Geom": delta_vg_vs_geom,
        "criterion_threshold_points": criterion_threshold,
        "criterion_met": criterion_met,
    }

    # Candidate filtering statistics across entire dataset
    total_dom_nodes = sum(len(p.nodes) for p in pages)
    total_candidates = sum(len(p.candidate_node_ids) for p in pages)
    reduction_pct = (1.0 - total_candidates / max(1.0, total_dom_nodes)) * 100.0

    all_results["candidate_filtering"] = {
        "total_dom_nodes": total_dom_nodes,
        "total_candidates_filtered": total_candidates,
        "reduction_percentage": float(reduction_pct),
        "avg_dom_nodes_per_page": float(total_dom_nodes / len(pages)),
        "avg_candidates_per_page": float(total_candidates / len(pages)),
    }

    results_file = cache_dir / "evaluation_results.json"
    results_file.write_text(json.dumps(all_results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved benchmark evaluation results to {results_file}")

    return all_results
