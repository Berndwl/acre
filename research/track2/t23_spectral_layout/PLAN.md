# Track 2 (`t23_spectral_layout`) — Experimental Plan

## 1. Objective & Scope
Validate **Direction #23 (H5 Follow-up)**: *Geometrische Graafmodellering en Anisotrope Spectrale Diffusie voor Ruimtelijke Lay-outanalyse* (Deep Research Prompt 5).

This track evaluates a parameter-free, closed-form geometric and spectral pipeline on 2D bounding boxes $B_i = (x_i, y_i, w_i, h_i)$ and $d=256$ local embeddings:
1. **Box-Aware Gabriel Graph ($GG_{\text{box}}$) vs. Delaunay ($DT$), Relative Neighborhood ($RNG$), and $k$-NN:**
   - Evaluates orthogonal table edge recall, diagonal cross-edge rejection ($\pi/2$ circle theorem on edge gaps $\Delta x_{ij}, \Delta y_{ij}$), and form label-to-value recall across wide column gutters.
2. **Bessel-Chebyshev Heat Kernel Approximation ($e^{-tL}$ via Jacobi-Anger expansion):**
   - Verifies uniform spectral approximation accuracy of $K=3$ Chebyshev recurrence against exact matrix exponential $U e^{-t\Lambda} U^\top$ on $\lambda \in [0, 2]$.
3. **Anisotropic Decoupled Diffusion ($L_x, L_y$) & Table Permutation Equivariance:**
   - Evaluates invoice and financial table disambiguation (e.g., `"Totaal Excl. BTW"` vs `"Totaal Incl. BTW"` and multi-row/multi-column grids) comparing Global Document Pool, Isotropic Graph Diffusion ($L_{\text{iso}}$), and Anisotropic Multi-Way Bessel-Chebyshev Diffusion ($[X_0 \parallel Z_x \parallel Z_y]$).
   - Verifies 100% equivariance under row/cell coordinate permutations and DOM order shuffling.
4. **Sub-4ms CPU Latency & Kahn Reading-Order Invariance:**
   - Benchmarks end-to-end execution latency for $N=200$ DOM elements ($d=256$) on CPU.
