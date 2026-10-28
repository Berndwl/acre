"""ACRE Adapters: Visual - 2D Spatial Layout Geometry & Spectral Diffusion.

Models relative spatial relationships, Western reading flow, visual card clustering,
Box-Aware Gabriel Graph topology, and Anisotropic Bessel-Chebyshev Spectral Diffusion
without fragile XPath/DOM dependencies or heavy GNN parameters.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import math
from typing import Dict, List, Optional, Sequence, Set, Tuple

import numpy as np
from scipy.sparse import csr_matrix
from scipy.spatial import Delaunay
from scipy.special import ive

from src.acre.adapters.visual.contracts import BoundingBox, VisualElement
from src.acre.adapters.visual.primitives import UniversalTypeParser


@dataclass
class BoxGabrielTopology:
    """Planar Box-Aware Gabriel Graph (GG_box) extracted from 2D bounding boxes."""
    num_nodes: int
    delaunay_edges: List[Tuple[int, int]]
    gabriel_edges: List[Tuple[int, int]]
    median_height: float
    sigma_perp: float
    sigma_parallel: float
    reading_order: List[int]


@dataclass
class AnisotropicSpectralState:
    """Multi-way state produced by Anisotropic Bessel-Chebyshev Spectral Diffusion."""
    topology: BoxGabrielTopology
    X_initial: np.ndarray        # (N, d) raw L2-normalized embeddings
    Z_horizontal: np.ndarray     # (N, d) horizontally diffused embeddings (row context)
    Z_vertical: np.ndarray       # (N, d) vertically diffused embeddings (column context)
    Z_multiway: np.ndarray       # (N, 3d) concatenated [X_0 || Z_x || Z_y]
    source_weights: np.ndarray   # (N,) Dirichlet anchor source weights m_i in [0, 1]


class BoxGabrielSpectralEngine:
    """Parameter-free 2D Box-Aware Gabriel Graph & Anisotropic Bessel-Chebyshev Diffusion Engine.

    Implements Direction #23 (H5 Follow-up):
    1. Orthogonal edge distance metric (delta_x, delta_y) on bounding boxes.
    2. O(N log N) planar Delaunay triangulation followed by O(N) Box-Aware Gabriel filtering
       (eliminating 2x2 table diagonals where adjacent cells form a pi/2 right angle).
    3. Kahn topological 1D reading order reconstruction invariant to DOM/CSS reordering.
    4. Decoupled horizontal (L_x) and vertical (L_y) normalized Graph Laplacians with
       Dirichlet source-gating (m_i) and closed-form Bessel-Chebyshev heat kernel
       diffusion (K=3, >99.7% precision) solving table permutation blindness.
    """

    def __init__(
        self,
        diffusion_time_x: float = 1.0,
        diffusion_time_y: float = 1.0,
        chebyshev_order: int = 3,
        sigma_perp_ratio: float = 0.25,
        sigma_parallel_ratio: float = 4.0,
        weight_cutoff: float = 1e-4,
    ):
        self.diffusion_time_x = diffusion_time_x
        self.diffusion_time_y = diffusion_time_y
        self.chebyshev_order = chebyshev_order
        self.sigma_perp_ratio = sigma_perp_ratio
        self.sigma_parallel_ratio = sigma_parallel_ratio
        self.weight_cutoff = weight_cutoff

        self._coeffs_x = self.compute_bessel_chebyshev_coeffs(diffusion_time_x, chebyshev_order)
        self._coeffs_y = self.compute_bessel_chebyshev_coeffs(diffusion_time_y, chebyshev_order)

    @staticmethod
    def compute_bessel_chebyshev_coeffs(t: float, order: int = 3) -> np.ndarray:
        """Closed-form Jacobi-Anger expansion coefficients c_k(t) = beta_k * (-1)^k * e^{-t} I_k(t).
        Uses exponentially scaled modified Bessel function ive(k, t) = e^{-t} I_k(t).
        """
        coeffs = np.zeros(order + 1, dtype=np.float32)
        for k in range(order + 1):
            beta_k = 1.0 if k == 0 else 2.0
            sign = -1.0 if (k % 2 == 1) else 1.0
            coeffs[k] = float(beta_k * sign * ive(k, t))
        return coeffs

    @staticmethod
    def compute_pairwise_edge_gaps(boxes: Sequence[BoundingBox]) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Vectorized computation of pairwise orthogonal edge distances (dx, dy, d_edge^2)."""
        n = len(boxes)
        if n == 0:
            empty = np.zeros((0, 0), dtype=np.float32)
            return empty, empty, empty

        left = np.array([b.left for b in boxes], dtype=np.float32)
        right = np.array([b.right for b in boxes], dtype=np.float32)
        top = np.array([b.top for b in boxes], dtype=np.float32)
        bottom = np.array([b.bottom for b in boxes], dtype=np.float32)

        dx = np.maximum(0.0, np.maximum(left[:, None], left[None, :]) - np.minimum(right[:, None], right[None, :]))
        dy = np.maximum(0.0, np.maximum(top[:, None], top[None, :]) - np.minimum(bottom[:, None], bottom[None, :]))
        d2 = dx * dx + dy * dy
        return dx, dy, d2

    @staticmethod
    def compute_anchor_source_weights(elements: Sequence[VisualElement]) -> np.ndarray:
        """Computes Dirichlet source-gating weights m_i in [0, 1].
        Textual labels and headers receive m_i = 1.0 (act as semantic heat sources),
        while purely numeric values/currencies/areas receive m_i = 0.0 (act as pure receivers)
        so value cells absorb label context along multi-hop table rows/columns without
        diluting or blocking propagation with generic numeric embeddings.
        """
        n = len(elements)
        weights = np.ones(n, dtype=np.float32)
        for i, el in enumerate(elements):
            txt = el.text.strip()
            if not txt:
                weights[i] = 0.0
                continue
            # Check if element is primarily a pure value (currency, area, number, date)
            alpha_chars = sum(1 for c in txt if c.isalpha())
            digit_chars = sum(1 for c in txt if c.isdigit())
            if digit_chars > 0 and alpha_chars <= 3:
                weights[i] = 0.0
            elif bool(UniversalTypeParser.RE_CURRENCY.search(txt)) and alpha_chars <= 6:
                weights[i] = 0.0
            elif bool(UniversalTypeParser.RE_AREA.search(txt)) and alpha_chars <= 4:
                weights[i] = 0.0
            else:
                weights[i] = 1.0
        return weights

    def build_topology(self, elements: Sequence[VisualElement]) -> BoxGabrielTopology:
        """Constructs the planar Box-Aware Gabriel Graph (GG_box) and topological reading order."""
        n = len(elements)
        if n == 0:
            return BoxGabrielTopology(0, [], [], 20.0, 5.0, 80.0, [])

        boxes = [e.bbox for e in elements]
        heights = np.array([max(1.0, b.height) for b in boxes], dtype=np.float32)
        h_med = float(np.median(heights))
        sigma_perp = max(1.0, self.sigma_perp_ratio * h_med)
        sigma_parallel = max(10.0, self.sigma_parallel_ratio * h_med)

        if n == 1:
            return BoxGabrielTopology(1, [], [], h_med, sigma_perp, sigma_parallel, [0])

        dx_mat, dy_mat, d2_mat = self.compute_pairwise_edge_gaps(boxes)

        # Phase 2: Planar 2D Delaunay candidate edges (with collinear fallback)
        centers = np.array([[b.center_x, b.center_y] for b in boxes], dtype=np.float64)
        delaunay_edge_set: Set[Tuple[int, int]] = set()
        opposite_vertices: Dict[Tuple[int, int], List[int]] = {}
        adj_delaunay: Dict[int, Set[int]] = {i: set() for i in range(n)}

        use_complete_candidates = (n <= 4)
        if not use_complete_candidates:
            try:
                # Joggle slightly if points are strictly collinear (QJ option)
                tri = Delaunay(centers, qhull_options="QJ")
                for simplex in tri.simplices:
                    u, v, w = int(simplex[0]), int(simplex[1]), int(simplex[2])
                    for a, b, opp in ((u, v, w), (v, w, u), (u, w, v)):
                        edge = (min(a, b), max(a, b))
                        delaunay_edge_set.add(edge)
                        opposite_vertices.setdefault(edge, []).append(opp)
                        adj_delaunay[a].add(b)
                        adj_delaunay[b].add(a)
            except Exception:
                use_complete_candidates = True

        if use_complete_candidates:
            for i in range(n):
                for j in range(i + 1, n):
                    edge = (i, j)
                    delaunay_edge_set.add(edge)
                    adj_delaunay[i].add(j)
                    adj_delaunay[j].add(i)

        delaunay_edges = sorted(delaunay_edge_set)

        # Phase 3: Box-Aware Gabriel Filtering on Edge Distance Metric (Vectorized O(M) on Delaunay 1-ring)
        # Reject edge (u, v) if there exists a witness node w in the Delaunay 1-ring such that:
        # d_edge^2(B_u, B_v) > d_edge^2(B_u, B_w) + d_edge^2(B_v, B_w) - eps
        gabriel_edges: List[Tuple[int, int]] = []
        for u, v in delaunay_edges:
            d2_uv = float(d2_mat[u, v])
            witness_list = list((adj_delaunay[u] | adj_delaunay[v]) - {u, v})
            if not witness_list:
                gabriel_edges.append((u, v))
                continue

            w_idx = np.array(witness_list, dtype=np.int32)
            d2_uw = d2_mat[u, w_idx]
            d2_vw = d2_mat[v, w_idx]
            d2_sum = d2_uw + d2_vw

            is_diagonal = (dx_mat[u, v] > 0.0 and dy_mat[u, v] > 0.0)
            if is_diagonal:
                # In a 2x2 orthogonal table grid, diagonal distance^2 == dx^2 + dy^2 (exact pi/2 right angle)
                if np.any(d2_uv >= d2_sum - 1e-4):
                    continue
            else:
                # For axis-aligned edges (dx == 0 or dy == 0), only reject if a witness lies strictly between u and v along the same axis
                same_axis_w = ((dx_mat[u, v] == 0.0) & (dx_mat[u, w_idx] == 0.0) & (dx_mat[v, w_idx] == 0.0)) | (
                    (dy_mat[u, v] == 0.0) & (dy_mat[u, w_idx] == 0.0) & (dy_mat[v, w_idx] == 0.0)
                )
                valid_w = same_axis_w & (d2_uw > 0.0) & (d2_vw > 0.0)
                if np.any(valid_w & (d2_uv > d2_sum + 1e-4)):
                    continue

            gabriel_edges.append((u, v))

        reading_order = self._compute_kahn_reading_order(boxes, gabriel_edges, dx_mat, dy_mat)

        return BoxGabrielTopology(
            num_nodes=n,
            delaunay_edges=delaunay_edges,
            gabriel_edges=gabriel_edges,
            median_height=h_med,
            sigma_perp=sigma_perp,
            sigma_parallel=sigma_parallel,
            reading_order=reading_order,
        )

    @staticmethod
    def _compute_kahn_reading_order(
        boxes: Sequence[BoundingBox],
        gabriel_edges: Sequence[Tuple[int, int]],
        dx_mat: np.ndarray,
        dy_mat: np.ndarray,
    ) -> List[int]:
        """Reconstructs deterministic 1D Western reading order via Kahn's topological sort on GG_box."""
        n = len(boxes)
        adj: Dict[int, List[int]] = {i: [] for i in range(n)}
        in_degree = [0] * n

        for u, v in gabriel_edges:
            bu, bv = boxes[u], boxes[v]
            # Same line horizontal progression (vertical projections overlap)
            if dy_mat[u, v] == 0.0:
                if (bu.center_x, bu.center_y) <= (bv.center_x, bv.center_y):
                    adj[u].append(v)
                    in_degree[v] += 1
                else:
                    adj[v].append(u)
                    in_degree[u] += 1
            else:
                # Vertical progression top-to-bottom
                if (bu.center_y, bu.center_x) <= (bv.center_y, bv.center_x):
                    adj[u].append(v)
                    in_degree[v] += 1
                else:
                    adj[v].append(u)
                    in_degree[u] += 1

        # Priority queue tie-breaking by visual (top, left)
        ready = sorted(
            [i for i in range(n) if in_degree[i] == 0],
            key=lambda idx: (round(boxes[idx].top / 8.0), boxes[idx].left),
        )
        order: List[int] = []
        visited = [False] * n

        while ready:
            curr = ready.pop(0)
            if visited[curr]:
                continue
            visited[curr] = True
            order.append(curr)
            for nxt in adj[curr]:
                in_degree[nxt] -= 1
                if in_degree[nxt] == 0 and not visited[nxt]:
                    ready.append(nxt)
            ready.sort(key=lambda idx: (round(boxes[idx].top / 8.0), boxes[idx].left))

        # Append any remaining nodes if cycles occurred
        if len(order) < n:
            remaining = [i for i in range(n) if not visited[i]]
            remaining.sort(key=lambda idx: (boxes[idx].top, boxes[idx].left))
            order.extend(remaining)

        return order

    def build_anisotropic_shifted_laplacians(
        self,
        elements: Sequence[VisualElement],
        topology: Optional[BoxGabrielTopology] = None,
    ) -> Tuple[np.ndarray, np.ndarray, BoxGabrielTopology]:
        """Constructs the shifted symmetric normalized anisotropic Laplacians:
        L_tilde_x = L_x - I = - D_x^{-1/2} W^{(x)} D_x^{-1/2}
        L_tilde_y = L_y - I = - D_y^{-1/2} W^{(y)} D_y^{-1/2}
        """
        topo = topology or self.build_topology(elements)
        n = topo.num_nodes
        if n == 0:
            empty = np.zeros((0, 0), dtype=np.float32)
            return empty, empty, topo

        boxes = [e.bbox for e in elements]
        dx_mat, dy_mat, _ = self.compute_pairwise_edge_gaps(boxes)

        W_x = np.zeros((n, n), dtype=np.float32)
        W_y = np.zeros((n, n), dtype=np.float32)

        inv_2sigma_par2 = 1.0 / (2.0 * (topo.sigma_parallel ** 2))
        inv_2sigma_perp2 = 1.0 / (2.0 * (topo.sigma_perp ** 2))

        for u, v in topo.gabriel_edges:
            dx2 = float(dx_mat[u, v] ** 2)
            dy2 = float(dy_mat[u, v] ** 2)

            wx = math.exp(-dx2 * inv_2sigma_par2 - dy2 * inv_2sigma_perp2)
            wy = math.exp(-dy2 * inv_2sigma_par2 - dx2 * inv_2sigma_perp2)

            if wx >= self.weight_cutoff:
                W_x[u, v] = wx
                W_x[v, u] = wx
            if wy >= self.weight_cutoff:
                W_y[u, v] = wy
                W_y[v, u] = wy

        L_tilde_x = self._compute_shifted_laplacian(W_x)
        L_tilde_y = self._compute_shifted_laplacian(W_y)
        return L_tilde_x, L_tilde_y, topo

    @staticmethod
    def _compute_shifted_laplacian(W: np.ndarray) -> csr_matrix:
        """Computes sparse CSR L_tilde = L - I = - D^{-1/2} W D^{-1/2} with spectrum in [-1, 1].
        Isolated nodes (deg == 0) have L_ii = 0 -> L_tilde_ii = -1 so e^{-t L} X_0 = X_0.
        """
        n = W.shape[0]
        deg = np.sum(W, axis=1)
        inv_sqrt_deg = np.zeros(n, dtype=np.float32)
        mask = deg > 1e-8
        inv_sqrt_deg[mask] = 1.0 / np.sqrt(deg[mask])

        L_tilde = -(inv_sqrt_deg[:, None] * W * inv_sqrt_deg[None, :])
        # For isolated nodes (deg == 0), L_ii = 0, so L_tilde_ii = 0 - 1 = -1
        isolated = ~mask
        if np.any(isolated):
            idx = np.where(isolated)[0]
            L_tilde[idx, idx] = -1.0
        return csr_matrix(L_tilde, dtype=np.float32)

    @staticmethod
    def chebyshev_heat_diffusion(
        L_tilde: np.ndarray,
        X_source: np.ndarray,
        coeffs: np.ndarray,
    ) -> np.ndarray:
        """Evaluates e^{-t L} X_source via 3-term Chebyshev recurrence T_k(L_tilde) X_source."""
        if X_source.shape[0] == 0:
            return X_source.copy()

        order = len(coeffs) - 1
        T_prev2 = X_source
        Z = coeffs[0] * T_prev2

        if order >= 1:
            T_prev1 = L_tilde @ X_source
            Z = Z + coeffs[1] * T_prev1

            for k in range(2, order + 1):
                T_curr = 2.0 * (L_tilde @ T_prev1) - T_prev2
                Z = Z + coeffs[k] * T_curr
                T_prev2 = T_prev1
                T_prev1 = T_curr

        return Z

    def diffuse(
        self,
        elements: Sequence[VisualElement],
        embeddings: np.ndarray,
        use_source_gating: bool = True,
    ) -> AnisotropicSpectralState:
        """Executes full 5-phase Box-Gabriel + Bessel-Chebyshev anisotropic spectral diffusion."""
        L_tilde_x, L_tilde_y, topo = self.build_anisotropic_shifted_laplacians(elements)
        X_0 = np.asarray(embeddings, dtype=np.float32)
        n = len(elements)

        if n == 0:
            empty = np.zeros((0, X_0.shape[1] if X_0.ndim == 2 else 256), dtype=np.float32)
            return AnisotropicSpectralState(topo, empty, empty, empty, empty, np.zeros(0, dtype=np.float32))

        source_weights = (
            self.compute_anchor_source_weights(elements)
            if use_source_gating
            else np.ones(n, dtype=np.float32)
        )
        X_source = source_weights[:, None] * X_0

        Z_x = self.chebyshev_heat_diffusion(L_tilde_x, X_source, self._coeffs_x)
        Z_y = self.chebyshev_heat_diffusion(L_tilde_y, X_source, self._coeffs_y)

        # Normalize rows to unit length where non-zero
        Z_x_norm = self._l2_normalize_rows(Z_x, fallback=X_0)
        Z_y_norm = self._l2_normalize_rows(Z_y, fallback=X_0)
        X_0_norm = self._l2_normalize_rows(X_0, fallback=X_0)

        Z_multiway = np.concatenate([X_0_norm, Z_x_norm, Z_y_norm], axis=1)

        return AnisotropicSpectralState(
            topology=topo,
            X_initial=X_0_norm,
            Z_horizontal=Z_x_norm,
            Z_vertical=Z_y_norm,
            Z_multiway=Z_multiway,
            source_weights=source_weights,
        )

    @staticmethod
    def score_cell_resonance(
        state: AnisotropicSpectralState,
        candidate_idx: int,
        row_query_vec: Optional[np.ndarray] = None,
        col_query_vec: Optional[np.ndarray] = None,
    ) -> float:
        """Computes decoupled bilinear axial resonance S(i | q_row, q_col) in [0.0, 1.0]."""
        score = 0.0
        terms = 0

        if row_query_vec is not None:
            q_r = row_query_vec / max(1e-8, float(np.linalg.norm(row_query_vec)))
            cos_r = float(np.dot(state.Z_horizontal[candidate_idx], q_r))
            score += max(0.0, min(1.0, (cos_r + 1.0) / 2.0))
            terms += 1

        if col_query_vec is not None:
            q_c = col_query_vec / max(1e-8, float(np.linalg.norm(col_query_vec)))
            cos_c = float(np.dot(state.Z_vertical[candidate_idx], q_c))
            score += max(0.0, min(1.0, (cos_c + 1.0) / 2.0))
            terms += 1

        return score / max(1, terms)

    @staticmethod
    def _l2_normalize_rows(mat: np.ndarray, fallback: np.ndarray) -> np.ndarray:
        norms = np.linalg.norm(mat, axis=1, keepdims=True)
        out = np.where(norms > 1e-7, mat / np.maximum(norms, 1e-7), fallback)
        return out.astype(np.float32)


class SpatialLayoutEngine:
    """Calculates geometric spatial affinity between visual elements."""

    def __init__(
        self,
        horizontal_weight: float = 1.0,
        vertical_weight: float = 1.6,
        decay_distance: float = 300.0,
        use_box_gabriel: bool = True,
    ):
        self.horizontal_weight = horizontal_weight
        self.vertical_weight = vertical_weight
        self.decay_distance = decay_distance
        self.use_box_gabriel = use_box_gabriel
        self.spectral_engine = BoxGabrielSpectralEngine()

    def compute_proximity_score(
        self,
        anchor: BoundingBox,
        candidate: BoundingBox,
    ) -> float:
        """Computes exponential decay spatial score in [0.0, 1.0].
        Favors elements that are horizontally adjacent to the right or directly underneath.
        Uses orthogonal edge distances (delta_x, delta_y) alongside directional reading flow.
        """
        edge_dx, edge_dy = anchor.orthogonal_edge_gaps(candidate)
        center_dx = candidate.center_x - anchor.center_x
        center_dy = candidate.center_y - anchor.center_y

        # Western reading order: Right (+dx) and Below (+dy) are standard
        cost_x = edge_dx * self.horizontal_weight
        if center_dx < -20:  # Candidate is significantly to the left of the anchor
            cost_x = max(cost_x, abs(center_dx) * self.horizontal_weight) * 1.4

        if center_dy >= -5:
            # Penalize vertical row jumps sharply when horizontally displaced (anisotropic row fidelity)
            anisotropic_row_penalty = 2.2 if (edge_dx > 0 and edge_dy > 0) else 1.0
            cost_y = edge_dy * self.vertical_weight * anisotropic_row_penalty
        else:
            # Candidate is above the anchor
            cost_y = max(edge_dy, abs(center_dy)) * (self.vertical_weight * 2.0)

        effective_dist = math.hypot(cost_x, cost_y)
        return float(math.exp(-effective_dist / self.decay_distance))

    def find_nearest_label(
        self,
        candidate: VisualElement,
        label_elements: List[VisualElement],
        max_distance: float = 400.0,
    ) -> Tuple[Optional[VisualElement], float]:
        """Finds the most plausible label element associated with this candidate value."""
        best_label: Optional[VisualElement] = None
        best_score = 0.0

        for lbl in label_elements:
            if lbl.id == candidate.id:
                continue

            # Candidate should ideally be right of or below label
            dy = candidate.bbox.center_y - lbl.bbox.center_y

            # If candidate is wildly above label (> 50px higher), reject as label
            if dy < -50:
                continue

            dist = lbl.bbox.edge_distance(candidate.bbox)
            if dist > max_distance:
                continue

            score = self.compute_proximity_score(lbl.bbox, candidate.bbox)
            if score > best_score:
                best_score = score
                best_label = lbl

        return best_label, best_score

    def cluster_into_cards(
        self,
        elements: List[VisualElement],
        vertical_gap_threshold: float = 80.0,
    ) -> List[List[VisualElement]]:
        """Groups visual elements into distinct visual cards based on vertical bounding clusters."""
        if not elements:
            return []

        sorted_elements = sorted(elements, key=lambda e: (e.bbox.top, e.bbox.left))
        clusters: List[List[VisualElement]] = []
        current_cluster: List[VisualElement] = [sorted_elements[0]]

        for el in sorted_elements[1:]:
            prev = current_cluster[-1]
            # Check vertical separation
            if el.bbox.top - prev.bbox.bottom > vertical_gap_threshold:
                clusters.append(current_cluster)
                current_cluster = [el]
            else:
                current_cluster.append(el)

        if current_cluster:
            clusters.append(current_cluster)

        return clusters
