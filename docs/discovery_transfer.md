# Frozen Discovery Transfer

After selecting the generic feature-normalize-and-cluster pipeline, its clustering logic is frozen. Domain adapters may emit different numeric features, but may not tune the clustering algorithm separately for ACRE, RL, and CS2 traces.

The transfer verdict is one of `TRANSFER_SUPPORTED`, `PARTIAL_TRANSFER`, `DOMAIN_SPECIFIC`, or `NO_BENEFIT`. A domain without real traces remains blocked and does not count as evidence. Until RL transitions and a real CS2 demo are present, the v0.1 transfer result is domain-specific/inconclusive rather than transferred.

Trajectory clustering may later emit candidate skill families, but it cannot compile them into executable skills without independent verification.
