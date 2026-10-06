# Unsupervised Regime Discovery

The feature generator produces normal operation, resource exhaustion, stale state, world shift, sensor noise, policy failure, prediction mismatch, and rare outlier traces. Evaluator labels travel on a separate return path and are not supplied to discovery.

Two representations are frozen: standardized structured features and a fixed nonlinear projection. The same K-Means, average-link agglomerative, and established `hdbscan` implementation operate on both. A transparent mutual-reachability fallback keeps dependency-free use possible, but such a fallback does not satisfy the external-HDBSCAN completion gate.

Evaluation reports adjusted Rand index, perturbation stability, outlier F1, experiments until mechanism identification, and false regime promotions. ARI is diagnostic; decision usefulness is the primary concern. No cluster receives a semantic or causal label automatically.

The U0 control uses no discovery. U1–U3 expose membership and feature summaries to the investigation layer. A lower experiment count can support usefulness, but never establishes that the cluster itself is causal.
