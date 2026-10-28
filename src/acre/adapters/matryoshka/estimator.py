"""ACRE Adapters: Matryoshka - Zero-Overhead Conformal Uncertainty & OOD Estimator.

Implements the complete algorithmic synthesis from Deep Research Direction #19:
- Pre-normalization Subspace Energy Spectrum extraction across {128, 256, 512, 768}
- Scale-Specific Damped Centroid & Lower-Triangular Cholesky Whitening
- Vectorized BLAS Level-2 spherical cosine projections on S^{127} and S^{767}
- O(K) Aleatoric Uncertainty decomposition via Introselect (np.argpartition)
- Geodesic Scale Divergence Delta_geo(x, y) = |arccos(S_768) - arccos(S_128)|
- Split Conformal Prediction (SCP), Conformal Risk Control (CRC), and gCRC calibration
- 4-state operational decision routing (EXECUTE, CLARIFY, ESCALATE) in < 0.2 ms CPU time.
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Sequence, Set, Union
import numpy as np

from src.acre.core.statuses import EpistemicStatus
from src.acre.adapters.visual.contracts import VisualPolicyAction
from src.acre.adapters.matryoshka.contracts import (
    MATRYOSHKA_SCALES,
    MatryoshkaCalibrationReport,
    MatryoshkaDiagnosticState,
    MatryoshkaInferenceResult,
    SubspaceEnergySpectrum,
    WhiteningMode,
)
from src.acre.adapters.matryoshka.whitening import MatryoshkaWhitener


def extract_subspace_energy_spectrum(
    v_raw: np.ndarray,
    tail_ood_threshold: float = 0.80,
    high_freq_spike_threshold: float = 0.42,
    min_l2_norm_threshold: float = 0.25,
) -> SubspaceEnergySpectrum:
    """Computes the pre-normalization L2 energy spectrum across nested MRL shells {128, 256, 512, 768}.

    For an isotropic random vector in R^{768}, the first 128 coordinates carry 128/768 = 16.67%
    of the energy (tail ratio = 83.33%). Trained MRL representations concentrate 4x gradient
    pressure into v_{1:128}, yielding significantly higher prefix energy on In-Distribution inputs.
    When an input is Far-OOD or adversarial, prefix energy collapses toward isotropic chance
    or spikes in the high-frequency tail v_{513:768}.
    """
    v = np.asarray(v_raw, dtype=np.float32).ravel()
    dim = v.shape[0]
    if dim < 768:
        padded = np.zeros(768, dtype=np.float32)
        padded[:dim] = v
        v = padded

    e_1_128 = float(np.dot(v[:128], v[:128]))
    e_129_256 = float(np.dot(v[128:256], v[128:256]))
    e_257_512 = float(np.dot(v[256:512], v[256:512]))
    e_513_768 = float(np.dot(v[512:768], v[512:768]))

    total_energy = e_1_128 + e_129_256 + e_257_512 + e_513_768
    total_norm = float(np.sqrt(max(total_energy, 0.0)))
    denom = total_energy + 1e-12

    prefix_ratio = e_1_128 / denom
    tail_ratio = (e_129_256 + e_257_512 + e_513_768) / denom
    high_freq_ratio = e_513_768 / denom

    norm_collapsed = total_norm < min_l2_norm_threshold
    tail_leaked = tail_ratio >= tail_ood_threshold
    adv_spike = high_freq_ratio >= high_freq_spike_threshold

    is_ood = bool(norm_collapsed or tail_leaked or adv_spike)
    if norm_collapsed and tail_leaked:
        note = "Far-OOD regime: zowel totale L2-norm contractie als ineenstorting van de 128d-kernenergie."
    elif adv_spike:
        note = "Adversariële / Hoog-frequente anomalie: disproportionele energiepiek in staartband 513:768."
    elif tail_leaked:
        note = "OOD / Domeinshift: residu-staartenergie overschrijdt de veilige drempel."
    elif norm_collapsed:
        note = "Lage-activatie OOD: pre-normalisatie L2-norm ligt onder de ID-ondergrens."
    else:
        note = "In-Distribution: gezonde energieconcentratie in de leidende Matryoshka-deelruimten."

    return SubspaceEnergySpectrum(
        total_l2_norm=total_norm,
        total_energy=total_energy,
        e_1_128=e_1_128,
        e_129_256=e_129_256,
        e_257_512=e_257_512,
        e_513_768=e_513_768,
        prefix_energy_ratio=prefix_ratio,
        tail_energy_ratio=tail_ratio,
        high_freq_band_ratio=high_freq_ratio,
        is_ood_or_adversarial=is_ood,
        regime_note=note,
    )


class MatryoshkaConformalEstimator:
    """Zero-overhead estimator for aleatoric/epistemic uncertainty, OOD detection,
    and Conformal Risk Control from a single 768d Matryoshka vector.
    """

    def __init__(
        self,
        prototypes_768: np.ndarray,
        mu_768: Optional[np.ndarray] = None,
        inv_std_768: Optional[np.ndarray] = None,
        whitener: Optional[MatryoshkaWhitener] = None,
        beta_geo: float = 0.30,
        beta_energy: float = 0.15,
        beta_rank: float = 0.0,
        d_coarse: int = 128,
        d_full: int = 768,
        tail_ood_threshold: float = 0.80,
        geodesic_conflict_threshold: float = 0.32,
        aleatoric_ambiguity_threshold: float = 0.88,
    ):
        self.d_coarse = int(d_coarse)
        self.d_full = int(d_full)
        self.beta_geo = float(beta_geo)
        self.beta_energy = float(beta_energy)
        self.beta_rank = float(beta_rank)
        self.tail_ood_threshold = float(tail_ood_threshold)
        self.geodesic_conflict_threshold = float(geodesic_conflict_threshold)
        self.aleatoric_ambiguity_threshold = float(aleatoric_ambiguity_threshold)
        self.q_hat: float = 0.50  # Calibrated via calibrate_scp, calibrate_crc, or calibrate_gcrc_fdr

        protos = np.asarray(prototypes_768, dtype=np.float32)
        if protos.ndim != 2 or protos.shape[1] < self.d_full:
            raise ValueError(
                f"prototypes_768 must have shape (K, >= {self.d_full}), got {protos.shape}"
            )
        protos = protos[:, : self.d_full]
        self._raw_prototypes = protos
        self.num_candidates = int(protos.shape[0])

        # Resolve whitening parameters if a fitted MatryoshkaWhitener is passed
        self.whitener = whitener
        if whitener is not None and whitener.is_fitted and mu_768 is None:
            mu_768, inv_std_768 = whitener.get_damped_centroid_params()

        # Scale-specific Centroid Whitening parameters (float32, C-contiguous)
        if whitener is not None and whitener.is_fitted and whitener.mode == WhiteningMode.LOWER_CHOLESKY:
            self.use_whitening = True
            self._use_cholesky = True
            self.mu_128 = np.ascontiguousarray(whitener.mu_full[:self.d_coarse], dtype=np.float32)
            self.mu_768 = np.ascontiguousarray(whitener.mu_full, dtype=np.float32)
            self.scale_128 = np.ones(self.d_coarse, dtype=np.float32)
            self.scale_768 = np.ones(self.d_full, dtype=np.float32)
            self.W_128 = np.ascontiguousarray(
                whitener.transform_prefix(protos, self.d_coarse, normalize=True), dtype=np.float32
            )
            self.W_768 = np.ascontiguousarray(
                whitener.transform_prefix(protos, self.d_full, normalize=True), dtype=np.float32
            )
        elif mu_768 is not None and inv_std_768 is not None:
            self.use_whitening = True
            self._use_cholesky = False
            self.mu_128 = np.ascontiguousarray(mu_768[:self.d_coarse], dtype=np.float32)
            self.mu_768 = np.ascontiguousarray(mu_768[:self.d_full], dtype=np.float32)
            self.scale_128 = np.ascontiguousarray(inv_std_768[:self.d_coarse], dtype=np.float32)
            self.scale_768 = np.ascontiguousarray(inv_std_768[:self.d_full], dtype=np.float32)

            w_c = (protos[:, :self.d_coarse] - self.mu_128) * self.scale_128
            w_f = (protos - self.mu_768) * self.scale_768
            norm_c = np.linalg.norm(w_c, axis=1, keepdims=True) + 1e-12
            norm_f = np.linalg.norm(w_f, axis=1, keepdims=True) + 1e-12
            self.W_128 = np.ascontiguousarray(w_c / norm_c, dtype=np.float32)
            self.W_768 = np.ascontiguousarray(w_f / norm_f, dtype=np.float32)
        else:
            self.use_whitening = False
            self._use_cholesky = False
            self.mu_128 = None
            self.mu_768 = None
            self.scale_128 = None
            self.scale_768 = None

            w_c = protos[:, :self.d_coarse].astype(np.float32)
            w_f = protos.astype(np.float32)
            norm_c = np.linalg.norm(w_c, axis=1, keepdims=True) + 1e-12
            norm_f = np.linalg.norm(w_f, axis=1, keepdims=True) + 1e-12
            self.W_128 = np.ascontiguousarray(w_c / norm_c, dtype=np.float32)
            self.W_768 = np.ascontiguousarray(w_f / norm_f, dtype=np.float32)

        # Pre-normalized intermediate shells (256d, 512d) for optional multi-shell chain diagnostics
        w_256 = protos[:, :256].astype(np.float32)
        w_512 = protos[:, :512].astype(np.float32)
        self.W_256 = np.ascontiguousarray(
            w_256 / (np.linalg.norm(w_256, axis=1, keepdims=True) + 1e-12), dtype=np.float32
        )
        self.W_512 = np.ascontiguousarray(
            w_512 / (np.linalg.norm(w_512, axis=1, keepdims=True) + 1e-12), dtype=np.float32
        )

    def calibrate_scp(
        self, V_cal: np.ndarray, y_cal: np.ndarray, alpha: float = 0.10
    ) -> float:
        """Split Conformal Prediction (SCP) calibration for 1 - alpha marginal coverage."""
        n = V_cal.shape[0]
        scores = np.empty(n, dtype=np.float32)
        for i in range(n):
            res = self.infer_single(V_cal[i])
            scores[i] = res["non_conformity_scores"][int(y_cal[i])]

        q_level = np.ceil((n + 1) * (1.0 - alpha)) / n
        q_level = float(np.clip(q_level, 0.0, 1.0))
        self.q_hat = float(np.quantile(scores, q_level, method="higher"))
        return self.q_hat

    def calibrate_scp_with_report(
        self, V_cal: np.ndarray, y_cal: np.ndarray, alpha: float = 0.10
    ) -> MatryoshkaCalibrationReport:
        """Runs SCP calibration and returns a full audit report."""
        q_hat = self.calibrate_scp(V_cal, y_cal, alpha=alpha)
        n = V_cal.shape[0]
        covered = 0
        set_sizes = []
        singletons = 0
        abstentions = 0

        for i in range(n):
            res = self.infer_single(V_cal[i])
            pset = res["prediction_set"]
            sz = len(pset)
            set_sizes.append(sz)
            if int(y_cal[i]) in pset:
                covered += 1
            if sz == 1:
                singletons += 1
            elif sz == 0:
                abstentions += 1

        emp_miscoverage = 1.0 - (covered / float(max(1, n)))
        return MatryoshkaCalibrationReport(
            calibration_mode="SCP",
            alpha=alpha,
            q_hat=q_hat,
            empirical_risk=emp_miscoverage,
            theoretical_upper_bound=alpha,
            average_set_size=float(np.mean(set_sizes)) if set_sizes else 0.0,
            singleton_rate=singletons / float(max(1, n)),
            abstention_rate=abstentions / float(max(1, n)),
            num_calibration_samples=n,
        )

    def calibrate_crc(
        self,
        V_cal: np.ndarray,
        multi_label_targets: Sequence[Union[Set[int], Sequence[int]]],
        alpha: float = 0.10,
        B: float = 1.0,
        num_grid: int = 500,
    ) -> float:
        """Conformal Risk Control (Angelopoulos et al., 2024) for monotone FNR-loss:
        ell(C_lambda(X), Y) = 1 - |Y intersect C_lambda(X)| / |Y|.
        """
        n = V_cal.shape[0]
        all_scores = np.empty((n, self.W_768.shape[0]), dtype=np.float32)
        for i in range(n):
            all_scores[i] = self.infer_single(V_cal[i])["non_conformity_scores"]

        lambdas = np.linspace(0.0, float(np.max(all_scores)), num_grid, dtype=np.float32)
        losses = np.zeros((n, num_grid), dtype=np.float32)

        for i, y_set in enumerate(multi_label_targets):
            y_list = list(y_set)
            if len(y_list) == 0:
                continue
            target_scores = all_scores[i, y_list][:, None]  # (|Y_i|, 1)
            covered = np.sum(target_scores <= lambdas[None, :], axis=0)
            losses[i, :] = 1.0 - (covered / float(len(y_list)))

        emp_risk = np.mean(losses, axis=0)
        crc_bound = (n / (n + 1.0)) * emp_risk + (B / (n + 1.0))
        valid_indices = np.where(crc_bound <= alpha)[0]
        self.q_hat = (
            float(lambdas[valid_indices[0]])
            if len(valid_indices) > 0
            else float(lambdas[-1])
        )
        return self.q_hat

    def calibrate_gcrc_fdr(
        self,
        V_cal: np.ndarray,
        multi_label_targets: Sequence[Union[Set[int], Sequence[int]]],
        alpha: float = 0.10,
        B: float = 1.0,
        num_grid: int = 500,
    ) -> MatryoshkaCalibrationReport:
        """Generalized Conformal Risk Control (gCRC, 2026) for non-monotone False Discovery Rate (FDR):
        ell_FDR(C_lambda(X), Y) = |C_lambda(X) \\ Y| / max(1, |C_lambda(X)|).

        Because FDR is non-monotone in lambda, gCRC bounds the supremum risk envelopes
        to select the largest safe threshold lambda^+ where all smaller thresholds also satisfy <= alpha.
        """
        n = V_cal.shape[0]
        all_scores = np.empty((n, self.W_768.shape[0]), dtype=np.float32)
        for i in range(n):
            all_scores[i] = self.infer_single(V_cal[i])["non_conformity_scores"]

        lambdas = np.linspace(0.0, float(np.max(all_scores)), num_grid, dtype=np.float32)
        losses = np.zeros((n, num_grid), dtype=np.float32)

        for i, y_set in enumerate(multi_label_targets):
            y_list = list(y_set)
            scores_i = all_scores[i][:, None]  # (K, 1)
            in_set = scores_i <= lambdas[None, :]  # (K, num_grid)
            set_sizes = np.sum(in_set, axis=0).astype(np.float32)
            if len(y_list) > 0:
                tp = np.sum(in_set[y_list, :], axis=0).astype(np.float32)
            else:
                tp = np.zeros(num_grid, dtype=np.float32)
            fp = set_sizes - tp
            losses[i, :] = np.where(set_sizes > 0, fp / np.maximum(1.0, set_sizes), 0.0)

        emp_risk = np.mean(losses, axis=0)
        raw_bound = (n / (n + 1.0)) * emp_risk + (B / (n + 1.0))
        # Monotonized envelope over prefix thresholds [0..j]
        monotonized_bound = np.maximum.accumulate(raw_bound)
        valid_indices = np.where(monotonized_bound <= alpha)[0]
        chosen_idx = int(valid_indices[-1]) if len(valid_indices) > 0 else 0
        self.q_hat = float(lambdas[chosen_idx])

        # Compute set statistics at chosen q_hat
        final_masks = all_scores <= self.q_hat
        sizes = np.sum(final_masks, axis=1)
        return MatryoshkaCalibrationReport(
            calibration_mode="gCRC_FDR",
            alpha=alpha,
            q_hat=self.q_hat,
            empirical_risk=float(emp_risk[chosen_idx]),
            theoretical_upper_bound=float(monotonized_bound[chosen_idx]),
            average_set_size=float(np.mean(sizes)),
            singleton_rate=float(np.mean(sizes == 1)),
            abstention_rate=float(np.mean(sizes == 0)),
            num_calibration_samples=n,
        )

    def infer_single(self, v_raw: np.ndarray) -> Dict[str, Any]:
        """Sub-0.5 ms forward-pass evaluation for a single 768d vector v_raw.
        Returns the calibrated prediction set, aleatoric and epistemic uncertainty,
        and ACRE operational governance routing.
        """
        t0 = time.perf_counter()

        # 1. Subspace slicing & Pre-normalization L2 energy calculation
        v_128_raw = v_raw[: self.d_coarse]
        v_tail_raw = v_raw[self.d_coarse : self.d_full]

        e_128 = float(np.dot(v_128_raw, v_128_raw))
        e_tail = float(np.dot(v_tail_raw, v_tail_raw))
        e_total = e_128 + e_tail + 1e-12
        energy_tail_ratio = e_tail / e_total
        total_l2_norm = float(np.sqrt(e_total))

        # 2. Optional Scale-Specific Centroid/Cholesky Whitening & Spherical Re-normalization
        if self.use_whitening:
            if self._use_cholesky and self.whitener is not None:
                u_128 = self.whitener.transform_prefix(v_raw, self.d_coarse, normalize=True)
                u_768 = self.whitener.transform_prefix(v_raw, self.d_full, normalize=True)
            else:
                v_128 = (v_128_raw - self.mu_128) * self.scale_128
                v_768 = (v_raw[: self.d_full] - self.mu_768) * self.scale_768
                u_128 = v_128 / (np.sqrt(np.dot(v_128, v_128)) + 1e-12)
                u_768 = v_768 / (np.sqrt(np.dot(v_768, v_768)) + 1e-12)
        else:
            u_128 = v_128_raw / (np.sqrt(e_128) + 1e-12)
            u_768 = v_raw[: self.d_full] / total_l2_norm

        # 3. Vectorized BLAS Level-2 cosine similarities on S^{127} and S^{767}
        sim_128 = np.dot(self.W_128, u_128)  # (K,)
        sim_768 = np.dot(self.W_768, u_768)  # (K,)

        # 4. Aleatoric uncertainty: O(K) top-2 cosine margin on coarse scale (128d)
        if self.num_candidates >= 2:
            top2_idx = np.argpartition(sim_128, -2)[-2:]
            idx_a, idx_b = int(top2_idx[0]), int(top2_idx[1])
            if sim_128[idx_b] >= sim_128[idx_a]:
                best_128_idx = idx_b
                s1, s2 = float(sim_128[idx_b]), float(sim_128[idx_a])
            else:
                best_128_idx = idx_a
                s1, s2 = float(sim_128[idx_a]), float(sim_128[idx_b])
            u_aleatoric = float(np.clip(1.0 - (s1 - s2), 0.0, 1.0))
        else:
            best_128_idx = 0
            s1 = float(sim_128[0])
            u_aleatoric = 0.0

        best_768_idx = int(np.argmax(sim_768))
        sim_768_top1 = float(sim_768[best_768_idx])

        # 5. Geodesic divergence across all candidates & Epistemic uncertainty
        sim_128_clipped = np.clip(sim_128, -1.0, 1.0)
        sim_768_clipped = np.clip(sim_768, -1.0, 1.0)
        theta_128 = np.arccos(sim_128_clipped)
        theta_768 = np.arccos(sim_768_clipped)
        geo_diffs = np.abs(theta_768 - theta_128)

        geo_div_top = float(geo_diffs[best_128_idx])
        u_epistemic = energy_tail_ratio + geo_div_top

        # 6. Composite Non-Conformity Score s(x, y) & Conformal Prediction Set
        non_conformity = (
            (1.0 - sim_768)
            + self.beta_geo * geo_diffs
            + self.beta_energy * energy_tail_ratio
        )
        if self.beta_rank > 0.0 and self.num_candidates > 1:
            ranks_128 = 1 + np.argsort(np.argsort(-sim_128))
            ranks_768 = 1 + np.argsort(np.argsort(-sim_768))
            delta_rank = np.abs((1.0 / ranks_768) - (1.0 / ranks_128)).astype(np.float32)
            non_conformity = non_conformity + self.beta_rank * delta_rank

        prediction_set = np.where(non_conformity <= self.q_hat)[0]
        set_size = int(prediction_set.shape[0])

        # 7. Operational Decision Matrix (Section 4 Table)
        is_ood_energy = (
            energy_tail_ratio >= self.tail_ood_threshold or total_l2_norm < 0.25
        )
        is_geodesic_clash = (
            geo_div_top >= self.geodesic_conflict_threshold
            and best_128_idx != best_768_idx
            and sim_768_top1 < 0.55
        )

        if set_size == 0 or is_ood_energy or is_geodesic_clash:
            diag_state = MatryoshkaDiagnosticState.EPISTEMIC_OOD_ADVERSARIAL
            action = VisualPolicyAction.ESCALATE
            status = EpistemicStatus.REJECTED if is_ood_energy else EpistemicStatus.CONFLICT
            explanation = (
                f"Epistemische OOD / Schaal-conflict (tau_tail={energy_tail_ratio:.3f}, "
                f"Delta_geo={geo_div_top:.3f}, |C(x)|={set_size}): weiger automatische executie."
            )
        elif best_128_idx != best_768_idx or (
            u_aleatoric >= self.aleatoric_ambiguity_threshold and set_size == 1
        ):
            diag_state = MatryoshkaDiagnosticState.MULTIMODAL_FINE_RESOLUTION
            if set_size == 1 and sim_768_top1 >= 0.65:
                action = VisualPolicyAction.EXECUTE
                status = EpistemicStatus.OBSERVED
            else:
                action = VisualPolicyAction.CLARIFY
                status = EpistemicStatus.HYPOTHESIZED
            explanation = (
                f"Fijnmazige 768d-resolutie corrigeert 128d-ambiguïteit "
                f"(128d->#{best_128_idx}, 768d->#{best_768_idx}, Delta_geo={geo_div_top:.3f})."
            )
        elif set_size > 1 or u_aleatoric >= self.aleatoric_ambiguity_threshold:
            diag_state = MatryoshkaDiagnosticState.ALEATORIC_AMBIGUITY
            action = VisualPolicyAction.CLARIFY
            status = EpistemicStatus.HYPOTHESIZED
            explanation = (
                f"Aleatorische ambiguïteit op 128d (u_aleatoric={u_aleatoric:.3f}, |C(x)|={set_size}): "
                f"vraag disambiguatie tussen top-kandidaten."
            )
        else:
            diag_state = MatryoshkaDiagnosticState.CONFIDENT_ID_MATCH
            action = VisualPolicyAction.EXECUTE
            status = EpistemicStatus.OBSERVED
            explanation = (
                f"Zekere In-Distribution match (#{best_768_idx}, sim_768={sim_768_top1:.3f}, "
                f"Delta_geo={geo_div_top:.3f}, |C(x)|=1)."
            )

        latency_ms = (time.perf_counter() - t0) * 1000.0

        return {
            "prediction_set": prediction_set,
            "top_candidate_128": best_128_idx,
            "top_candidate_768": best_768_idx,
            "sim_128_top1": s1,
            "sim_768_top1": sim_768_top1,
            "u_aleatoric": u_aleatoric,
            "u_epistemic": u_epistemic,
            "energy_tail_ratio": energy_tail_ratio,
            "geodesic_divergence_top1": geo_div_top,
            "total_l2_norm": total_l2_norm,
            "non_conformity_scores": non_conformity,
            "diagnostic_state": diag_state,
            "policy_action": action,
            "epistemic_status": status,
            "latency_ms": latency_ms,
            "explanation": explanation,
        }

    def evaluate(
        self, v_raw: np.ndarray, include_chain_diagnostics: bool = False
    ) -> MatryoshkaInferenceResult:
        """Evaluates a single 768d vector and returns a structured MatryoshkaInferenceResult."""
        raw_res = self.infer_single(v_raw)

        chain_div: Optional[float] = None
        rank_instab: Optional[float] = None

        if include_chain_diagnostics:
            best_y = int(raw_res["top_candidate_128"])
            v = np.asarray(v_raw, dtype=np.float32)[: self.d_full]
            u_128 = v[:128] / (np.linalg.norm(v[:128]) + 1e-12)
            u_256 = v[:256] / (np.linalg.norm(v[:256]) + 1e-12)
            u_512 = v[:512] / (np.linalg.norm(v[:512]) + 1e-12)
            u_768 = v[:768] / (np.linalg.norm(v[:768]) + 1e-12)

            th_128 = float(np.arccos(np.clip(np.dot(self.W_128[best_y], u_128), -1.0, 1.0)))
            th_256 = float(np.arccos(np.clip(np.dot(self.W_256[best_y], u_256), -1.0, 1.0)))
            th_512 = float(np.arccos(np.clip(np.dot(self.W_512[best_y], u_512), -1.0, 1.0)))
            th_768 = float(np.arccos(np.clip(np.dot(self.W_768[best_y], u_768), -1.0, 1.0)))

            chain_div = (
                (1.0 / 3.0) * abs(th_256 - th_128)
                + (1.0 / 3.0) * abs(th_512 - th_256)
                + (1.0 / 3.0) * abs(th_768 - th_512)
            )

            sim_128_all = np.dot(self.W_128, u_128)
            sim_768_all = np.dot(self.W_768, u_768)
            pi_128 = 1 + int(np.sum(sim_128_all > sim_128_all[best_y]))
            pi_768 = 1 + int(np.sum(sim_768_all > sim_768_all[best_y]))
            rank_instab = abs((1.0 / pi_768) - (1.0 / pi_128))

        return MatryoshkaInferenceResult(
            prediction_set=[int(idx) for idx in raw_res["prediction_set"]],
            top_candidate_128=int(raw_res["top_candidate_128"]),
            top_candidate_768=int(raw_res["top_candidate_768"]),
            sim_128_top1=float(raw_res["sim_128_top1"]),
            sim_768_top1=float(raw_res["sim_768_top1"]),
            u_aleatoric=float(raw_res["u_aleatoric"]),
            u_epistemic=float(raw_res["u_epistemic"]),
            energy_tail_ratio=float(raw_res["energy_tail_ratio"]),
            geodesic_divergence_top1=float(raw_res["geodesic_divergence_top1"]),
            total_l2_norm=float(raw_res["total_l2_norm"]),
            non_conformity_scores=raw_res["non_conformity_scores"],
            diagnostic_state=raw_res["diagnostic_state"],
            policy_action=raw_res["policy_action"],
            epistemic_status=raw_res["epistemic_status"],
            latency_ms=float(raw_res["latency_ms"]),
            chain_geodesic_divergence=chain_div,
            reciprocal_rank_instability=rank_instab,
            explanation=str(raw_res["explanation"]),
        )
