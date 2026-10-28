"""Evaluation harness, bootstrap confidence intervals, ablation suite, and metrics for H5 v2."""
from __future__ import annotations

import json
import random
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from .dataset import DOMNode, FieldAnnotation, PageData, crop_node_region
from .models import (
    CropTextScorer,
    DOMProximityScorer,
    EmbeddingExtractorV2,
    FullFusionScorer,
    GeometryOnlyScorer,
    TextGeometryScorer,
    TextOnlyScorer,
)


@dataclass
class QueryResult:
    template_id: str
    condition: str
    field_name: str
    is_grounded: bool
    is_em: bool
    gt_rank: int
    is_visually_ambiguous: bool
    latency_ms: float
    top_cand_id: str
    gt_node_id: str
    top_cand_text: str
    gt_text: str


def evaluate_page_v2(
    page: PageData,
    scorer: Any,
    screenshot_path: str,
    pixel_mode: str = "normal",
) -> List[QueryResult]:
    """Evaluates all field annotations on a single page for a given scorer and pixel mode."""
    node_map = {n.node_id: n for n in page.nodes}
    candidates = [node_map[cid] for cid in page.candidate_node_ids if cid in node_map]

    results = []
    # If permuted mode, pre-crop candidate images and shuffle
    permuted_crops = {}
    if pixel_mode == "permuted":
        crops = [crop_node_region(screenshot_path, c) for c in candidates]
        shuffled = list(crops)
        random.shuffle(shuffled)
        permuted_crops = {c.node_id: sh for c, sh in zip(candidates, shuffled)}

    for ann in page.annotations:
        anchor = node_map.get(ann.label_anchor_node_id)
        gt_node = node_map.get(ann.value_node_id)
        if not anchor or not gt_node:
            continue

        eval_pool = list(candidates)
        if gt_node not in eval_pool:
            eval_pool.append(gt_node)

        t0 = time.perf_counter()
        scores = []
        for cand in eval_pool:
            perm_crop = permuted_crops.get(cand.node_id) if pixel_mode == "permuted" else None

            if isinstance(scorer, DOMProximityScorer):
                s = scorer.score_pair(anchor, cand)
            elif isinstance(scorer, TextOnlyScorer):
                s = scorer.score_pair(anchor, cand)
            elif isinstance(scorer, GeometryOnlyScorer):
                s = scorer.score_pair(anchor, cand)
            elif isinstance(scorer, TextGeometryScorer):
                s = scorer.score_pair(anchor, cand)
            elif isinstance(scorer, CropTextScorer):
                s = scorer.score_pair(anchor, cand, screenshot_path, pixel_mode=pixel_mode)
            elif isinstance(scorer, FullFusionScorer):
                s = scorer.score_pair(anchor, cand, screenshot_path, pixel_mode=pixel_mode, permuted_crop=perm_crop)
            else:
                raise ValueError(f"Unknown scorer {type(scorer)}")
            scores.append((s, cand))

        latency_ms = (time.perf_counter() - t0) * 1000.0

        scores.sort(key=lambda x: x[0], reverse=True)
        top_cand = scores[0][1]

        gt_rank = 1 + [cand.node_id for _, cand in scores].index(gt_node.node_id)
        is_grounded = (top_cand.node_id == gt_node.node_id)
        is_em = (top_cand.text.strip().lower() == gt_node.text.strip().lower())

        results.append(
            QueryResult(
                template_id=page.template_id,
                condition=page.condition,
                field_name=ann.field_name,
                is_grounded=is_grounded,
                is_em=is_em,
                gt_rank=gt_rank,
                is_visually_ambiguous=ann.is_visually_ambiguous,
                latency_ms=latency_ms,
                top_cand_id=top_cand.node_id,
                gt_node_id=gt_node.node_id,
                top_cand_text=top_cand.text,
                gt_text=gt_node.text,
            )
        )

    return results


def bootstrap_paired_difference(
    results_a: List[QueryResult],
    results_b: List[QueryResult],
    templates: List[str],
    n_bootstrap: int = 1000,
    alpha: float = 0.05,
    seed: int = 42,
) -> Tuple[float, float, float]:
    """Computes paired bootstrap confidence interval grouped by independent website/template."""
    rng = np.random.default_rng(seed)

    # Group scores by template
    scores_a_by_tmpl = {t: [] for t in templates}
    scores_b_by_tmpl = {t: [] for t in templates}

    for ra, rb in zip(results_a, results_b):
        scores_a_by_tmpl[ra.template_id].append(1.0 if ra.is_grounded else 0.0)
        scores_b_by_tmpl[rb.template_id].append(1.0 if rb.is_grounded else 0.0)

    # Average score per template
    mean_a_per_tmpl = np.array([np.mean(scores_a_by_tmpl[t]) if scores_a_by_tmpl[t] else 0.0 for t in templates])
    mean_b_per_tmpl = np.array([np.mean(scores_b_by_tmpl[t]) if scores_b_by_tmpl[t] else 0.0 for t in templates])

    point_diff = float(np.mean(mean_a_per_tmpl - mean_b_per_tmpl))

    diffs = []
    n_t = len(templates)
    for _ in range(n_bootstrap):
        boot_idx = rng.integers(0, n_t, size=n_t)
        diff = np.mean(mean_a_per_tmpl[boot_idx] - mean_b_per_tmpl[boot_idx])
        diffs.append(diff)

    lower = float(np.percentile(diffs, 100.0 * (alpha / 2.0)))
    upper = float(np.percentile(diffs, 100.0 * (1.0 - alpha / 2.0)))
    return point_diff, lower, upper


def run_full_benchmark_v2(
    pages: List[PageData],
    extractor: EmbeddingExtractorV2,
    cache_dir: Path,
) -> Dict[str, Any]:
    """Runs v2 comparative evaluation across all 6 models, ablations, and bootstrap intervals."""
    train_pages = [p for p in pages if p.split == "train"]
    dev_pages = [p for p in pages if p.split == "dev"]
    test_pages = [p for p in pages if p.split == "test"]

    test_templates = sorted(list(set(p.template_id for p in test_pages)))

    print(f"Preparing v2 models... (Train: {len(train_pages)}, Dev: {len(dev_pages)}, Test: {len(test_pages)} pages)")

    # 1. Instantiate models
    dom_scorer = DOMProximityScorer()
    text_scorer = TextOnlyScorer(extractor)
    geom_scorer = GeometryOnlyScorer()
    text_geom_scorer = TextGeometryScorer(extractor)
    crop_text_scorer = CropTextScorer(extractor)
    fusion_scorer = FullFusionScorer(extractor)

    # 2. Train on Train Split
    print("Training Geometry and Text+Geometry weights on Train split...")
    train_pairs: List[Tuple[DOMNode, DOMNode, float]] = []
    fusion_features: List[np.ndarray] = []
    fusion_labels: List[float] = []

    for p in train_pages:
        node_map = {n.node_id: n for n in p.nodes}
        cands = [node_map[cid] for cid in p.candidate_node_ids if cid in node_map]
        for ann in p.annotations:
            anchor = node_map.get(ann.label_anchor_node_id)
            gt_node = node_map.get(ann.value_node_id)
            if not anchor or not gt_node:
                continue

            train_pairs.append((anchor, gt_node, 1.0))
            feat_pos = fusion_scorer.extract_features(anchor, gt_node, p.screenshot_path)
            fusion_features.append(feat_pos)
            fusion_labels.append(1.0)

            negatives = [c for c in cands if c.node_id != gt_node.node_id][:3]
            for neg in negatives:
                train_pairs.append((anchor, neg, 0.0))
                feat_neg = fusion_scorer.extract_features(anchor, neg, p.screenshot_path)
                fusion_features.append(feat_neg)
                fusion_labels.append(0.0)

    geom_scorer.train_weights(train_pairs)
    text_geom_scorer.train_weights(train_pairs)

    print("Training Full Fusion Head on Train split...")
    fusion_scorer.fit_on_train(fusion_features, fusion_labels, epochs=35)
    extractor.save_cache()

    # Models and Ablations to evaluate
    eval_configs = [
        ("DOM-Proximity Rules", dom_scorer, "normal"),
        ("Text-Only Bi-Encoder", text_scorer, "normal"),
        ("Geometry-Only Scorer", geom_scorer, "normal"),
        ("Text + Geometrie (Text+Spatial)", text_geom_scorer, "normal"),
        ("Crop + Tekst (Multimodal Crop, No Geometry)", crop_text_scorer, "normal"),
        ("Full Fusion (DOM-VG v2)", fusion_scorer, "normal"),
        ("Full Fusion (Masked Pixels Ablation)", fusion_scorer, "masked"),
        ("Full Fusion (Permuted Pixels Ablation)", fusion_scorer, "permuted"),
    ]

    results_by_config: Dict[str, List[QueryResult]] = {}
    metrics_summary: Dict[str, Any] = {}

    conditions = ["clean", "css_reading_order_mutation", "dom_wrapper_obfuscation", "spatial_shift_mutation"]

    for name, scorer, p_mode in eval_configs:
        print(f"\nEvaluating {name} (pixel_mode={p_mode})...")
        all_test_queries: List[QueryResult] = []

        for p in test_pages:
            res = evaluate_page_v2(p, scorer, p.screenshot_path, pixel_mode=p_mode)
            all_test_queries.extend(res)

        results_by_config[name] = all_test_queries

        # Compute metrics across conditions
        clean_q = [q for q in all_test_queries if q.condition == "clean"]
        mutated_q = [q for q in all_test_queries if q.condition != "clean"]
        vis_amb_q = [q for q in all_test_queries if q.is_visually_ambiguous]

        overall_acc = float(np.mean([q.is_grounded for q in all_test_queries]))
        clean_acc = float(np.mean([q.is_grounded for q in clean_q])) if clean_q else 0.0
        mutated_acc = float(np.mean([q.is_grounded for q in mutated_q])) if mutated_q else 0.0
        vis_amb_acc = float(np.mean([q.is_grounded for q in vis_amb_q])) if vis_amb_q else 0.0
        avg_latency = float(np.mean([q.latency_ms for q in all_test_queries]))

        metrics_summary[name] = {
            "overall_accuracy": overall_acc,
            "clean_accuracy": clean_acc,
            "mutated_combined_accuracy": mutated_acc,
            "visually_ambiguous_accuracy": vis_amb_acc,
            "avg_latency_ms": avg_latency,
            "n_queries": len(all_test_queries),
            "n_mutated_queries": len(mutated_q),
            "n_visually_ambiguous": len(vis_amb_q),
        }

        print(f"  Overall Acc: {overall_acc:.3f} | Mutated Acc: {mutated_acc:.3f} | Vis-Ambiguous Acc: {vis_amb_acc:.3f} | Latency: {avg_latency:.2f} ms")

    # Bootstrap Paired Differences
    # 1. Claim 1: Text+Geometry vs best simple baseline (DOM-Proximity or Text-Only)
    best_simple_name = "DOM-Proximity Rules" if metrics_summary["DOM-Proximity Rules"]["mutated_combined_accuracy"] > metrics_summary["Text-Only Bi-Encoder"]["mutated_combined_accuracy"] else "Text-Only Bi-Encoder"

    res_tg = [q for q in results_by_config["Text + Geometrie (Text+Spatial)"] if q.condition != "clean"]
    res_simple = [q for q in results_by_config[best_simple_name] if q.condition != "clean"]
    diff_geom, ci_l_geom, ci_u_geom = bootstrap_paired_difference(res_tg, res_simple, test_templates)

    claim1_passed = (diff_geom * 100.0 >= 5.0 and ci_l_geom > 0.0)

    # 2. Claim 2: Full Fusion vs Text+Geometry on Visually Ambiguous stratum
    res_ff_amb = [q for q in results_by_config["Full Fusion (DOM-VG v2)"] if q.is_visually_ambiguous]
    res_tg_amb = [q for q in results_by_config["Text + Geometrie (Text+Spatial)"] if q.is_visually_ambiguous]
    diff_pixel_amb, ci_l_pixel, ci_u_pixel = bootstrap_paired_difference(res_ff_amb, res_tg_amb, test_templates)

    diff_pixel_total = (metrics_summary["Full Fusion (DOM-VG v2)"]["overall_accuracy"] - metrics_summary["Text + Geometrie (Text+Spatial)"]["overall_accuracy"]) * 100.0

    # Pixel ablation check: did masking pixels cause degradation?
    masked_amb_acc = metrics_summary["Full Fusion (Masked Pixels Ablation)"]["visually_ambiguous_accuracy"]
    normal_amb_acc = metrics_summary["Full Fusion (DOM-VG v2)"]["visually_ambiguous_accuracy"]
    pixel_masking_drop = (normal_amb_acc - masked_amb_acc) * 100.0

    latency_ff = metrics_summary["Full Fusion (DOM-VG v2)"]["avg_latency_ms"]
    latency_budget_met = (latency_ff < 50.0)

    claim2_passed = (
        diff_pixel_amb * 100.0 >= 3.0
        and diff_pixel_total >= -1.0
        and latency_budget_met
        and pixel_masking_drop >= 1.0
    )

    # Candidate recall across test pages
    cand_recalls = [p.candidate_recall for p in test_pages]
    mean_cand_recall = float(np.mean(cand_recalls))

    final_results = {
        "metrics_summary": metrics_summary,
        "claims": {
            "claim_1_geometry": {
                "name": "2D Bounding-Box Geometry vs Best Simple Baseline on Mutated Pages",
                "best_simple_baseline": best_simple_name,
                "text_geometry_acc": metrics_summary["Text + Geometrie (Text+Spatial)"]["mutated_combined_accuracy"],
                "simple_baseline_acc": metrics_summary[best_simple_name]["mutated_combined_accuracy"],
                "delta_percentage_points": diff_geom * 100.0,
                "ci_95_lower": ci_l_geom * 100.0,
                "ci_95_upper": ci_u_geom * 100.0,
                "threshold_points": 5.0,
                "ci_strictly_above_zero": (ci_l_geom > 0.0),
                "verdict": "SUPPORTED" if claim1_passed else "NOT_SUPPORTED",
            },
            "claim_2_pixels": {
                "name": "Visual Image Crops vs Text+Geometry on Visually Ambiguous Stratum",
                "full_fusion_ambiguous_acc": normal_amb_acc,
                "text_geom_ambiguous_acc": metrics_summary["Text + Geometrie (Text+Spatial)"]["visually_ambiguous_accuracy"],
                "delta_ambiguous_points": diff_pixel_amb * 100.0,
                "ci_95_lower": ci_l_pixel * 100.0,
                "ci_95_upper": ci_u_pixel * 100.0,
                "delta_overall_points": diff_pixel_total,
                "pixel_masking_drop_points": pixel_masking_drop,
                "latency_ms": latency_ff,
                "latency_budget_met": latency_budget_met,
                "threshold_points": 3.0,
                "verdict": "SUPPORTED" if claim2_passed else "NOT_SUPPORTED",
            },
        },
        "candidate_filtering": {
            "mean_candidate_recall": mean_cand_recall,
            "n_test_pages": len(test_pages),
        },
    }

    metrics_file = cache_dir / "metrics.json"
    metrics_file.write_text(json.dumps(final_results, indent=2), encoding="utf-8")
    print(f"\nSaved v2 metrics to {metrics_file}")
    return final_results
