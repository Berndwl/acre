"""ACRE Adapters: Memory - Statistical Outlier & Poisoning Gating Engine.

Implements closed-form diagnostic filtering prior to rank-1/K memory updates:
- Subspace Leverage Score h_new = ||Q_r^T u_new||_2^2 and Parseval duality ||p||_2^2 = 1 - h_new
- Spectral Regularized Mahalanobis Distance D_M^2 (in-subspace + out-of-subspace decomposition)
- Empirical & Mondrian Conformal p-values p_conf
- Bilinear Null-Space Cook's Distance D_Cook^perp
- Intra-batch Schur consistency checks
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple
import numpy as np

from src.acre.core.statuses import EpistemicStatus
from src.acre.adapters.memory.contracts import (
    CorrectionSample,
    GatingDiagnostics,
    GatingRegime,
    MemoryPolicyAction,
)


class PoisoningGate:
    """Closed-form statistical gate distinguishing legitimate domain shift from label noise and OOD inputs."""

    def __init__(
        self,
        tau_h: float = 1e-3,
        tau_cook: float = 25.0,
        tau_ood: float = 500.0,
        alpha_adapt: float = 0.25,
        mahalanobis_shrinkage: float = 1e-2,
    ):
        """
        Args:
            tau_h: Minimum required orthogonal null-space energy ||p||_2^2 = 1 - h_new.
            tau_cook: Maximum permitted Bilinear Null-Space Cook's Distance before flagging label noise.
            tau_ood: Maximum permitted regularized Mahalanobis distance before flagging corrupt OOD input.
            alpha_adapt: Conformal p-value threshold above which an in-subspace sample is deemed already learned.
            mahalanobis_shrinkage: Tikhonov shrinkage lambda_M > 0 for singular covariance matrices.
        """
        self.tau_h = tau_h
        self.tau_cook = tau_cook
        self.tau_ood = tau_ood
        self.alpha_adapt = alpha_adapt
        self.mahalanobis_shrinkage = mahalanobis_shrinkage

    def evaluate_sample(
        self,
        sample: CorrectionSample,
        residual_error: float,
        nullspace_vec: np.ndarray,
        basis_q: np.ndarray,
        calibration_residuals: np.ndarray,
        calibration_labels: Optional[Sequence[Optional[str]]] = None,
        mu_cal: Optional[np.ndarray] = None,
        eigvecs_cal: Optional[np.ndarray] = None,
        eigvals_cal: Optional[np.ndarray] = None,
    ) -> GatingDiagnostics:
        """Evaluates a single candidate correction against the 4 diagnostic regimes."""
        u_norm_sq = float(np.dot(sample.u_new, sample.u_new))
        p_norm_sq = float(np.dot(nullspace_vec, nullspace_vec))

        # Parseval subspace leverage: h_new = ||Q_r^T u_new||_2^2 / ||u_new||_2^2
        if basis_q.shape[1] == 0 or u_norm_sq <= 1e-15:
            h_new = 0.0
            p_norm_sq_rel = 1.0 if u_norm_sq > 1e-15 else 0.0
        else:
            q_proj = basis_q.T @ sample.u_new
            h_new = float(np.dot(q_proj, q_proj)) / u_norm_sq
            h_new = max(0.0, min(1.0, h_new))
            p_norm_sq_rel = max(0.0, 1.0 - h_new)

        # Calibration residual standard deviation sigma_cal (floor at 0.05 to avoid zero-division on noiseless synthetic anchors)
        if calibration_residuals.size > 0:
            sigma_cal_sq = max(float(np.mean(calibration_residuals ** 2)), 2.5e-3)
        else:
            sigma_cal_sq = 1e-2

        # Conformal p-value (Mondrian class-conditional if labels match, else global)
        abs_r = abs(residual_error)
        if calibration_residuals.size > 0:
            active_res = calibration_residuals
            if sample.label is not None and calibration_labels is not None:
                matching = [
                    calibration_residuals[i]
                    for i, lbl in enumerate(calibration_labels)
                    if lbl == sample.label
                ]
                if len(matching) >= 3:
                    active_res = np.asarray(matching, dtype=np.float64)
            n_cal = len(active_res)
            count_ge = int(np.sum(np.abs(active_res) + 1e-12 >= abs_r))
            p_conf = (1.0 + count_ge) / (n_cal + 1.0)
        else:
            p_conf = 0.01 if abs_r > 1e-3 else 1.0

        # Regularized Mahalanobis distance decomposition (Section 3.2)
        d_m_in_sq, d_m_total_sq = self._compute_mahalanobis(
            sample.u_new, mu_cal, eigvecs_cal, eigvals_cal
        )

        # Bilinear Null-Space Cook's Distance D_Cook^perp (Section 3.3)
        denom = max(p_norm_sq_rel, 1e-9) ** 2
        cooks_d = ((residual_error ** 2) / sigma_cal_sq) * (h_new / denom)

        # 4-Regime Diagnostic Classification (Table in Section 3.3)
        # Check for extreme OOD / corrupt input norm or Mahalanobis
        u_norm = np.sqrt(u_norm_sq)
        if d_m_total_sq > self.tau_ood or abs(u_norm - 1.0) > 0.5:
            regime = GatingRegime.CORRUPT_OOD_INPUT
            action = MemoryPolicyAction.REJECT_OOD
            status = EpistemicStatus.REJECTED
            explanation = (
                f"Corrupte of extreme OOD-invoer gedetecteerd (D_M^2={d_m_total_sq:.1f} > {self.tau_ood}, "
                f"||u||={u_norm:.2f}). Opname in geheugenbank geweigerd."
            )
        elif abs_r <= 1e-4:
            regime = GatingRegime.REDUNDANT_CONFIRMATION
            action = MemoryPolicyAction.SKIP_NO_OP
            status = EpistemicStatus.EMPIRICALLY_SUPPORTED
            explanation = (
                f"In-distributie bevestiging (leverage h={h_new:.4f}, residu={abs_r:.6f}). "
                f"Model voorspelt al correct; geen update nodig."
            )
        elif p_norm_sq_rel < self.tau_h:
            # High leverage: input lies almost completely inside already calibrated subspace span(U_cal)
            if p_conf >= self.alpha_adapt and abs_r <= 2.0 * np.sqrt(sigma_cal_sq):
                regime = GatingRegime.REDUNDANT_CONFIRMATION
                action = MemoryPolicyAction.SKIP_NO_OP
                status = EpistemicStatus.EMPIRICALLY_SUPPORTED
                explanation = (
                    f"In-distributie bevestiging (leverage h={h_new:.4f}, residu={abs_r:.4f}). "
                    f"Model voorspelt al binnen gekalibreerde tolerantie."
                )
            else:
                regime = GatingRegime.LABEL_NOISE_POISONING
                action = MemoryPolicyAction.QUARANTINE_POISON
                status = EpistemicStatus.CONFLICT
                explanation = (
                    f"Label noise / in-subspace poisoning gedetecteerd: hoge leverage (h={h_new:.4f}, "
                    f"||p||^2={p_norm_sq_rel:.6f} < {self.tau_h}) gecombineerd met groot residu "
                    f"({abs_r:.4f}, D_Cook={cooks_d:.1f}). Update geblokkeerd."
                )
        elif cooks_d > self.tau_cook and h_new > 0.5:
            regime = GatingRegime.LABEL_NOISE_POISONING
            action = MemoryPolicyAction.QUARANTINE_POISON
            status = EpistemicStatus.CONFLICT
            explanation = (
                f"Bilineaire Cook's Distance overschrijdt drempel (D_Cook={cooks_d:.1f} > {self.tau_cook}) "
                f"bij hoge leverage (h={h_new:.4f}). Geblokkeerd tegen geheugenvergiftiging."
            )
        elif abs_r <= 1e-4:
            regime = GatingRegime.REDUNDANT_CONFIRMATION
            action = MemoryPolicyAction.SKIP_NO_OP
            status = EpistemicStatus.EMPIRICALLY_SUPPORTED
            explanation = f"Voorspellingsresidu is verwaarloosbaar ({abs_r:.6f}). Geen update nodig."
        else:
            regime = GatingRegime.LEGITIMATE_DOMAIN_SHIFT
            action = MemoryPolicyAction.ACCEPT_UPDATE
            status = EpistemicStatus.OBSERVED
            explanation = (
                f"Legitieme domein-shift geverifieerd (||p||^2={p_norm_sq_rel:.4f} >= {self.tau_h}, "
                f"D_Cook={cooks_d:.2f}). Veilig voor nulruimte-injectie."
            )

        return GatingDiagnostics(
            correction_id=sample.correction_id,
            residual_error=residual_error,
            subspace_leverage=h_new,
            nullspace_norm_sq=p_norm_sq,
            in_subspace_mahalanobis_sq=d_m_in_sq,
            total_mahalanobis_sq=d_m_total_sq,
            conformal_p_value=p_conf,
            bilinear_cooks_distance=cooks_d,
            regime=regime,
            policy_action=action,
            epistemic_status=status,
            explanation=explanation,
        )

    def filter_intra_batch_conflicts(
        self,
        accepted_indices: List[int],
        p_matrix: np.ndarray,
        v_matrix: np.ndarray,
        residuals: np.ndarray,
        sigma_cal: float,
        diagnostics: List[GatingDiagnostics],
    ) -> List[int]:
        """Filters intra-batch collinear pairs that carry contradictory target residuals (Section 3.3)."""
        if len(accepted_indices) <= 1:
            return accepted_indices

        p_sub = p_matrix[:, accepted_indices]
        v_sub = v_matrix[:, accepted_indices]
        m_k = (p_sub.T @ p_sub) * (v_sub.T @ v_sub)

        conflicts = set()
        k_len = len(accepted_indices)
        for i in range(k_len):
            for j in range(i + 1, k_len):
                denom = np.sqrt(max(m_k[i, i] * m_k[j, j], 1e-18))
                cos_sim = m_k[i, j] / denom
                if cos_sim > (1.0 - self.tau_h):
                    idx_i = accepted_indices[i]
                    idx_j = accepted_indices[j]
                    res_diff = abs(residuals[idx_i] - residuals[idx_j])
                    if res_diff > max(3.0 * sigma_cal, 0.25):
                        conflicts.add(i)
                        conflicts.add(j)
                        for idx in (idx_i, idx_j):
                            diagnostics[idx].regime = GatingRegime.LABEL_NOISE_POISONING
                            diagnostics[idx].policy_action = MemoryPolicyAction.QUARANTINE_POISON
                            diagnostics[idx].epistemic_status = EpistemicStatus.CONFLICT
                            diagnostics[idx].explanation = (
                                f"Intra-batch contradictie gedetecteerd: bijna-collineair paar in batch "
                                f"(sim={cos_sim:.4f}) met tegenstrijdige residuen (delta={res_diff:.4f})."
                            )

        return [accepted_indices[i] for i in range(k_len) if i not in conflicts]

    def _compute_mahalanobis(
        self,
        u_new: np.ndarray,
        mu_cal: Optional[np.ndarray],
        eigvecs_cal: Optional[np.ndarray],
        eigvals_cal: Optional[np.ndarray],
    ) -> Tuple[float, float]:
        """Computes spectral Woodbury regularized Mahalanobis distance (Section 3.2)."""
        if mu_cal is None or eigvecs_cal is None or eigvals_cal is None or eigvecs_cal.shape[1] == 0:
            return 0.0, float(np.dot(u_new, u_new))

        diff = u_new - mu_cal
        proj = eigvecs_cal.T @ diff
        lam = self.mahalanobis_shrinkage

        in_subspace_sq = float(np.sum((proj ** 2) / (eigvals_cal + lam)))
        residual_vec = diff - (eigvecs_cal @ proj)
        out_subspace_sq = float(np.dot(residual_vec, residual_vec)) / lam

        return in_subspace_sq, in_subspace_sq + out_subspace_sq
