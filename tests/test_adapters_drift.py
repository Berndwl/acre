"""Tests for ACRE Adapters: Drift - Martingale-Driven Adaptive Conformal Risk Control."""

import math
import time
import numpy as np
import pytest

from src.acre.adapters.drift import (
    AdaptiveConformalPIDController,
    AuditFeedback,
    ConformalPIDState,
    ConformalTestMartingale,
    DriftDiagnosticState,
    DriftInferenceResult,
    DriftMetrics,
    UnsupervisedDriftEstimator,
)
from src.acre.adapters.visual.contracts import VisualPolicyAction
from src.acre.core.statuses import EpistemicStatus


def _generate_synthetic_embeddings(
    rng: np.random.Generator, n_samples: int = 100, d: int = 256, shift: float = 0.0
) -> np.ndarray:
    """Generates synthetic 256d L2-normalized embeddings in a representation cone on S^{255}."""
    # Representative cone center
    apex = np.ones(d, dtype=np.float32) / math.sqrt(d)
    if shift != 0.0:
        # Shift direction away from apex
        shift_dir = -apex if shift < 0 else np.roll(apex, shift=int(shift * 10)) * -1.0
        center = apex + float(shift) * shift_dir
        center = center / np.linalg.norm(center)
    else:
        center = apex

    noise = rng.normal(loc=0.0, scale=0.10, size=(n_samples, d)).astype(np.float32)
    vecs = center[None, :] + noise
    norms = np.linalg.norm(vecs, axis=1, keepdims=True)
    return vecs / np.maximum(norms, 1e-9)


def test_unsupervised_drift_mahalanobis_and_rff_mmd():
    """Verifies Section 2: Diagonal Mahalanobis and 64d RFF-MMD separate ID from Shifted vectors."""
    rng = np.random.default_rng(42)
    d = 256
    cal_data = _generate_synthetic_embeddings(rng, n_samples=200, d=d, shift=0.0)

    estimator = UnsupervisedDriftEstimator(dim_embed=d, dim_rff=64, seed=42)
    estimator.fit_reference(cal_data)
    assert estimator.is_initialized is True

    # 1. In-Distribution (ID) sample: low excursion, small MMD
    id_vec = _generate_synthetic_embeddings(rng, n_samples=1, d=d, shift=0.0)[0]
    d_mahal, delta_mahal, d_mmd, raw_drift, u_drift = estimator.compute_drift(id_vec)

    assert delta_mahal < 0.35
    assert d_mmd < 0.25
    assert u_drift < 0.30

    # 2. Shifted / Out-of-Distribution sample (e.g. shift=1.5)
    shifted_vec = _generate_synthetic_embeddings(rng, n_samples=1, d=d, shift=1.5)[0]
    (
        d_mahal_shift,
        delta_mahal_shift,
        d_mmd_shift,
        raw_drift_shift,
        u_drift_shift,
    ) = estimator.compute_drift(shifted_vec)

    assert d_mahal_shift > d_mahal
    assert raw_drift_shift > raw_drift
    assert u_drift_shift > u_drift


def test_conformal_test_martingale_ville_alarm():
    """Verifies Section 1.3: Ville's inequality alarm triggers under abrupt distribution shift."""
    rng = np.random.default_rng(101)
    delta_x = 0.01  # Alarm at log S >= log(100) ~ 4.605
    alarm_threshold = math.log(1.0 / delta_x)

    # Reference histogram over normal in-distribution drift scores [0.0 .. 0.5]
    q_hist = np.linspace(0.05, 0.45, 100)
    ctm = ConformalTestMartingale(q_hist=q_hist, delta_x=delta_x, jump_probability=0.01)

    # Under H0 (in-distribution scores ~ 0.20): Martingale capital stays bounded
    for _ in range(50):
        score_id = float(rng.normal(0.20, 0.05))
        p_val, log_s, is_alarm = ctm.update(score_id, rng=rng)
        assert is_alarm is False
        assert log_s < alarm_threshold

    # Under abrupt shift (extreme scores > 1.0): p-values drop -> capital grows exponentially
    alarm_triggered = False
    for step in range(30):
        score_shift = 1.80  # Abrupt shift
        p_val, log_s, is_alarm = ctm.update(score_shift, rng=rng)
        if is_alarm:
            alarm_triggered = True
            break

    assert alarm_triggered is True
    assert ctm.log_s >= alarm_threshold

    # Test reset
    ctm.reset()
    assert ctm.log_s == 0.0
    assert ctm.total_steps == 0


def test_conformal_pid_tangent_integrator_and_drift_scorecasting():
    """Verifies Section 1.2 & 2.3: Conformal PID adapts thresholds to feedback and prospective drift."""
    rng = np.random.default_rng(202)
    cal_embeddings = _generate_synthetic_embeddings(rng, n_samples=150, d=256)

    controller = AdaptiveConformalPIDController(alpha_target=0.05, seed=202)
    controller.calibrate(cal_embeddings, initial_lambda_1=0.80)

    # Initial state
    assert controller.lambda_1_p == 0.80
    assert controller.lambda_clar_p >= 0.80

    # 1. Prospective drift: an input with high covariate drift raises lambda_1 before feedback arrives
    v_clean = cal_embeddings[0]
    res_clean = controller.evaluate(
        v_clean, primary_prediction="A", primary_confidence=0.82
    )

    v_drift = _generate_synthetic_embeddings(rng, n_samples=1, d=256, shift=1.8)[0]
    res_drift = controller.evaluate(
        v_drift, primary_prediction="A", primary_confidence=0.82
    )

    assert res_drift.drift_metrics.u_drift > res_clean.drift_metrics.u_drift
    assert res_drift.pid_state.lambda_1 > res_clean.pid_state.lambda_1
    assert res_drift.pid_state.lambda_1_clar >= res_drift.pid_state.lambda_1

    # 2. Delayed Audit Feedback: Reporting consecutive errors increases error integral and raises threshold
    for i in range(5):
        feedback = AuditFeedback(
            document_id=f"doc_err_{i}",
            action_taken=VisualPolicyAction.EXECUTE,
            predicted_label="A",
            ground_truth_label="B",  # Error!
            audit_propensity=0.50,
        )
        controller.apply_delayed_feedback(feedback)

    assert controller.e_1 > 0.0
    assert controller.lambda_1_p > 0.80


def test_e_gated_intervention_locks_execute_during_template_shift():
    """Verifies Section 2.3 & 3: Ville alarm triggers E-Gated intervention and prevents reference poisoning."""
    rng = np.random.default_rng(303)
    cal_embeddings = _generate_synthetic_embeddings(rng, n_samples=100, d=256)

    controller = AdaptiveConformalPIDController(alpha_target=0.05, delta_x=0.01, seed=303)
    controller.calibrate(cal_embeddings, initial_lambda_1=0.80)

    initial_mu = controller.drift_estimator.mu.copy()

    # Feed repeated extreme vectors to trigger the CTM changepoint alarm
    alarm_seen = False
    for step in range(25):
        extreme_vec = _generate_synthetic_embeddings(rng, n_samples=1, d=256, shift=3.0)[0]
        # Even with high primary confidence (0.98), E-gated intervention must prevent direct EXECUTE
        res = controller.evaluate(
            extreme_vec,
            primary_prediction="INV_123",
            primary_confidence=0.98,
            document_id=f"shift_{step}",
        )
        if res.drift_metrics.martingale_alarm:
            alarm_seen = True
            assert res.pid_state.is_clamped_on_alarm is True
            assert res.pid_state.lambda_1 == 1.0
            # Direct EXECUTE MUST NOT be permitted when alarm is triggered
            assert res.policy_action != VisualPolicyAction.EXECUTE
            break

    assert alarm_seen is True

    # Poisoning Guard: While alarm is active, reference mu must remain uncorrupted by extreme vectors
    drift_in_mu = float(np.linalg.norm(controller.drift_estimator.mu - initial_mu))
    assert drift_in_mu < 0.05


def test_tripartite_routing_and_secondary_clarification():
    """Verifies Section 3.2: Tripartite routing and secondary cross-consistency resolution."""
    rng = np.random.default_rng(404)
    cal_embeddings = _generate_synthetic_embeddings(rng, n_samples=100, d=256)

    controller = AdaptiveConformalPIDController(
        alpha_target=0.05, cost_clarify=1.0, cost_escalate=5.0, seed=404
    )
    controller.calibrate(cal_embeddings, initial_lambda_1=0.85, initial_lambda_2=0.50)

    vec = cal_embeddings[10]

    # 1. High confidence: primary_conf (0.95) >= lambda_1 (0.85) -> EXECUTE
    res_high = controller.evaluate(
        vec, primary_prediction="EUR 100", primary_confidence=0.95
    )
    assert res_high.policy_action == VisualPolicyAction.EXECUTE
    assert res_high.epistemic_status == EpistemicStatus.EMPIRICALLY_SUPPORTED
    assert res_high.accepted_prediction == "EUR 100"

    # 2. Review interval [lambda_2, lambda_1): primary_conf = 0.70
    # No secondary verification provided yet -> Action is CLARIFY
    res_ambiguous = controller.evaluate(
        vec, primary_prediction="EUR 100", primary_confidence=0.70
    )
    assert res_ambiguous.policy_action == VisualPolicyAction.CLARIFY
    assert res_ambiguous.epistemic_status == EpistemicStatus.UNRESOLVED
    assert res_ambiguous.accepted_prediction is None

    # 3. Review interval with consistent secondary verification (conf = 0.96) -> Resolves to EXECUTE
    res_resolved = controller.evaluate(
        vec,
        primary_prediction="EUR 100",
        primary_confidence=0.70,
        secondary_prediction="EUR 100",
        secondary_confidence=0.96,
        cross_consistency_fn=lambda p, s: p == s,
    )
    assert res_resolved.policy_action == VisualPolicyAction.EXECUTE
    assert res_resolved.epistemic_status == EpistemicStatus.CAUSALLY_SUPPORTED
    assert res_resolved.accepted_prediction == "EUR 100"

    # 4. Review interval with contradicting secondary verification -> ESCALATE to human
    res_conflict = controller.evaluate(
        vec,
        primary_prediction="EUR 100",
        primary_confidence=0.70,
        secondary_prediction="EUR 250",
        secondary_confidence=0.96,
        cross_consistency_fn=lambda p, s: p == s,
    )
    assert res_conflict.policy_action == VisualPolicyAction.ESCALATE
    assert res_conflict.epistemic_status == EpistemicStatus.CONFLICT

    # 5. Low confidence: primary_conf (0.30) < lambda_2 (0.50) -> Direct ESCALATE
    res_low = controller.evaluate(
        vec, primary_prediction="EUR 100", primary_confidence=0.30
    )
    assert res_low.policy_action == VisualPolicyAction.ESCALATE
    assert res_low.epistemic_status == EpistemicStatus.REJECTED


def test_sub_200_microsecond_latency_benchmark():
    """Verifies Section 4.3: Closed-loop online update executes in < 0.2 ms (< 200 microseconds)."""
    rng = np.random.default_rng(505)
    cal_embeddings = _generate_synthetic_embeddings(rng, n_samples=100, d=256)

    controller = AdaptiveConformalPIDController(seed=505)
    controller.calibrate(cal_embeddings)

    test_vectors = _generate_synthetic_embeddings(rng, n_samples=300, d=256)

    # Warm-up JIT / cache
    for i in range(10):
        controller.evaluate(test_vectors[i], "VAL", 0.88)

    # Benchmark 250 consecutive closed-loop document evaluations
    n_benchmark = 250
    t0 = time.perf_counter()
    for i in range(n_benchmark):
        controller.evaluate(test_vectors[i], "VAL", 0.88, document_id=f"bench_{i}")
    total_time_s = time.perf_counter() - t0

    avg_us_per_doc = (total_time_s / n_benchmark) * 1_000_000.0
    avg_ms_per_doc = (total_time_s / n_benchmark) * 1_000.0

    print(f"\n[BENCHMARK] Closed-loop latency: {avg_us_per_doc:.2f} us ({avg_ms_per_doc:.4f} ms) per doc")
    # Must be strictly under 0.2 ms (200 microseconds)
    assert avg_ms_per_doc < 0.20
    assert avg_us_per_doc < 200.0
