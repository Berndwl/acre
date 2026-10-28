"""Unit and regression tests for H5 v2."""
import math
from pathlib import Path
import numpy as np
import pytest
from PIL import Image

from research.track1_v2.h05_dom_v2.dataset import (
    DOMNode,
    FieldAnnotation,
    TEMPLATES_CONFIG_V2,
    render_html_page_v2,
    crop_node_region,
)
from research.track1_v2.h05_dom_v2.models import (
    compute_spatial_geometry_features_v2,
    DOMProximityScorer,
    GeometryOnlyScorer,
)
from research.track1_v2.h05_dom_v2.evaluate import (
    bootstrap_paired_difference,
    QueryResult,
)


def test_spatial_geometry_features_v2():
    anchor = DOMNode(
        node_id="n_lbl",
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
        is_visible=True,
        classes=["c_1"],
    )
    cand_right = DOMNode(
        node_id="n_val",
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
        is_visible=True,
        classes=["c_2"],
    )

    feat = compute_spatial_geometry_features_v2(anchor, cand_right, page_width=800.0, page_height=650.0)
    assert len(feat) == 10
    assert feat[0] > 0  # dx > 0
    assert abs(feat[1]) < 0.01  # dy ~ 0 (aligned)
    assert feat[5] == 1.0  # is_to_right
    assert feat[7] == 0.0  # depth diff
    assert abs(feat[8] - 0.02) < 1e-4  # index diff


def test_render_html_no_label_leak():
    tmpl = TEMPLATES_CONFIG_V2[0]
    for cond in ["clean", "css_reading_order_mutation", "dom_wrapper_obfuscation", "spatial_shift_mutation"]:
        html, l_hashes, v_hashes = render_html_page_v2(tmpl, cond)
        assert "<!DOCTYPE html>" in html
        # Crucial check: verify that field names are NOT leaked into element IDs or classnames!
        for fname, lbl, val, unit, is_vis in tmpl["fields"]:
            assert f'id="lbl_{fname}"' not in html
            assert f'id="val_{fname}"' not in html
            assert f'class="field-{fname}"' not in html
            # Instead, anonymized hash IDs must be present:
            assert l_hashes[fname] in html
            assert v_hashes[fname] in html


def test_geometry_only_scorer():
    scorer = GeometryOnlyScorer()
    anchor = DOMNode("l", "span", "Total:", "", 3, 5, 50, 100, 40, 20, True, True, [])
    # Candidate horizontally aligned to the right:
    cand_aligned = DOMNode("v1", "span", "€ 150.00", "", 3, 6, 150, 100, 50, 20, True, True, [])
    # Candidate far away vertically:
    cand_far = DOMNode("v2", "span", "Header menu", "", 2, 2, 50, 500, 200, 30, True, True, [])

    score_aligned = scorer.score_pair(anchor, cand_aligned)
    score_far = scorer.score_pair(anchor, cand_far)
    assert score_aligned > score_far


def test_bootstrap_paired_difference():
    # 3 templates
    templates = ["t1", "t2", "t3"]
    # Model A is strictly better than Model B
    res_a = [
        QueryResult("t1", "clean", "f1", True, True, 1, False, 1.0, "v1", "v1", "a", "a"),
        QueryResult("t2", "clean", "f1", True, True, 1, False, 1.0, "v1", "v1", "a", "a"),
        QueryResult("t3", "clean", "f1", True, True, 1, False, 1.0, "v1", "v1", "a", "a"),
    ]
    res_b = [
        QueryResult("t1", "clean", "f1", False, False, 2, False, 1.0, "v2", "v1", "b", "a"),
        QueryResult("t2", "clean", "f1", False, False, 2, False, 1.0, "v2", "v1", "b", "a"),
        QueryResult("t3", "clean", "f1", False, False, 2, False, 1.0, "v2", "v1", "b", "a"),
    ]
    diff, lower, upper = bootstrap_paired_difference(res_a, res_b, templates, n_bootstrap=200, seed=42)
    assert diff == 1.0
    assert lower > 0.0
    assert upper > 0.0
