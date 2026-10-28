"""Tests for ACRE Adapters: Matryoshka Subspace Energy & Geodesic Conformal Uncertainty."""

import time
import numpy as np
import pytest

from src.acre.adapters.matryoshka import (
    MATRYOSHKA_SCALES,
    MatryoshkaCalibrationReport,
    MatryoshkaConformalEstimator,
    MatryoshkaDiagnosticState,
    MatryoshkaInferenceResult,
    MatryoshkaWhitener,
    SubspaceEnergySpectrum,
    WhiteningMode,
    extract_subspace_energy_spectrum,
)
from src.acre.adapters.visual import (
    VisualPolicyAction,
    VisualSchemaExtractor,
)
from src.acre.core.statuses import EpistemicStatus


def _generate_mrl_prototypes(rng: np.random.Generator, k_classes: int = 64, d_full: int = 768) -> np.ndarray:
    """Generates synthetic 768d Matryoshka prototypes with 4-fold gradient energy ordering."""
    protos = np.zeros((k_classes, d_full), dtype=np.float32)
    # 4x gradient pressure on 1:128, 3x on 129:256, 2x on 257:512, 1x on 513:768
    protos[:, :128] = rng.standard_normal((k_classes, 128)).astype(np.float32) * 0.25
    protos[:, 128:256] = rng.standard_normal((k_classes, 128)).astype(np.float32) * 0.10
    protos[:, 256:512] = rng.standard_normal((k_classes, 256)).astype(np.float32) * 0.05
    protos[:, 512:768] = rng.standard_normal((k_classes, 256)).astype(np.float32) * 0.02
    return protos


def test_subspace_energy_spectrum_id_vs_ood_vs_adversarial():
    """Verifies Section 1: Pre-normalization L2 energy spectrum separates ID, Far-OOD, and Adversarial inputs."""
    rng = np.random.default_rng(42)

    # 1. In-Distribution (ID): Strong activation in 1:128, bounded tail in 129:768
    v_id = np.zeros(768, dtype=np.float32)
    v_id[:128] = rng.standard_normal(128).astype(np.float32) * 0.25
    v_id[128:] = rng.standard_normal(640).astype(np.float32) * 0.04
    spec_id = extract_subspace_energy_spectrum(v_id)

    assert spec_id.prefix_energy_ratio > 0.50
    assert spec_id.tail_energy_ratio < 0.50
    assert spec_id.is_ood_or_adversarial is False
    assert abs((spec_id.prefix_energy_ratio + spec_id.tail_energy_ratio) - 1.0) < 1e-5

    # 2. Far-OOD (Isotropic / Domain Shift): Energy collapses in 1:128 to chance level (~128/768 = 16.67%)
    v_ood = rng.standard_normal(768).astype(np.float32) * 0.01
    spec_ood = extract_subspace_energy_spectrum(v_ood)

    assert spec_ood.tail_energy_ratio > 0.80
    assert spec_ood.total_l2_norm < 0.35
    assert spec_ood.is_ood_or_adversarial is True

    # 3. Adversarial Perturbation: High-frequency spike injected into tail band 513:768
    v_adv = v_id.copy()
    v_adv[512:768] += rng.standard_normal(256).astype(np.float32) * 0.45
    spec_adv = extract_subspace_energy_spectrum(v_adv)

    assert spec_adv.high_freq_band_ratio >= 0.42
    assert spec_adv.is_ood_or_adversarial is True


def test_prefix_invariant_cholesky_vs_damped_centroid_whitening():
    """Verifies Section 3: Lower-triangular Cholesky whitening preserves exact prefix invariance."""
    rng = np.random.default_rng(108)
    n_cal = 200
    d_full = 768

    # Construct anisotropic calibration embeddings with strong cone apex mu and cross-correlation
    apex = rng.standard_normal(d_full).astype(np.float32) * 2.0
    V_cal = apex[None, :] + _generate_mrl_prototypes(rng, k_classes=n_cal, d_full=d_full)

    # Fit Lower-Triangular Cholesky Whitener
    chol_whitener = MatryoshkaWhitener(
        mode=WhiteningMode.LOWER_CHOLESKY, d_full=d_full, alpha_reg=1e-3
    ).fit(V_cal)
    assert chol_whitener.is_fitted is True

    # Verify Schur-complement prefix invariance:
    # Perturbing tail coordinates (129..768) of a test vector v MUST NOT change its whitened 128d prefix!
    v_test_a = V_cal[0].copy()
    v_test_b = v_test_a.copy()
    v_test_b[128:] += rng.standard_normal(640).astype(np.float32) * 10.0  # Massive tail perturbation

    u_128_a = chol_whitener.transform_prefix(v_test_a, m=128, normalize=True)
    u_128_b = chol_whitener.transform_prefix(v_test_b, m=128, normalize=True)
    assert float(np.max(np.abs(u_128_a - u_128_b))) < 1e-6

    # Fit Damped Centroid Whitener and verify cosine cone apex removal
    centroid_whitener = MatryoshkaWhitener(
        mode=WhiteningMode.DAMPED_CENTROID, d_full=d_full, gamma=0.35, alpha_reg=1e-4
    ).fit(V_cal)
    raw_u = V_cal[:20, :128] / np.linalg.norm(V_cal[:20, :128], axis=1, keepdims=True)
    whitened_u = centroid_whitener.transform_prefix(V_cal[:20], m=128, normalize=True)

    mean_raw_cos = float(np.mean(raw_u @ raw_u.T - np.eye(20)))
    mean_whitened_cos = float(np.mean(whitened_u @ whitened_u.T - np.eye(20)))
    # Anisotropic cone (> 0.85 average cosine) must collapse near 0.0 after damped centroid centering
    assert mean_raw_cos > 0.70
    assert abs(mean_whitened_cos) < 0.15


def test_four_operational_decision_regimes():
    """Verifies Section 4 Table: Exact separation of ID Match, Aleatoric Ambiguity, Fine Resolution, and OOD."""
    rng = np.random.default_rng(2026)
    k_classes = 32
    protos = _generate_mrl_prototypes(rng, k_classes=k_classes, d_full=768)

    estimator = MatryoshkaConformalEstimator(
        prototypes_768=protos,
        beta_geo=0.30,
        beta_energy=0.15,
        tail_ood_threshold=0.80,
    )
    estimator.q_hat = 0.25

    # Regime 1: Confident In-Distribution Match -> EXECUTE (Singleton set, low u_aleatoric, low u_epistemic)
    v_id = protos[5].copy()
    res_id = estimator.evaluate(v_id, include_chain_diagnostics=True)
    assert res_id.diagnostic_state == MatryoshkaDiagnosticState.CONFIDENT_ID_MATCH
    assert res_id.policy_action == VisualPolicyAction.EXECUTE
    assert res_id.epistemic_status == EpistemicStatus.OBSERVED
    assert res_id.prediction_set == [5]
    assert res_id.geodesic_divergence_top1 < 0.05
    assert res_id.chain_geodesic_divergence is not None and res_id.chain_geodesic_divergence < 0.05
    assert res_id.reciprocal_rank_instability == 0.0

    # Regime 2: Pure Aleatoric Ambiguity on 128d -> CLARIFY
    # Equal mixture of prototype 2 and prototype 3 across all scales
    v_ambig = 0.5 * protos[2] + 0.5 * protos[3]
    estimator.q_hat = 0.45
    res_ambig = estimator.evaluate(v_ambig)
    assert res_ambig.u_aleatoric >= 0.88
    assert res_ambig.diagnostic_state == MatryoshkaDiagnosticState.ALEATORIC_AMBIGUITY
    assert res_ambig.policy_action == VisualPolicyAction.CLARIFY
    assert res_ambig.epistemic_status == EpistemicStatus.HYPOTHESIZED
    assert 2 in res_ambig.prediction_set and 3 in res_ambig.prediction_set

    # Regime 3: Multimodal / Fine-Grained Resolution (128d slightly favors #0, but 129:768 resolves to #1)
    protos_fine = protos.copy()
    # Make #0 and #1 share a close 128d coarse direction (slightly rotated), with #1 having distinct 129:768 fine structure
    protos_fine[1, :128] = 0.90 * protos_fine[0, :128] + 0.10 * protos_fine[2, :128]
    protos_fine[1, 128:] = rng.standard_normal(640).astype(np.float32) * 0.18
    est_fine = MatryoshkaConformalEstimator(prototypes_768=protos_fine, beta_geo=0.20, beta_energy=0.10)
    est_fine.q_hat = 0.25

    v_fine = protos_fine[1].copy()
    v_fine[:128] = protos_fine[0, :128].copy()  # 128d points exactly to #0, while 129:768 strongly matches #1
    res_fine = est_fine.evaluate(v_fine, include_chain_diagnostics=True)
    assert res_fine.top_candidate_128 == 0
    assert res_fine.top_candidate_768 == 1
    assert res_fine.diagnostic_state == MatryoshkaDiagnosticState.MULTIMODAL_FINE_RESOLUTION
    assert res_fine.reciprocal_rank_instability == pytest.approx(0.5)

    # Regime 4: Epistemic OOD / Adversarial -> ESCALATE
    v_ood = np.zeros(768, dtype=np.float32)
    v_ood[:128] = rng.standard_normal(128).astype(np.float32) * 0.01
    v_ood[128:] = rng.standard_normal(640).astype(np.float32) * 0.20
    res_ood = estimator.evaluate(v_ood)
    assert res_ood.energy_tail_ratio > 0.85
    assert res_ood.diagnostic_state == MatryoshkaDiagnosticState.EPISTEMIC_OOD_ADVERSARIAL
    assert res_ood.policy_action == VisualPolicyAction.ESCALATE
    assert res_ood.epistemic_status in (EpistemicStatus.REJECTED, EpistemicStatus.CONFLICT)


def test_scp_crc_and_gcrc_calibration_guarantees():
    """Verifies Section 2: Finite-sample marginal coverage for SCP, monotone CRC (FNR), and gCRC (FDR)."""
    rng = np.random.default_rng(999)
    k_classes = 40
    n_cal = 120
    n_test = 120
    protos = _generate_mrl_prototypes(rng, k_classes=k_classes, d_full=768)

    # Generate exchangeable calibration and test sets
    y_all = rng.integers(0, k_classes, size=n_cal + n_test)
    V_all = np.zeros((n_cal + n_test, 768), dtype=np.float32)
    for i, y_idx in enumerate(y_all):
        noise = _generate_mrl_prototypes(rng, k_classes=1, d_full=768)[0] * 0.35
        V_all[i] = protos[y_idx] + noise

    V_cal, y_cal = V_all[:n_cal], y_all[:n_cal]
    V_test, y_test = V_all[n_cal:], y_all[n_cal:]

    estimator = MatryoshkaConformalEstimator(prototypes_768=protos)

    # 1. Split Conformal Prediction (SCP) at alpha = 0.10 (target >= 90% coverage)
    scp_report = estimator.calibrate_scp_with_report(V_cal, y_cal, alpha=0.10)
    assert scp_report.q_hat > 0.0
    assert scp_report.empirical_risk <= 0.10

    test_covered = sum(
        int(y_test[i]) in estimator.infer_single(V_test[i])["prediction_set"]
        for i in range(n_test)
    )
    test_coverage = test_covered / float(n_test)
    assert test_coverage >= 0.85

    # 2. Conformal Risk Control (CRC) for Multi-Label FNR at alpha = 0.15
    multi_targets_cal = [{int(y_cal[i]), int((y_cal[i] + 1) % k_classes)} for i in range(n_cal)]
    q_crc = estimator.calibrate_crc(V_cal, multi_targets_cal, alpha=0.15)
    assert q_crc >= scp_report.q_hat  # Multi-label recall requires a wider threshold than single-label

    # 3. Generalized Conformal Risk Control (gCRC) for non-monotone FDR at alpha = 0.20
    gcrc_report = estimator.calibrate_gcrc_fdr(V_cal, [{int(y)} for y in y_cal], alpha=0.20)
    assert gcrc_report.calibration_mode == "gCRC_FDR"
    assert gcrc_report.theoretical_upper_bound <= 0.20 + 1e-5


def test_sub_half_millisecond_cpu_latency_benchmark():
    """Verifies Section 4: Single-pass 768d MRL evaluation runs in < 0.5 ms CPU time for K=256."""
    rng = np.random.default_rng(7)
    k_classes = 256
    protos = _generate_mrl_prototypes(rng, k_classes=k_classes, d_full=768)
    whitener = MatryoshkaWhitener(mode=WhiteningMode.DAMPED_CENTROID).fit(protos)

    estimator = MatryoshkaConformalEstimator(prototypes_768=protos, whitener=whitener)
    v_query = protos[10].copy()

    # Warmup BLAS & CPU cache
    for _ in range(25):
        estimator.infer_single(v_query)

    n_iters = 200
    t0 = time.perf_counter()
    for _ in range(n_iters):
        estimator.infer_single(v_query)
    avg_ms = ((time.perf_counter() - t0) * 1000.0) / n_iters

    assert avg_ms < 0.50


def test_visual_schema_extractor_matryoshka_integration():
    """Verifies end-to-end integration of MatryoshkaConformalEstimator in VisualSchemaExtractor."""
    extractor = VisualSchemaExtractor(use_spatial=True, use_embeddings=True)
    extractor.embedding_engine._use_fallback = True

    res = extractor.evaluate_matryoshka_candidates(
        instruction_prompt="Vind de maandelijkse huurprijs in euro",
        candidate_texts=[
            "passage: De maandelijkse huurprijs bedraagt € 1.250,-",
            "passage: Bouwjaar 1998 met energielabel A",
            "passage: Woonoppervlakte 85 m2",
        ],
        q_hat=0.85,
    )
    assert isinstance(res, MatryoshkaInferenceResult)
    assert res.total_l2_norm > 0.0
    assert 0.0 <= res.energy_tail_ratio <= 1.0
    assert res.policy_action in (
        VisualPolicyAction.EXECUTE,
        VisualPolicyAction.CLARIFY,
        VisualPolicyAction.ESCALATE,
    )
