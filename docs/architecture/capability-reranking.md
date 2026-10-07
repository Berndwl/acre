# Capability reranking

Capability reranking is an experimental internal stage. It may reorder a bounded set of already policy-safe candidates; it cannot authorize, construct, or execute an action.

```text
workspace + scope + operation + risk filters
  → lexical/Nomic hybrid retrieval (top N)
  → cheap ambiguity check
  → optional BAAI/bge-reranker-base cross-encoder
  → bounded final K
  → ACRE decision
  → execution
  → independent verification
```

The invariant is `rerank output ⊆ hard-filtered retrieval input`. Capability IDs are stable and output from the provider is validated for duplicates and unknown IDs. On timeout, unavailable model, malformed output, or provider error, discovery immediately truncates the original hybrid order. It never falls back to the whole registry.

The provider is lazy and keep-warm. One query and its candidate texts are scored in batches. Candidate text contains only public metadata: ID, name, description, domain, entities, operation class, semantic roles, tags, and bounded examples. Credentials, callback source, executor configuration, and benchmark labels are excluded.

Three modes exist internally: `OFF`, `ALWAYS`, and `CONDITIONAL`. They are not new public API operations. The conditional gate uses relative margins and lexical/semantic rank agreement; it does not call another model and does not interpret raw cosine similarity as calibrated confidence.

The v0.1 frozen experiment found that the tested reranker hurt aggregate Recall@8 and added substantial CPU latency. Therefore the production default is `OFF`; the implementation and trace remain available for controlled experiments.

For reproduction, install `requirements-reranking-v01.txt`, place revision `2cfc18c9415c912f9d8155881c133215df768a70` of `BAAI/bge-reranker-base` in `models/bge-reranker-base` (or set `ACRE_RERANK_MODEL_PATH`), and run the three `scripts/run_capability_reranking_*_v01.py` programs. Model binaries are intentionally ignored by Git.

Trace events are `CAPABILITY_RERANK_EVALUATED`, `CAPABILITY_RERANK_SKIPPED`, `CAPABILITY_RERANK_STARTED`, `CAPABILITY_RERANK_COMPLETED`, and `CAPABILITY_RERANK_FAILED`. They contain concise diagnostics, never hidden reasoning.
