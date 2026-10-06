# ACRE-MF v0.1: Limitations & Validity Boundaries

## 1. Physical Environment vs Simulation Parity

While `mineflayer_bridge/bridge.js` provides live connectivity to Minecraft servers, our evaluation protocol relied on the deterministic `InProcessVoxelSimulator` for CI speed and exact seed reproducibility.
- **Limitation**: Real server packet jitter, chunk unloading, and mob entity AI interactions were not simulated.
- **Validity Boundary**: Results hold strictly for deterministic voxel spatial extraction and crafting topologies.

---

## 2. Horizon and Spatial Exploration Bounds

In the current canonical catalog:
- The bot perception horizon is bounded to a Chebyshev radius $R = 12$ voxels.
- Long-range exploration across ungenerated biomes ($> 100$ blocks) was not evaluated.
- Candidate action sets were bounded to the nearest distinct voxels and active inventory recipes ($|\mathcal{A}| \le 12$). In unbounded open worlds with hundreds of candidate recipes, action proposal ranking requires additional heuristic filtering.

---

## 3. Skill Generalization Depth

In Track D (Skill Composition), Skill Contracts v2 successfully composed primitive skills (Gather $\to$ Transform $\to$ Place).
- **Limitation**: Skill parameterization was tested on 2-tier and 3-tier hierarchies. Deeper hierarchies (e.g. Iron $\to$ Redstone $\to$ Automated Farm) were not evaluated.
- **Negative Transfer**: Remapped transfer demonstrated fast recovery on isomorphic mappings, but non-isomorphic topological shifts (e.g. inverted recipe graph where outputs require more than inputs) remain challenging.

---

## 4. Multi-Agent & Adversarial Dynamics

The benchmark strictly evaluates single-bot survival and causal discovery. Multi-agent negotiation, hostile mob evasion, and adversarial resource contention were out of scope for v0.1.
