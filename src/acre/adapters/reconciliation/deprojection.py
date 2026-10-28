"""ACRE Adapters: Reconciliation - Contrastive Negative De-Projection & Zero-Shot Distractor Separation.

Implements Section 3 of the Deep Research report:
- Doubly-orthogonalized Gram-Schmidt construction of contrastive subspaces Q_attr (Type I) and Q_pol (Type II)
- Euclidean Null-Space De-Projector P_D^perp = I_d - Q Q^T in O(d * r) time
- Closed-Form Covariance-Aware Oblique LEACE De-Projector P_LEACE^perp = I_d - W_white^+ Q_hat Q_hat^T W_white
- Zero-Shot Attribute-Alignment Gate g_attr(u, v) suppressing Type I distractors ("waarborgsom" vs "huurprijs") -> (0, 0)
- Zero-Shot Polarity Reversal Score gamma_pol(u, v) flipping Type II distractors ("excl. BTW" vs "incl. BTW") -> (0, 1).
"""

from __future__ import annotations

from typing import Optional, Sequence, Tuple
import numpy as np

from src.acre.adapters.reconciliation.contracts import DeprojectionMode


def _gram_schmidt_orthonormalize(
    delta_vectors: np.ndarray, tol: float = 1e-6
) -> np.ndarray:
    """Applies doubly-orthogonalized Gram-Schmidt (DGKS) to rows/columns of difference vectors.

    Args:
        delta_vectors: Array of shape (K, d) or (d, K); normalized along dimension d.
        tol: Minimum L2 norm threshold epsilon_tol (default 1e-6) to retain a basis direction.

    Returns:
        Orthonormal basis matrix Q in R^{d x r} with Q^T Q = I_r (r <= K).
    """
    arr = np.asarray(delta_vectors, dtype=np.float64)
    if arr.size == 0:
        return np.zeros((arr.shape[0] if arr.ndim == 2 else 256, 0), dtype=np.float64)
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)

    # Standardize to shape (K, d) where each row is a difference vector delta_k in R^d
    K, d = arr.shape
    basis_cols = []

    for k in range(K):
        q_tilde = arr[k].copy()
        # Two-pass DGKS re-orthogonalization for machine precision
        for _ in range(2):
            for q_j in basis_cols:
                q_tilde = q_tilde - float(np.dot(q_tilde, q_j)) * q_j
        norm_val = float(np.linalg.norm(q_tilde))
        if norm_val > tol:
            basis_cols.append(q_tilde / norm_val)

    if not basis_cols:
        return np.zeros((d, 0), dtype=np.float64)
    return np.column_stack(basis_cols)


class ContrastiveSubspaceDeprojector:
    """Zero-shot contrastive subspace de-projector for Type I (Attribute/Entity)
    and Type II (Modifier/Polarity) semantic distractors in O(d * r) time.
    """

    def __init__(
        self,
        dimensions: int = 256,
        mode: DeprojectionMode = DeprojectionMode.EUCLIDEAN_GRAM_SCHMIDT,
        kappa_gate: float = 10.0,
        theta_act: float = 0.08,
        tol: float = 1e-6,
    ):
        self.dimensions = int(dimensions)
        self.mode = mode
        self.kappa_gate = float(kappa_gate)
        self.theta_act = float(theta_act)
        self.tol = float(tol)

        # Orthonormal bases in R^{d x r_1} and R^{d x r_2}
        self.Q_attr: np.ndarray = np.zeros((self.dimensions, 0), dtype=np.float64)
        self.Q_pol: np.ndarray = np.zeros((self.dimensions, 0), dtype=np.float64)
        self.Q_joint: np.ndarray = np.zeros((self.dimensions, 0), dtype=np.float64)

        # Optional LEACE whitening & unwhitening operators W_white = (Sigma_XX^{1/2})^+, W_white^+ = Sigma_XX^{1/2}
        self.W_white: Optional[np.ndarray] = None
        self.W_unwhite: Optional[np.ndarray] = None
        self.Q_hat_joint: np.ndarray = np.zeros((self.dimensions, 0), dtype=np.float64)

        self._raw_attr_deltas: np.ndarray = np.zeros((0, self.dimensions), dtype=np.float64)
        self._raw_pol_deltas: np.ndarray = np.zeros((0, self.dimensions), dtype=np.float64)

    @property
    def attr_rank(self) -> int:
        return int(self.Q_attr.shape[1])

    @property
    def pol_rank(self) -> int:
        return int(self.Q_pol.shape[1])

    @property
    def joint_rank(self) -> int:
        return int(self.Q_joint.shape[1])

    def fit_covariance_whitening(
        self, X_corpus: np.ndarray, reg_eps: float = 1e-5
    ) -> ContrastiveSubspaceDeprojector:
        """Fits the population covariance Sigma_XX = Cov(X) on a corpus sample (N, d)
        to construct the Closed-Form Oblique LEACE operators W_white and W_white^+ (Section 3.2).
        """
        X = np.asarray(X_corpus, dtype=np.float64)
        if X.ndim != 2 or X.shape[1] != self.dimensions:
            raise ValueError(f"X_corpus must have shape (N, {self.dimensions}), got {X.shape}")

        mean_x = np.mean(X, axis=0, keepdims=True)
        Xc = X - mean_x
        n_samples = max(1, X.shape[0] - 1)
        sigma_xx = (Xc.T @ Xc) / float(n_samples) + reg_eps * np.eye(self.dimensions, dtype=np.float64)

        eigvals, eigvecs = np.linalg.eigh(sigma_xx)
        eigvals = np.maximum(eigvals, reg_eps)
        sqrt_eig = np.sqrt(eigvals)
        inv_sqrt_eig = 1.0 / sqrt_eig

        # Symmetric square root Sigma_XX^{1/2} and inverse square root Sigma_XX^{-1/2}
        self.W_unwhite = (eigvecs * sqrt_eig[None, :]) @ eigvecs.T
        self.W_white = (eigvecs * inv_sqrt_eig[None, :]) @ eigvecs.T
        self.mode = DeprojectionMode.OBLIQUE_LEACE
        self._rebuild_joint_basis()
        return self

    def register_attribute_anchors(
        self,
        pos_anchors: np.ndarray,
        neg_anchors: Optional[np.ndarray] = None,
    ) -> int:
        """Registers Type I attribute/entity contrastive pairs (e.g., 'huurprijs' vs 'waarborgsom').
        If neg_anchors is None, pos_anchors is treated directly as difference vectors delta_k in (K, d).
        """
        deltas = self._extract_deltas(pos_anchors, neg_anchors)
        if deltas.shape[0] > 0:
            self._raw_attr_deltas = (
                np.vstack([self._raw_attr_deltas, deltas])
                if self._raw_attr_deltas.shape[0] > 0
                else deltas
            )
            self.Q_attr = _gram_schmidt_orthonormalize(self._raw_attr_deltas, tol=self.tol)
            self._rebuild_joint_basis()
        return self.attr_rank

    def register_polarity_anchors(
        self,
        pos_anchors: np.ndarray,
        neg_anchors: Optional[np.ndarray] = None,
    ) -> int:
        """Registers Type II modifier/polarity contrastive pairs (e.g., 'inclusief BTW' vs 'exclusief BTW').
        If neg_anchors is None, pos_anchors is treated directly as difference vectors delta_k in (K, d).
        """
        deltas = self._extract_deltas(pos_anchors, neg_anchors)
        if deltas.shape[0] > 0:
            self._raw_pol_deltas = (
                np.vstack([self._raw_pol_deltas, deltas])
                if self._raw_pol_deltas.shape[0] > 0
                else deltas
            )
            self.Q_pol = _gram_schmidt_orthonormalize(self._raw_pol_deltas, tol=self.tol)
            self._rebuild_joint_basis()
        return self.pol_rank

    def _extract_deltas(
        self, pos_anchors: np.ndarray, neg_anchors: Optional[np.ndarray]
    ) -> np.ndarray:
        pos = np.asarray(pos_anchors, dtype=np.float64)
        if pos.ndim == 1:
            pos = pos.reshape(1, -1)
        if neg_anchors is not None:
            neg = np.asarray(neg_anchors, dtype=np.float64)
            if neg.ndim == 1:
                neg = neg.reshape(1, -1)
            deltas = pos - neg
        else:
            deltas = pos
        if deltas.shape[1] != self.dimensions:
            raise ValueError(f"Expected dimension {self.dimensions}, got {deltas.shape[1]}")
        return deltas

    def _rebuild_joint_basis(self) -> None:
        all_deltas = []
        if self._raw_attr_deltas.shape[0] > 0:
            all_deltas.append(self._raw_attr_deltas)
        if self._raw_pol_deltas.shape[0] > 0:
            all_deltas.append(self._raw_pol_deltas)
        if not all_deltas:
            self.Q_joint = np.zeros((self.dimensions, 0), dtype=np.float64)
            self.Q_hat_joint = np.zeros((self.dimensions, 0), dtype=np.float64)
            return

        stacked = np.vstack(all_deltas)
        self.Q_joint = _gram_schmidt_orthonormalize(stacked, tol=self.tol)

        if self.W_white is not None:
            # Transform delta_k into whitened space: delta_hat_k = W_white delta_k
            whitened_deltas = (self.W_white @ stacked.T).T
            self.Q_hat_joint = _gram_schmidt_orthonormalize(whitened_deltas, tol=self.tol)

    def deproject(self, x: np.ndarray) -> np.ndarray:
        """Applies P_D^perp x (or P_LEACE^perp x) in O(d * r) time without materializing d x d matrices.

        Accepts a single vector x in R^d or a batch X in R^{N x d}.
        """
        arr = np.asarray(x, dtype=np.float64)
        is_1d = arr.ndim == 1
        if is_1d:
            arr = arr.reshape(1, -1)

        if self.mode == DeprojectionMode.OBLIQUE_LEACE and self.W_white is not None and self.W_unwhite is not None:
            if self.Q_hat_joint.shape[1] == 0:
                res = arr.copy()
            else:
                # P_LEACE^perp x = x - W_white^+ Q_hat (Q_hat^T (W_white x))
                wx = arr @ self.W_white.T                 # (N, d)
                proj_coords = wx @ self.Q_hat_joint       # (N, r)
                q_wx = proj_coords @ self.Q_hat_joint.T   # (N, d)
                erased = q_wx @ self.W_unwhite.T          # (N, d)
                res = arr - erased
        else:
            if self.Q_joint.shape[1] == 0:
                res = arr.copy()
            else:
                # P_D^perp x = x - Q_joint (Q_joint^T x)
                coords = arr @ self.Q_joint               # (N, r)
                res = arr - (coords @ self.Q_joint.T)     # (N, d)

        return res[0] if is_1d else res

    def decompose_orthogonal(self, x: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """Decomposes x into concept-neutral skeleton x_perp = P_D^perp x and contrastive signal x_parallel = P_D x."""
        arr = np.asarray(x, dtype=np.float64)
        x_perp = self.deproject(arr)
        x_parallel = arr - x_perp
        return x_perp, x_parallel

    def compute_attribute_gate(
        self, u: np.ndarray, v: np.ndarray
    ) -> Tuple[float, float]:
        """Computes the Zero-Shot Attribute-Alignment Gate g_attr(u, v) in (0, 1] and directional cosine rho_attr(u, v)
        for Type I attribute distractors (Section 3.3.1).

        When u points along +delta_attr ('huurprijs') and v points along -delta_attr ('waarborgsom'),
        rho_attr < 0 and g_attr -> sigma(-kappa_gate * |rho_attr|) ~ 0, forcing (t, f) -> (0, 0) = bot (Neither).
        """
        if self.Q_attr.shape[1] == 0:
            return 1.0, 0.0

        u_vec = np.asarray(u, dtype=np.float64).ravel()
        v_vec = np.asarray(v, dtype=np.float64).ravel()

        u_attr = self.Q_attr.T @ u_vec  # (r_1,)
        v_attr = self.Q_attr.T @ v_vec  # (r_1,)

        norm_u = float(np.linalg.norm(u_attr))
        norm_v = float(np.linalg.norm(v_attr))

        if norm_u <= self.theta_act or norm_v <= self.theta_act:
            return 1.0, 0.0

        rho_attr = float(np.dot(u_attr, v_attr)) / (norm_u * norm_v + 1e-12)
        if rho_attr >= 0.0:
            # Aligned attribute mentions -> open gate fully (or smooth near 1.0)
            z = self.kappa_gate * rho_attr
            g_attr = float(1.0 / (1.0 + np.exp(-np.clip(z, -30.0, 30.0))))
            # Normalize positive alignment so exact match gives ~1.0
            g_attr = max(g_attr, 0.95) if rho_attr > 0.25 else g_attr
        else:
            z = self.kappa_gate * rho_attr
            g_attr = float(1.0 / (1.0 + np.exp(-np.clip(z, -30.0, 30.0))))

        return g_attr, rho_attr

    def compute_polarity_alignment(self, u: np.ndarray, v: np.ndarray) -> float:
        """Computes the Zero-Shot Polarity Reversal Score gamma_pol(u, v) = <Q_pol^T u, Q_pol^T v> in [-1, 1]
        for Type II modifier distractors (e.g., 'inclusief BTW' vs 'exclusief BTW', Section 3.3.2).
        """
        if self.Q_pol.shape[1] == 0:
            return 0.0

        u_vec = np.asarray(u, dtype=np.float64).ravel()
        v_vec = np.asarray(v, dtype=np.float64).ravel()

        u_pol = self.Q_pol.T @ u_vec  # (r_2,)
        v_pol = self.Q_pol.T @ v_vec  # (r_2,)
        return float(np.dot(u_pol, v_pol))
