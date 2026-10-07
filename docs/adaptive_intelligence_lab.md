# ACRE Adaptive Intelligence Lab v0.1

ACRE-AIL investigates a strict division of labor: unsupervised learning discovers candidate structure, anomaly detection identifies unusual records, retrieval finds related evidence, bandits learn intervention utility, drift detection identifies change, and ACRE decides what matters now. Reality or authoritative tools remain the source of verification.

The local-first stack uses shared `AdaptiveRecord` and `DiscoveredPattern` contracts, an in-memory collection store, a provider-neutral 256-dimensional local hashing embedding, filtered cosine search, keyword and hybrid retrieval, MiniBatch K-Means, hierarchical clustering, HDBSCAN, Isolation Forest, LinUCB, epsilon-greedy, active source selection, and Page-Hinkley drift detection.

Truth boundaries:

- discovered correlation is not verified causal knowledge;
- anomaly is not importance;
- cluster membership has no automatic semantic label;
- retrieval similarity is not factual support;
- behavior is not automatically a preference;
- feedback changes learning signals, not verified state.

Dashboard pages live under `/adaptive-lab/{discovery,anomalies,preferences,active-learning,drift,retrieval,attention}`. Research artifacts are preserved under `results/adaptive_intelligence/` with configs, manifests, metrics, failure analysis, plot data, and traces.

API foundations:

- `POST /v1/anomaly`
- `POST /v1/embeddings`, `/v1/embeddings/upsert`, `/v1/embeddings/search`
- `POST /v1/rag/search`, `/v1/rag/decide`
- `POST /v1/clusters`, `/v1/regimes`, `/v1/drift`, `/v1/discover`
- `POST /v1/feedback`
- the existing `POST /v1/attention`, now accepting adaptive relevance and urgency signals without treating anomaly alone as attention.

Run the integrated study with:

```powershell
.\.venv-dp\Scripts\python.exe -m src.acre.adaptive_lab.experiment
```
