"""Unit and validation tests for Track 2: t23_spectral_layout."""

from __future__ import annotations

from pathlib import Path
import sys

import numpy as np

TRACK_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = TRACK_DIR.parent.parent.parent
if str(TRACK_DIR) not in sys.path:
    sys.path.insert(0, str(TRACK_DIR))
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from run import (
    evaluate_bessel_chebyshev_precision_experiment,
    evaluate_graph_topologies_experiment,
    evaluate_invoice_table_permutation_benchmark,
    evaluate_latency_and_dom_mutation_experiment,
)


def test_exp1_toussaint_graph_hierarchy():
    res = evaluate_graph_topologies_experiment()
    gg = res["topologies"]["box_gabriel_gg"]
    dt = res["topologies"]["delaunay_dt"]
    knn = res["topologies"]["knn_k5"]

    assert gg["orthogonal_recall"] == 1.0
    assert gg["diagonal_2x2_leak_count"] == 0
    assert dt["diagonal_2x2_leak_count"] > 0
    assert knn["horizontal_row_recall"] < 0.5


def test_exp2_bessel_chebyshev_precision():
    res = evaluate_bessel_chebyshev_precision_experiment()
    k3 = res["orders"]["K=3"]
    assert k3["uniform_sup_error_on_0_2"] < 0.003
    assert k3["relative_precision_pct"] > 99.7
    assert k3["mean_cosine_similarity_to_exact"] > 0.9999


def test_exp3_invoice_table_permutation():
    res = evaluate_invoice_table_permutation_benchmark()
    inv = res["canonical_invoice_5node"]
    mt = res["multi_table_benchmark_n40"]

    assert inv["snr_improvement_factor"] > 10.0
    assert mt["anisotropic_bessel_chebyshev_accuracy"] == 1.0
    assert mt["permutation_equivariance_rate"] == 1.0
    assert mt["anisotropic_bessel_chebyshev_accuracy"] > mt["isotropic_diffusion_accuracy"]


def test_exp4_latency_and_dom_invariance():
    res = evaluate_latency_and_dom_mutation_experiment()
    assert res["chebyshev_diffusion_phase_ms"]["min_ms"] < 2.0
    assert res["dom_mutation_reading_order_invariance"]["invariance_rate"] == 1.0
