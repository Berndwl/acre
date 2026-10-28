"""ACRE Adapters: Drift - Unsupervised 256d Mahalanobis & 64d RFF-MMD Statistics.

Provides sub-40 microsecond unsupervised drift estimation on 256d EmbeddingGemma 2 vectors:
1. Diagonal Regularized Mahalanobis Distance for immediate point-wise outlier detection.
2. 64-dimensional Random Fourier Features (RFF) MMD on exponential windows for distribution shifts.
3. Poisoning protection gating to prevent reference corruption during template shifts.
"""

from __future__ import annotations

import math
from typing import Optional, Tuple
import numpy as np


class UnsupervisedDriftEstimator:
    """Estimates unsupervised covariate drift via combined Mahalanobis and RFF-MMD metrics."""

    def __init__(
        self,
        dim_embed: int = 256,
        dim_rff: int = 64,
        gamma_kernel: float = 1.0 / 256.0,
        beta_mmd: float = 0.05,
        beta_mahal: float = 0.005,
        eps_reg: float = 1e-4,
        kappa_mmd: float = 0.80,
        kappa_m: float = 0.35,
        u_max: float = 0.50,
        seed: int = 42,
    ) -> None:
        """
        Args:
            dim_embed: Embedding dimension (EmbeddingGemma 2 MRL scale, d=256).
            dim_rff: Random Fourier Features dimension (default D_rff=64).
            gamma_kernel: RBF kernel bandwidth parameter.
            beta_mmd: EWMA smoothing factor for RFF feature mean.
            beta_mahal: Slow adaptation rate for running centroid and variance.
            eps_reg: Regularization added to diagonal variance to avoid division by zero.
            kappa_mmd: Sensitivity coefficient translating MMD to threshold penalty.
            kappa_m: Sensitivity coefficient translating Mahalanobis excursion to penalty.
            u_max: Maximum prospective threshold penalty clamp (e.g. 0.50).
            seed: Random seed for frozen RFF projection matrices.
        """
        self.d = int(dim_embed)
        self.d_rff = int(dim_rff)
        self.gamma_k = float(gamma_kernel)
        self.beta_mmd = float(beta_mmd)
        self.beta_mahal = float(beta_mahal)
        self.eps_reg = float(eps_reg)
        self.kappa_mmd = float(kappa_mmd)
        self.kappa_m = float(kappa_m)
        self.u_max = float(u_max)
        self.expected_norm = math.sqrt(self.d)  # sqrt(256) = 16.0

        # Frozen Random Fourier Features projection
        rng = np.random.default_rng(seed)
        self.w_rff = rng.normal(
            0.0, math.sqrt(2.0 * self.gamma_k), size=(self.d_rff, self.d)
        ).astype(np.float32)
        self.b_rff = rng.uniform(0.0, 2.0 * math.pi, size=self.d_rff).astype(np.float32)
        self.rff_scale = math.sqrt(2.0 / self.d_rff)

        # Reference and running statistics (pre-allocated float32 buffers)
        self.mu = np.zeros(self.d, dtype=np.float32)
        self.var = np.ones(self.d, dtype=np.float32)
        self.phi_ref = np.zeros(self.d_rff, dtype=np.float32)
        self.phi_running = np.zeros(self.d_rff, dtype=np.float32)

        self.is_initialized: bool = False
        self.total_samples: int = 0

    def fit_reference(self, embeddings: np.ndarray) -> UnsupervisedDriftEstimator:
        """
        Calibrates initial reference centroid, diagonal variance, and reference RFF mean
        from a batch of in-distribution calibration embeddings (N x 256).
        """
        X = np.asarray(embeddings, dtype=np.float32)
        if X.ndim != 2 or X.shape[1] != self.d:
            raise ValueError(f"Expected embeddings of shape (N, {self.d}), got {X.shape}")

        # Normalize to unit sphere S^{255} if not already normalized
        norms = np.linalg.norm(X, axis=1, keepdims=True)
        norms = np.maximum(norms, 1e-9)
        Z = X / norms

        self.mu = np.mean(Z, axis=0)
        self.var = np.var(Z, axis=0) + self.eps_reg

        # Compute reference RFF embedding: 1/N sum phi(z_i)
        projections = Z @ self.w_rff.T + self.b_rff  # (N x D_rff)
        rff_features = self.rff_scale * np.cos(projections)
        self.phi_ref = np.mean(rff_features, axis=0)
        self.phi_running = self.phi_ref.copy()

        self.is_initialized = True
        self.total_samples = len(Z)
        return self

    def compute_drift(
        self, z_t: np.ndarray
    ) -> Tuple[float, float, float, float, float]:
        """
        Computes the unsupervised drift metrics for an incoming 256d vector.

        Returns:
            Tuple of:
            - d_mahalanobis: Diagonal regularized Mahalanobis distance
            - delta_mahalanobis: Normalized excursion max(0, d_mahal - 16) / 16
            - d_mmd: RFF-MMD distance to reference embedding
            - raw_drift: Combined raw drift score U_t = kappa_mmd * d_mmd + kappa_m * delta_m
            - u_drift: Bounded prospective penalty min(u_max, U_t)
        """
        v = np.asarray(z_t, dtype=np.float32)
        norm_v = float(np.linalg.norm(v))
        if norm_v > 1e-9 and abs(norm_v - 1.0) > 1e-4:
            v = v / norm_v

        # 1. Diagonal Mahalanobis distance
        diff = v - self.mu
        sq_diff = diff * diff
        d_mahal_sq = float(np.sum(sq_diff / (self.var + self.eps_reg)))
        d_mahal = math.sqrt(max(0.0, d_mahal_sq))
        delta_mahal = max(0.0, d_mahal - self.expected_norm) / self.expected_norm

        # 2. 64d RFF-MMD update
        proj = self.w_rff @ v + self.b_rff
        phi_t = self.rff_scale * np.cos(proj)
        # Fast EWMA update
        self.phi_running = (1.0 - self.beta_mmd) * self.phi_running + self.beta_mmd * phi_t
        diff_phi = self.phi_running - self.phi_ref
        d_mmd = math.sqrt(float(np.sum(diff_phi * diff_phi)))

        # 3. Combined score
        raw_drift = (self.kappa_mmd * d_mmd) + (self.kappa_m * delta_mahal)
        u_drift = min(self.u_max, raw_drift)

        return d_mahal, delta_mahal, d_mmd, raw_drift, u_drift

    def update_reference(
        self, z_t: np.ndarray, is_alarm_active: bool, is_outlier: bool = False
    ) -> None:
        """
        Slow online update of reference statistics.
        Poisoning Guard: Updates are strictly frozen when martingale alarm is active
        or when the incoming point is a strong outlier!
        """
        if is_alarm_active or is_outlier:
            return  # Do not corrupt the clean baseline during a detected shift or outlier

        v = np.asarray(z_t, dtype=np.float32)
        norm_v = float(np.linalg.norm(v))
        if norm_v > 1e-9 and abs(norm_v - 1.0) > 1e-4:
            v = v / norm_v

        diff = v - self.mu
        self.mu += self.beta_mahal * diff
        self.var = (1.0 - self.beta_mahal) * self.var + self.beta_mahal * (diff * diff)
        self.total_samples += 1
