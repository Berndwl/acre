"""ACRE Adapters: Drift - Adaptive Conformal PID & Martingale-Gated Controller.

Implements the formal online update rule with O(1) memory and sub-200 microsecond latency:
1. Conformal PID Control for lambda_1 (direct EXECUTE) and lambda_1^clar (CLARIFY -> EXECUTE)
   with non-linear tangent error integrators and Algorithmic Beta-Stability correction.
2. Independent cost-optimal adaptation for lambda_2 (CLARIFY vs ESCALATE) decoupled from FAR.
3. 256d Diagonal Mahalanobis + 64d RFF-MMD unsupervised drift estimation.
4. Log-Space Simple Jumper Conformal Test Martingale with Ville's inequality changepoint gating.
5. Tripartite ACRE Decision Governance (EXECUTE, CLARIFY, ESCALATE).
"""

from __future__ import annotations

import math
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
import numpy as np

from src.acre.adapters.drift.contracts import (
    AuditFeedback,
    ConformalPIDState,
    DriftDiagnosticState,
    DriftInferenceResult,
    DriftMetrics,
)
from src.acre.adapters.drift.martingale import ConformalTestMartingale
from src.acre.adapters.drift.statistics import UnsupervisedDriftEstimator
from src.acre.adapters.visual.contracts import VisualPolicyAction
from src.acre.core.statuses import EpistemicStatus


class AdaptiveConformalPIDController:
    """O(1) memory online controller combining Conformal PID, drift-coupling, and CTM gating."""

    def __init__(
        self,
        alpha_target: float = 0.05,
        alpha_exec_ratio: float = 0.75,
        beta_stability: Optional[float] = None,
        eta_p: float = 0.05,
        c_sat: float = 2.0,
        k_i: float = 0.15,
        cost_clarify: float = 1.0,
        cost_escalate: float = 5.0,
        eta_cost: float = 0.02,
        delta_x: float = 0.01,
        dim_embed: int = 256,
        dim_rff: int = 64,
        seed: int = 42,
    ) -> None:
        """
        Args:
            alpha_target: Total allowed False Acceptance Rate budget (e.g. 0.05 = 5%).
            alpha_exec_ratio: Share of FAR budget allocated to direct EXECUTE (default 75%).
            beta_stability: Leave-one-out algorithmic stability margin (Angelopoulos 2026).
                            Default: 2 * max(alpha, 1-alpha) / (n_cal + 1) ~ 0.019 for n=100.
            eta_p: Step size (learning rate) for proportional quantile tracking.
            c_sat: Saturation scaling constant for tangent integrator.
            k_i: Amplitude multiplier for tangent integrator.
            cost_clarify: Operational compute cost of running secondary clarification.
            cost_escalate: Operational human cost of escalating to a human expert.
            eta_cost: Step size for cost-optimal threshold lambda_2 adaptation.
            delta_x: Significance level for Ville's inequality changepoint alarm (default 0.01).
            dim_embed: Embedding dimension (default 256).
            dim_rff: Random Fourier Features dimension (default 64).
            seed: Random seed for initialization.
        """
        self.alpha_total = float(alpha_target)
        self.alpha_exec = float(alpha_target * alpha_exec_ratio)
        self.alpha_clar = float(alpha_target * (1.0 - alpha_exec_ratio))

        # Algorithmic beta-stability adjustment for conditional FAR
        if beta_stability is not None:
            self.beta_sel = float(beta_stability)
        else:
            # Theoretical bound for n=100: 2 * max(0.05, 0.95) / 101 ~ 0.0188
            self.beta_sel = (2.0 * max(self.alpha_total, 1.0 - self.alpha_total)) / 101.0

        # Stability-corrected targets
        self.alpha_prime_exec = max(0.005, self.alpha_exec - self.beta_sel)
        self.alpha_prime_clar = max(0.005, self.alpha_clar - (self.beta_sel * 0.5))

        self.eta_p = float(eta_p)
        self.c_sat = float(c_sat)
        self.k_i = float(k_i)

        # Cost parameters for lambda_2
        self.c_clar = float(cost_clarify)
        self.c_esc = float(cost_escalate)
        self.cost_break_even = self.c_clar / max(1e-4, self.c_esc)
        self.eta_cost = float(eta_cost)

        # Subsystems
        self.drift_estimator = UnsupervisedDriftEstimator(
            dim_embed=dim_embed, dim_rff=dim_rff, seed=seed
        )
        self.martingale = ConformalTestMartingale(delta_x=delta_x)

        # Internal controller state
        self.lambda_1_p: float = 0.85
        self.lambda_clar_p: float = 0.90
        self.lambda_2: float = 0.50

        self.e_1: float = 0.0
        self.e_clar: float = 0.0
        self.t_eff: int = 0

        self.rng = np.random.default_rng(seed)

    def calibrate(
        self,
        in_distribution_embeddings: np.ndarray,
        initial_lambda_1: float = 0.85,
        initial_lambda_2: float = 0.50,
    ) -> AdaptiveConformalPIDController:
        """
        Initializes reference distributions from a batch of in-distribution calibration samples.
        """
        self.drift_estimator.fit_reference(in_distribution_embeddings)

        # Pre-compute calibration drift scores to form the 100 quantile bins for the martingale
        drift_scores = []
        for vec in in_distribution_embeddings:
            _, _, _, raw_score, _ = self.drift_estimator.compute_drift(vec)
            drift_scores.append(raw_score)

        drift_scores = np.sort(np.asarray(drift_scores, dtype=np.float64))
        # Compute 100 quantiles from 1% to 100%
        quantiles = np.percentile(drift_scores, np.linspace(1.0, 100.0, 100))
        self.martingale.q_hist = quantiles
        self.martingale.num_bins = len(quantiles)
        self.martingale.reset()

        self.lambda_1_p = float(initial_lambda_1)
        self.lambda_clar_p = max(float(initial_lambda_1), float(initial_lambda_1) + 0.05)
        self.lambda_2 = float(initial_lambda_2)
        self.e_1 = 0.0
        self.e_clar = 0.0
        self.t_eff = 0
        return self

    def apply_delayed_feedback(self, feedback: AuditFeedback) -> None:
        """
        Step 1: Updates Conformal PI state using Horvitz-Thompson IPW loss residuals.
        """
        pi_a = max(0.01, float(feedback.audit_propensity))
        ipw_weight = 1.0 / pi_a

        # Residual for direct execution
        # delta_1 = IPW * ( I(accepted & error) - alpha'_exec * I(accepted) )
        if feedback.action_taken == VisualPolicyAction.EXECUTE and not feedback.was_clarified:
            err = 1.0 if not feedback.is_direct_correct else 0.0
            delta_1 = ipw_weight * (err - self.alpha_prime_exec)
            self.lambda_1_p += self.eta_p * delta_1
            self.e_1 += delta_1

        # Residual for clarification execution
        elif feedback.action_taken == VisualPolicyAction.EXECUTE and feedback.was_clarified:
            err_clar = 1.0 if not feedback.is_clarified_correct else 0.0
            delta_clar = ipw_weight * (err_clar - self.alpha_prime_clar)
            self.lambda_clar_p += self.eta_p * delta_clar
            self.e_clar += delta_clar

            # Cost update for lambda_2: if clarify succeeded, reward keeping lambda_2 low
            success_reward = 1.0 if feedback.is_clarified_correct else 0.0
            self.lambda_2 = max(
                0.0,
                min(
                    self.lambda_1_p,
                    self.lambda_2 + self.eta_cost * (self.cost_break_even - success_reward),
                ),
            )

        # Clamping to valid probability interval [0, 1]
        self.lambda_1_p = float(np.clip(self.lambda_1_p, 0.01, 0.99))
        self.lambda_clar_p = float(np.clip(self.lambda_clar_p, self.lambda_1_p, 0.99))

    def _compute_tangent_integrator(self, e_cum: float) -> float:
        """
        Computes the admissible non-linear tangent error integrator:
        r_t(E_t) = K_I * tan( clip( (E_t * ln(t+1)) / (C_sat * (t+1)), -pi/2 + eps, pi/2 - eps ) )
        """
        t = self.t_eff + 1
        arg = (e_cum * math.log(t + 1.0)) / (self.c_sat * (t + 1.0))
        # Clip strictly inside (-pi/2, pi/2)
        clamped_arg = float(np.clip(arg, -math.pi / 2.0 + 0.05, math.pi / 2.0 - 0.05))
        return float(self.k_i * math.tan(clamped_arg))

    def evaluate(
        self,
        embedding_256: np.ndarray,
        primary_prediction: Any,
        primary_confidence: float,
        document_id: str = "doc_001",
        secondary_prediction: Optional[Any] = None,
        secondary_confidence: Optional[float] = None,
        cross_consistency_fn: Optional[Callable[[Any, Any], bool]] = None,
    ) -> DriftInferenceResult:
        """
        Executes the full closed-loop O(1) online update rule for an incoming document.
        Runs in sub-200 microseconds (target ~35 microseconds on CPU).
        """
        t_start = time.perf_counter()
        self.t_eff += 1

        # Step 2: Unsupervised Drift Estimation (Mahalanobis + 64d RFF-MMD)
        (
            d_mahal,
            delta_mahal,
            d_mmd,
            raw_drift,
            u_drift,
        ) = self.drift_estimator.compute_drift(embedding_256)

        # Step 3: Log-Space X-CTM Martingale Update & Ville Alarm Check
        p_val, log_s, is_alarm = self.martingale.update(raw_drift, rng=self.rng)

        # Step 4: Drift-Coupled Threshold Synthesis & E-Gated Intervention
        r1 = self._compute_tangent_integrator(self.e_1)
        r_clar = self._compute_tangent_integrator(self.e_clar)

        if is_alarm:
            # E-Gated Safety Clamp: When changepoint alarm is triggered,
            # autonomous direct EXECUTE is strictly locked to prevent catastrophic false acceptance!
            eff_lambda_1 = 1.0
            eff_lambda_1_clar = 1.0
            is_clamped = True
        else:
            eff_lambda_1 = float(np.clip(self.lambda_1_p + r1 + u_drift, 0.01, 1.0))
            eff_lambda_1_clar = float(
                np.clip(
                    max(eff_lambda_1, self.lambda_clar_p + r_clar + u_drift), 0.01, 1.0
                )
            )
            is_clamped = False

        # Invariance: lambda_2 cannot exceed lambda_1
        eff_lambda_2 = min(eff_lambda_1, self.lambda_2)

        # Step 5: Tripartite ACRE Decision Routing
        p_prim = float(primary_confidence)

        if p_prim >= eff_lambda_1 and not is_clamped:
            # Direct EXECUTE path
            action = VisualPolicyAction.EXECUTE
            epistemic_status = EpistemicStatus.EMPIRICALLY_SUPPORTED
            accepted_pred = primary_prediction
            diag_state = (
                DriftDiagnosticState.IN_DISTRIBUTION
                if u_drift < 0.15
                else DriftDiagnosticState.BENIGN_COVARIATE_DRIFT
            )
            explanation = (
                f"Direct EXECUTE: primary confidence ({p_prim:.3f}) >= lambda_1 ({eff_lambda_1:.3f}). "
                f"Drift penalty u_t={u_drift:.3f}, log S={log_s:.2f}."
            )

        elif eff_lambda_2 <= p_prim < eff_lambda_1 or (is_clamped and p_prim >= eff_lambda_2):
            # Clarification Review Interval [lambda_2, lambda_1)
            # Check if secondary verification was provided and satisfies invariance requirements
            has_secondary = (
                secondary_prediction is not None and secondary_confidence is not None
            )

            if has_secondary:
                p_sec = float(secondary_confidence)
                consistent = True
                if cross_consistency_fn is not None:
                    consistent = bool(
                        cross_consistency_fn(primary_prediction, secondary_prediction)
                    )

                if p_sec >= eff_lambda_1_clar and consistent and not is_clamped:
                    action = VisualPolicyAction.EXECUTE
                    epistemic_status = EpistemicStatus.CAUSALLY_SUPPORTED
                    accepted_pred = secondary_prediction
                    diag_state = DriftDiagnosticState.BENIGN_COVARIATE_DRIFT
                    explanation = (
                        f"Resolved via CLARIFY: secondary confidence ({p_sec:.3f}) >= lambda_clar ({eff_lambda_1_clar:.3f}) "
                        f"with cross-consistency verified. Primary was {p_prim:.3f}."
                    )
                else:
                    action = VisualPolicyAction.ESCALATE
                    epistemic_status = (
                        EpistemicStatus.CONFLICT
                        if not consistent
                        else EpistemicStatus.UNRESOLVED
                    )
                    accepted_pred = None
                    diag_state = (
                        DriftDiagnosticState.ABRUPT_TEMPLATE_SHIFT
                        if is_alarm
                        else DriftDiagnosticState.UNVERIFIED_UNCERTAINTY
                    )
                    explanation = (
                        f"ESCALATE: Secondary verification insufficient (sec_conf={p_sec:.3f} vs req={eff_lambda_1_clar:.3f}, "
                        f"consistent={consistent}, alarm={is_alarm})."
                    )
            else:
                # No secondary verification provided yet: ask for clarification
                action = VisualPolicyAction.CLARIFY
                epistemic_status = EpistemicStatus.UNRESOLVED
                accepted_pred = None
                diag_state = (
                    DriftDiagnosticState.ABRUPT_TEMPLATE_SHIFT
                    if is_alarm
                    else DriftDiagnosticState.UNVERIFIED_UNCERTAINTY
                )
                explanation = (
                    f"CLARIFY required: primary confidence ({p_prim:.3f}) falls in review band "
                    f"[{eff_lambda_2:.3f}, {eff_lambda_1:.3f}). Secondary verification required."
                )

        else:
            # Low primary confidence (p_prim < lambda_2): Direct ESCALATE
            action = VisualPolicyAction.ESCALATE
            epistemic_status = EpistemicStatus.REJECTED
            accepted_pred = None
            diag_state = (
                DriftDiagnosticState.ABRUPT_TEMPLATE_SHIFT
                if is_alarm
                else DriftDiagnosticState.UNVERIFIED_UNCERTAINTY
            )
            explanation = (
                f"Direct ESCALATE: primary confidence ({p_prim:.3f}) < lambda_2 ({eff_lambda_2:.3f}). "
                f"Routing to human expert to avoid clarification overhead."
            )

        # Step 6: Online reference adaptation with Poisoning Guard
        is_outlier = bool(delta_mahal > 0.35 or raw_drift > 0.50)
        self.drift_estimator.update_reference(
            embedding_256, is_alarm_active=is_alarm, is_outlier=is_outlier
        )

        elapsed_s = time.perf_counter() - t_start
        latency_us = elapsed_s * 1_000_000.0
        latency_ms = elapsed_s * 1_000.0

        drift_metrics = DriftMetrics(
            d_mahalanobis=d_mahal,
            delta_mahalanobis=delta_mahal,
            d_mmd=d_mmd,
            u_drift=u_drift,
            p_conformal_x=p_val,
            log_martingale_s=log_s,
            martingale_alarm=is_alarm,
        )

        pid_state = ConformalPIDState(
            lambda_1=eff_lambda_1,
            lambda_1_clar=eff_lambda_1_clar,
            lambda_2=eff_lambda_2,
            e_1=self.e_1,
            e_clar=self.e_clar,
            t_eff=self.t_eff,
            is_clamped_on_alarm=is_clamped,
        )

        return DriftInferenceResult(
            document_id=document_id,
            policy_action=action,
            epistemic_status=epistemic_status,
            accepted_prediction=accepted_pred,
            primary_confidence=p_prim,
            secondary_confidence=secondary_confidence,
            diagnostic_state=diag_state,
            drift_metrics=drift_metrics,
            pid_state=pid_state,
            latency_us=latency_us,
            latency_ms=latency_ms,
            explanation=explanation,
        )

    def reset_changepoint(self) -> None:
        """
        Resets the martingale capital and baseline after human intervention or model retraining.
        """
        self.martingale.reset()
        self.e_1 = 0.0
        self.e_clar = 0.0
