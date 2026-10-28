"""ACRE Adapters: Matryoshka - Scale-Specific Anisotropy & Whitening Engine.

Implements Section 3 of the Deep Research Synthesis:
1. Modality- & Scale-Specific Damped Centroid Scaling (O(m) zero-overhead):
   v_tilde^{(m)} = (diag(Sigma^{(m)}) + alpha_reg * I_m)^{-gamma / 2} (v_{1:m} - mu^{(m)})
2. Prefix-Invariant Lower-Triangular Cholesky Whitening:
   Sigma^{(768)} + alpha_reg * I = L * L^T  =>  v_tilde^{(m)} = L_{1:m, 1:m}^{-1} (v_{1:m} - mu^{(m)})
   Because the inverse of a lower-triangular matrix is itself strictly lower-triangular,
   Cholesky whitening eliminates cross-correlations without leaking tail noise (129..768)
   into the leading Matryoshka prefixes (1..128) via the Schur complement.
"""

from __future__ import annotations

from typing import Optional, Tuple
import numpy as np
from scipy.linalg import solve_triangular

from src.acre.adapters.matryoshka.contracts import WhiteningMode


class MatryoshkaWhitener:
    """Scale-preserving anisotropy correction for nested Matryoshka embeddings."""

    def __init__(
        self,
        mode: WhiteningMode = WhiteningMode.DAMPED_CENTROID,
        d_full: int = 768,
        gamma: float = 0.35,
        alpha_reg: float = 1e-4,
    ):
        self.mode = mode
        self.d_full = d_full
        self.gamma = float(gamma)
        self.alpha_reg = float(alpha_reg)

        self.mu_full: Optional[np.ndarray] = None
        self.inv_damped_std_full: Optional[np.ndarray] = None
        self.cholesky_L_full: Optional[np.ndarray] = None
        self._is_fitted: bool = False

    @property
    def is_fitted(self) -> bool:
        return self._is_fitted

    def fit(self, V_cal: np.ndarray) -> MatryoshkaWhitener:
        """Fits the centroid, damped diagonal scale, and optional Cholesky factor on calibration data."""
        V = np.asarray(V_cal, dtype=np.float64)
        if V.ndim != 2 or V.shape[1] < self.d_full:
            raise ValueError(f"Expected 2D array with at least {self.d_full} columns, got shape {V.shape}")

        V = V[:, : self.d_full]
        n_samples = V.shape[0]
        if n_samples < 2:
            raise ValueError("At least 2 calibration vectors are required to fit MatryoshkaWhitener.")

        mu = np.mean(V, axis=0)
        centered = V - mu[None, :]
        var_diag = np.var(centered, axis=0, ddof=1)

        # Damped inverse scale: (diag(Sigma) + alpha_reg)^{-gamma / 2}
        inv_scale = np.power(var_diag + self.alpha_reg, -0.5 * self.gamma)

        self.mu_full = np.ascontiguousarray(mu, dtype=np.float32)
        self.inv_damped_std_full = np.ascontiguousarray(inv_scale, dtype=np.float32)

        if self.mode == WhiteningMode.LOWER_CHOLESKY:
            cov = (centered.T @ centered) / float(max(1, n_samples - 1))
            cov_reg = cov + self.alpha_reg * np.eye(self.d_full, dtype=np.float64)
            self.cholesky_L_full = np.linalg.cholesky(cov_reg).astype(np.float32)

        self._is_fitted = True
        return self

    def get_damped_centroid_params(self) -> Tuple[Optional[np.ndarray], Optional[np.ndarray]]:
        """Returns (mu_768, inv_std_768) as float32 C-contiguous arrays for fast O(m) inference."""
        if not self._is_fitted or self.mode == WhiteningMode.NONE:
            return None, None
        return self.mu_full, self.inv_damped_std_full

    def transform_prefix(self, v: np.ndarray, m: int, normalize: bool = True) -> np.ndarray:
        """Transforms a single vector or batch of vectors at Matryoshka truncation scale m."""
        arr = np.asarray(v, dtype=np.float32)
        is_1d = arr.ndim == 1
        if is_1d:
            arr = arr[None, :]

        prefix = arr[:, :m]
        if not self._is_fitted or self.mode == WhiteningMode.NONE:
            out = prefix.copy()
        elif self.mode == WhiteningMode.DAMPED_CENTROID:
            assert self.mu_full is not None and self.inv_damped_std_full is not None
            out = (prefix - self.mu_full[None, :m]) * self.inv_damped_std_full[None, :m]
        elif self.mode == WhiteningMode.LOWER_CHOLESKY:
            assert self.mu_full is not None and self.cholesky_L_full is not None
            centered = (prefix - self.mu_full[None, :m]).T  # (m, B)
            L_m = self.cholesky_L_full[:m, :m]
            whitened = solve_triangular(L_m, centered, lower=True, check_finite=False)
            out = whitened.T.astype(np.float32)
        else:
            out = prefix.copy()

        if normalize:
            norms = np.linalg.norm(out, axis=1, keepdims=True) + 1e-12
            out = out / norms

        return out[0] if is_1d else out
