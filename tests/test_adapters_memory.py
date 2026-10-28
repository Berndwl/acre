"""Tests for ACRE Adapters: Closed-Form Null-Space Memory & Poisoning Gating."""

import numpy as np
import pytest

from src.acre.adapters.memory import (
    CalibrationAnchor,
    ConformalThresholdStatus,
    CorrectionSample,
    GatingDiagnostics,
    GatingRegime,
    MemoryPolicyAction,
    MemoryUpdateReport,
    NullSpaceMemoryAdapter,
    PoisoningGate,
)
from src.acre.core.statuses import EpistemicStatus


def _random_unit_vectors(rng: np.random.Generator, d: int, count: int) -> np.ndarray:
    mat = rng.standard_normal((d, count))
    norms = np.linalg.norm(mat, axis=0, keepdims=True)
    return mat / np.maximum(norms, 1e-12)


def test_rank1_zero_catastrophic_forgetting():
    """Verifies exact 0.00% Catastrophic Forgetting (~10^-16 float64 precision) on N=50 anchors in d=256."""
    rng = np.random.default_rng(42)
    d = 256
    n_cal = 50

    u_cal = _random_unit_vectors(rng, d, n_cal)
    v_cal = _random_unit_vectors(rng, d, n_cal)

    adapter = NullSpaceMemoryAdapter(dimensions=d, gamma=0.0)
    anchors = [
        CalibrationAnchor(
            anchor_id=f"cal_{i}",
            u_vec=u_cal[:, i],
            v_vec=v_cal[:, i],
            target_score=float(u_cal[:, i].T @ v_cal[:, i]),
        )
        for i in range(n_cal)
    ]
    rank = adapter.register_calibration_anchors(anchors)
    assert rank == n_cal

    # Record initial predictions across all calibration anchors AND arbitrary random target vectors
    initial_preds = adapter.predict_batch(u_cal, v_cal)
    random_v_test = _random_unit_vectors(rng, d, n_cal)
    initial_arbitrary_preds = adapter.predict_batch(u_cal, random_v_test)

    # Inject a new legitimate correction (K=1)
    u_new = _random_unit_vectors(rng, d, 1)[:, 0]
    v_target = _random_unit_vectors(rng, d, 1)[:, 0]
    y_target = 0.95

    correction = CorrectionSample(
        correction_id="corr_1",
        u_new=u_new,
        v_target=v_target,
        y_target=y_target,
    )
    report = adapter.update_batch([correction], protect_new_in_basis=True)

    assert report.accepted_count == 1
    assert report.basis_rank_after == n_cal + 1
    assert report.diagnostics[0].regime == GatingRegime.LEGITIMATE_DOMAIN_SHIFT

    # 1. Verify exact interpolation on the new correction (when gamma=0)
    pred_new = adapter.predict(u_new, v_target)
    assert abs(pred_new - y_target) < 1e-14

    # 2. Verify 0.00% Catastrophic Forgetting on all N=50 calibration pairs (< 10^-15)
    updated_preds = adapter.predict_batch(u_cal, v_cal)
    max_diff = float(np.max(np.abs(updated_preds - initial_preds)))
    assert max_diff < 1e-15
    assert report.max_calibration_drift < 1e-15

    # 3. Verify left-nullspace invariance across arbitrary target vectors v'
    updated_arbitrary_preds = adapter.predict_batch(u_cal, random_v_test)
    assert float(np.max(np.abs(updated_arbitrary_preds - initial_arbitrary_preds))) < 1e-15


def test_rank_k_schur_batch_update():
    """Verifies simultaneous K=10 batch update via Schur-Hadamard system without mutual interference."""
    rng = np.random.default_rng(101)
    d = 256
    n_cal = 40
    k_batch = 10

    u_cal = _random_unit_vectors(rng, d, n_cal)
    v_cal = _random_unit_vectors(rng, d, n_cal)

    adapter = NullSpaceMemoryAdapter(dimensions=d, gamma=0.0)
    anchors = [
        CalibrationAnchor(
            anchor_id=f"cal_{i}",
            u_vec=u_cal[:, i],
            v_vec=v_cal[:, i],
            target_score=float(u_cal[:, i].T @ v_cal[:, i]),
        )
        for i in range(n_cal)
    ]
    adapter.register_calibration_anchors(anchors)
    initial_cal_preds = adapter.predict_batch(u_cal, v_cal)

    u_new_batch = _random_unit_vectors(rng, d, k_batch)
    v_target_batch = _random_unit_vectors(rng, d, k_batch)
    y_targets = rng.uniform(0.5, 1.0, size=k_batch)

    corrections = [
        CorrectionSample(
            correction_id=f"batch_{k}",
            u_new=u_new_batch[:, k],
            v_target=v_target_batch[:, k],
            y_target=float(y_targets[k]),
        )
        for k in range(k_batch)
    ]

    report = adapter.update_batch(corrections, protect_new_in_basis=True)

    assert report.accepted_count == k_batch
    assert report.basis_rank_after == n_cal + k_batch

    # All K=10 corrections must be simultaneously satisfied
    batch_preds = adapter.predict_batch(u_new_batch, v_target_batch)
    assert float(np.max(np.abs(batch_preds - y_targets))) < 1e-13

    # And 0% forgetting on the original N=40 calibration anchors
    post_cal_preds = adapter.predict_batch(u_cal, v_cal)
    assert float(np.max(np.abs(post_cal_preds - initial_cal_preds))) < 1e-14


def test_poisoning_and_label_noise_gating():
    """Verifies the 4 diagnostic regimes of PoisoningGate: Domain Shift, Label Noise, Redundant, OOD."""
    rng = np.random.default_rng(77)
    d = 256
    n_cal = 30

    u_cal = _random_unit_vectors(rng, d, n_cal)
    v_cal = _random_unit_vectors(rng, d, n_cal)

    adapter = NullSpaceMemoryAdapter(dimensions=d, gamma=1e-6)
    anchors = [
        CalibrationAnchor(
            anchor_id=f"cal_{i}",
            u_vec=u_cal[:, i],
            v_vec=v_cal[:, i],
            target_score=float(u_cal[:, i].T @ v_cal[:, i]),
        )
        for i in range(n_cal)
    ]
    adapter.register_calibration_anchors(anchors)

    # 1. Label Noise / In-Subspace Poisoning:
    # Take an anchor inside span(U_cal) (nearly collinear) but flip its target score drastically
    u_poison = u_cal[:, 0] + 1e-5 * _random_unit_vectors(rng, d, 1)[:, 0]
    u_poison /= np.linalg.norm(u_poison)
    v_poison = v_cal[:, 0]
    true_score = adapter.predict(u_poison, v_poison)
    poison_sample = CorrectionSample(
        correction_id="poison_1",
        u_new=u_poison,
        v_target=v_poison,
        y_target=true_score + 1.5,  # Malicious label flip inside known subspace
    )

    # 2. Redundant Confirmation:
    # In-subspace vector where the model already predicts accurately
    redundant_sample = CorrectionSample(
        correction_id="redundant_1",
        u_new=u_cal[:, 1],
        v_target=v_cal[:, 1],
        y_target=adapter.predict(u_cal[:, 1], v_cal[:, 1]),
    )

    # 3. Corrupt / OOD Input:
    # Unnormalized / extreme norm vector
    ood_sample = CorrectionSample(
        correction_id="ood_1",
        u_new=u_cal[:, 2] * 10.0,
        v_target=v_cal[:, 2],
        y_target=1.0,
    )

    # 4. Legitimate Domain Shift:
    # Fresh direction outside span(U_cal) with meaningful residual
    u_valid = _random_unit_vectors(rng, d, 1)[:, 0]
    v_valid = _random_unit_vectors(rng, d, 1)[:, 0]
    valid_sample = CorrectionSample(
        correction_id="valid_1",
        u_new=u_valid,
        v_target=v_valid,
        y_target=0.90,
    )

    report = adapter.update_batch([poison_sample, redundant_sample, ood_sample, valid_sample])

    assert report.total_submitted == 4
    assert report.accepted_count == 1
    assert report.quarantined_count == 1
    assert report.skipped_count == 1
    assert report.rejected_ood_count == 1

    diag_map = {d_item.correction_id: d_item for d_item in report.diagnostics}
    assert diag_map["poison_1"].regime == GatingRegime.LABEL_NOISE_POISONING
    assert diag_map["poison_1"].policy_action == MemoryPolicyAction.QUARANTINE_POISON
    assert diag_map["poison_1"].epistemic_status == EpistemicStatus.CONFLICT

    assert diag_map["redundant_1"].regime == GatingRegime.REDUNDANT_CONFIRMATION
    assert diag_map["redundant_1"].policy_action == MemoryPolicyAction.SKIP_NO_OP

    assert diag_map["ood_1"].regime == GatingRegime.CORRUPT_OOD_INPUT
    assert diag_map["ood_1"].policy_action == MemoryPolicyAction.REJECT_OOD

    assert diag_map["valid_1"].regime == GatingRegime.LEGITIMATE_DOMAIN_SHIFT
    assert diag_map["valid_1"].policy_action == MemoryPolicyAction.ACCEPT_UPDATE


def test_decoupled_tikhonov_stability_near_collinearity():
    """Verifies Section 5.2: Decoupled Tikhonov damping bounds ||Delta W||_F while preserving 0% forgetting."""
    rng = np.random.default_rng(2026)
    d = 64
    n_cal = 20

    u_cal = _random_unit_vectors(rng, d, n_cal)
    v_cal = _random_unit_vectors(rng, d, n_cal)

    gamma = 1e-2
    adapter = NullSpaceMemoryAdapter(dimensions=d, gamma=gamma, tau_h=1e-8, tau_cook=1e12)
    anchors = [
        CalibrationAnchor(
            anchor_id=f"cal_{i}",
            u_vec=u_cal[:, i],
            v_vec=v_cal[:, i],
            target_score=float(u_cal[:, i].T @ v_cal[:, i]),
        )
        for i in range(n_cal)
    ]
    adapter.register_calibration_anchors(anchors)

    # Create a vector nearly collinear with u_cal[:, 0] such that ||p||_2 is small
    ortho_dir = _random_unit_vectors(rng, d, 1)[:, 0]
    u_near = 0.995 * u_cal[:, 0] + 0.0998 * ortho_dir
    u_near /= np.linalg.norm(u_near)
    v_near = _random_unit_vectors(rng, d, 1)[:, 0]

    r_err = 1.0 - adapter.predict(u_near, v_near)
    theoretical_max_frob = abs(r_err) / (2.0 * np.sqrt(gamma))

    report = adapter.update_batch(
        [CorrectionSample(correction_id="near_1", u_new=u_near, v_target=v_near, y_target=1.0)]
    )

    assert report.accepted_count == 1
    # Frobenius norm must be strictly bounded by |r_err| / (2 * sqrt(gamma))
    assert report.delta_w_frobenius_norm <= theoretical_max_frob + 1e-9
    # And calibration drift must still be machine-zero despite gamma > 0!
    assert report.max_calibration_drift < 1e-15


def test_conformal_calibration_preservation_and_lipschitz_compensation():
    """Verifies Section 4.2: Exact invariance of lambda_hat on span(U_cal) and Lipschitz bound outside."""
    rng = np.random.default_rng(99)
    d = 128
    n_cal = 25

    u_cal = _random_unit_vectors(rng, d, n_cal)
    v_cal = _random_unit_vectors(rng, d, n_cal)

    adapter = NullSpaceMemoryAdapter(dimensions=d, gamma=1e-6, base_conformal_lambda=0.12)
    anchors = [
        CalibrationAnchor(
            anchor_id=f"cal_{i}",
            u_vec=u_cal[:, i],
            v_vec=v_cal[:, i],
            target_score=float(u_cal[:, i].T @ v_cal[:, i]),
        )
        for i in range(n_cal)
    ]
    adapter.register_calibration_anchors(anchors)

    # Perform an adaptation
    u_new = _random_unit_vectors(rng, d, 1)[:, 0]
    v_new = _random_unit_vectors(rng, d, 1)[:, 0]
    adapter.update_batch([CorrectionSample(correction_id="c1", u_new=u_new, v_target=v_new, y_target=0.85)])

    # 1. Test point inside span(U_cal) -> Exact invariance (0 compensation)
    coeffs = rng.standard_normal(n_cal)
    u_in_subspace = u_cal @ coeffs
    u_in_subspace /= np.linalg.norm(u_in_subspace)

    status_in = adapter.compute_conformal_threshold(u_in_subspace)
    assert status_in.is_exact_invariant is True
    assert status_in.lipschitz_compensation == 0.0
    assert status_in.effective_lambda == pytest.approx(0.12)

    # 2. Test point with tail energy outside span(U_cal) -> Positive Lipschitz compensation
    u_out = _random_unit_vectors(rng, d, 1)[:, 0]
    status_out = adapter.compute_conformal_threshold(u_out)
    assert status_out.is_exact_invariant is False
    assert status_out.lipschitz_compensation > 0.0
    assert status_out.effective_lambda == pytest.approx(0.12 + status_out.lipschitz_compensation)


def test_regime_ii_kronecker_pair_nullspace_when_rank_full():
    """Verifies Section 2.2 Regime II: Kronecker pair-nullspace when N >= d."""
    rng = np.random.default_rng(1234)
    d = 16  # Compact dimension to test full rank r == d regime
    n_cal = 20  # N > d

    u_cal = _random_unit_vectors(rng, d, n_cal)
    v_cal = _random_unit_vectors(rng, d, n_cal)

    adapter = NullSpaceMemoryAdapter(dimensions=d, gamma=0.0)
    anchors = [
        CalibrationAnchor(
            anchor_id=f"cal_{i}",
            u_vec=u_cal[:, i],
            v_vec=v_cal[:, i],
            target_score=float(u_cal[:, i].T @ v_cal[:, i]),
        )
        for i in range(n_cal)
    ]
    rank = adapter.register_calibration_anchors(anchors)
    assert rank == d  # Full left-subspace rank reached

    initial_pair_preds = adapter.predict_batch(u_cal, v_cal)

    # Submit a new correction pair; Regime I would be blocked since r == d, so Regime II activates
    u_new = _random_unit_vectors(rng, d, 1)[:, 0]
    v_new = _random_unit_vectors(rng, d, 1)[:, 0]
    report = adapter.update_batch(
        [CorrectionSample(correction_id="kronecker_1", u_new=u_new, v_target=v_new, y_target=0.99)],
        allow_kronecker_regime=True,
    )

    assert report.projection_mode == "REGIME_II_KRONECKER_PAIR_NULLSPACE"
    assert report.accepted_count == 1
    assert abs(adapter.predict(u_new, v_new) - 0.99) < 1e-12

    # Pairwise calibration predictions u_i^T W v_i remain invariant
    post_pair_preds = adapter.predict_batch(u_cal, v_cal)
    assert float(np.max(np.abs(post_pair_preds - initial_pair_preds))) < 1e-7


def test_visual_extractor_with_nullspace_memory_adaptation():
    """Verifies end-to-end integration of NullSpaceMemoryAdapter inside VisualSchemaExtractor."""
    from src.acre.adapters.visual import (
        BoundingBox,
        TargetFieldContract,
        UniversalPrimitiveType,
        VisualElement,
        VisualPolicyAction,
        VisualSchemaExtractor,
    )

    schema = [
        TargetFieldContract(
            field_name="servicekosten",
            primitive_type=UniversalPrimitiveType.CURRENCY,
            instruction_prompt="Vind de maandelijkse VvE of servicekosten bijdrage",
            label_hints=["servicekosten", "vve"],
            execute_threshold=0.60,
        ),
        TargetFieldContract(
            field_name="vraagprijs",
            primitive_type=UniversalPrimitiveType.CURRENCY,
            instruction_prompt="Vind de totale koopprijs van de woning",
            label_hints=["vraagprijs", "koopprijs"],
            execute_threshold=0.60,
        ),
    ]

    elements = [
        VisualElement("e1", "span", "€ 450.000 k.k.", BoundingBox(100, 100, 120, 20)),
        VisualElement("e2", "span", "€ 185,- per maand", BoundingBox(100, 140, 120, 20)),
    ]

    memory = NullSpaceMemoryAdapter(dimensions=256, gamma=1e-6)
    extractor = VisualSchemaExtractor(use_spatial=False, use_embeddings=True, memory_adapter=memory)
    extractor.embedding_engine._use_fallback = True  # Use fast deterministic encoder in unit test

    # Teach the extractor via closed-form null-space correction that "€ 450.000 k.k." is vraagprijs
    # and "€ 185,- per maand" is servicekosten
    r1 = extractor.adapt_from_correction(
        instruction_prompt=schema[1].instruction_prompt,
        correct_element_text="€ 450.000 k.k.",
        correction_id="corr_vraagprijs",
        target_score=1.0,
        negative_element_texts=["€ 185,- per maand"],
    )
    r2 = extractor.adapt_from_correction(
        instruction_prompt=schema[0].instruction_prompt,
        correct_element_text="€ 185,- per maand",
        correction_id="corr_servicekosten",
        target_score=1.0,
        negative_element_texts=["€ 450.000 k.k."],
    )

    assert r1.accepted_count == 2
    assert r2.accepted_count == 2
    assert r2.max_calibration_drift < 1e-15

    report = extractor.extract(elements, schema=schema)
    assert "450.000" in report.fields["vraagprijs"].value
    assert "185" in report.fields["servicekosten"].value
    assert report.fields["vraagprijs"].policy_action == VisualPolicyAction.EXECUTE
    assert report.fields["servicekosten"].policy_action == VisualPolicyAction.EXECUTE

