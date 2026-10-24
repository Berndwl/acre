"""Unit and integration tests for H5 DOM-VG."""
import math
from pathlib import Path
import numpy as np
import pytest
from PIL import Image

from research.track1.h05_dom.dataset import (
    DOMNode,
    FieldAnnotation,
    PageData,
    TEMPLATES_CONFIG,
    render_html_page,
    crop_node_region,
)
from research.track1.h05_dom.models import (
    compute_spatial_geometry_features,
    DOMOnlyScorer,
)
from research.track1.h05_dom.evaluate import (
    aggregate_metrics,
    evaluate_page,
)


def test_spatial_geometry_features():
    anchor = DOMNode(
        node_id="lbl_price",
        tag="span",
        text="Price:",
        xpath="/html/body/div/div/span[1]",
        tree_depth=4,
        tree_index=10,
        x=100.0,
        y=200.0,
        width=50.0,
        height=20.0,
        is_leaf=True,
        classes=["label"],
    )
    # Candidate immediately to the right and aligned horizontally
    cand_right = DOMNode(
        node_id="val_price",
        tag="span",
        text="€ 99.00",
        xpath="/html/body/div/div/span[2]",
        tree_depth=4,
        tree_index=11,
        x=200.0,
        y=200.0,
        width=60.0,
        height=20.0,
        is_leaf=True,
        classes=["value"],
    )

    feat = compute_spatial_geometry_features(anchor, cand_right, page_width=800.0, page_height=650.0)
    assert len(feat) == 10
    # delta_x > 0
    assert feat[0] > 0
    # delta_y close to 0 (aligned horizontally)
    assert abs(feat[1]) < 0.01
    # is_to_right should be 1.0
    assert feat[5] == 1.0
    # depth difference should be 0.0
    assert feat[7] == 0.0
    # index difference should be (11 - 10) / 50 = 0.02
    assert abs(feat[8] - 0.02) < 1e-4


def test_render_html_page_conditions():
    tmpl = TEMPLATES_CONFIG[0]
    for cond in ["clean", "css_reading_order_mutation", "dom_wrapper_obfuscation", "spatial_shift_mutation"]:
        html = render_html_page(tmpl, cond)
        assert "<!DOCTYPE html>" in html
        assert tmpl["title"] in html
        for fname, lbl, val in tmpl["fields"]:
            assert lbl in html
            assert val in html
            assert f"lbl_{fname}" in html
            assert f"val_{fname}" in html

        if cond == "css_reading_order_mutation":
            assert "row-reverse" in html
        elif cond == "dom_wrapper_obfuscation":
            assert "_inner_lvl" in html
        elif cond == "spatial_shift_mutation":
            assert "columns-layout" in html


def test_crop_node_region_degenerate_fallback(tmp_path):
    img = Image.new("RGB", (200, 200), color="white")
    img_path = tmp_path / "test_screen.png"
    img.save(img_path)

    # Degenerate node (out of bounds or width 0)
    degen_node = DOMNode(
        node_id="deg",
        tag="span",
        text="",
        xpath="",
        tree_depth=1,
        tree_index=1,
        x=250.0,
        y=250.0,
        width=0.0,
        height=0.0,
        is_leaf=True,
        classes=[],
    )
    cropped = crop_node_region(str(img_path), degen_node)
    assert isinstance(cropped, Image.Image)
    assert cropped.size == (16, 16)


def test_dom_only_scorer():
    scorer = DOMOnlyScorer()
    anchor = DOMNode("lbl", "span", "Total:", "", 3, 5, 50, 100, 40, 20, True, [])
    cand_good = DOMNode("val1", "span", "€ 150.00", "", 3, 6, 150, 100, 50, 20, True, [])
    cand_bad = DOMNode("val2", "span", "Welcome to store", "", 2, 2, 50, 20, 200, 30, True, [])

    score_good = scorer.score_pair(anchor, cand_good)
    score_bad = scorer.score_pair(anchor, cand_bad)
    assert score_good > score_bad


def test_aggregate_metrics():
    query_results = [
        {"field_name": "price", "is_grounded": True, "is_em": True, "gt_rank": 1, "latency_ms": 2.5},
        {"field_name": "price", "is_grounded": False, "is_em": False, "gt_rank": 3, "latency_ms": 2.5},
        {"field_name": "sku", "is_grounded": True, "is_em": True, "gt_rank": 1, "latency_ms": 3.0},
    ]
    metrics = aggregate_metrics("TestModel", "test", "clean", query_results)
    assert metrics.n_queries == 3
    assert abs(metrics.grounding_accuracy - 2.0 / 3.0) < 1e-4
    assert abs(metrics.exact_match - 2.0 / 3.0) < 1e-4
    assert abs(metrics.mean_rank - (1 + 3 + 1) / 3.0) < 1e-4
