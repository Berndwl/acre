# ACRE-AIL v0.2 API readiness

| API | Classification | Evidence |
|---|---|---|
| `/v1/anomaly` | PARK | Anomaly-only produced 399 false alerts at 500 events/day and added no value after ACRE relevance. Keep only as an experimental candidate signal. |
| `/v1/embeddings` | BETA | Deterministic, local and tested, but the hashing provider has not been benchmarked against production corpora. |
| `/v1/embeddings/search` | BETA | Filtering, namespaces and provenance work locally; relevance was evaluated only synthetically. |
| `/v1/rag/search` | BETA | Keyword, embedding and hybrid retrieval are stable, but hard-set differences remain small. |
| `/v1/rag/decide` | BETA | Correct stale/conflict/missing-evidence abstention in 250 seeded tasks; external datasets are still needed. |
| `/v1/retrieve-next` | BETA | Active retrieval used 64.4% fewer sources at equal task accuracy across five seeds and holdout. |
| `/v1/clusters` | PARK | No downstream attention improvement. |
| `/v1/regimes` | PARK | Candidate structure did not earn a product role. Semantic labels remain null. |
| `/v1/drift` | EXPERIMENTAL | Confirmation reduced false rewrites from 15 to 10 but retained 99 false alarms and added latency. |
| `/v1/attention` | BETA | Relevance gating strongly reduced interruptions, but recall/precision trade-offs require deployment tuning. |
| `/v1/feedback` | EXPERIMENTAL | Feedback is stored as an ambiguous learning signal and never preference truth. |
| `/v1/discover` | RESEARCH_ONLY | Discovery output remains `DISCOVERED_UNVERIFIED` and has no measured product contribution. |

The evidence currently supports an emerging ACRE Search/RAG/Attention surface. ACRE Adapt remains experimental, and ACRE Discover is parked for product work.

API relationships:

```text
/anomaly       -> candidate unusualness
/drift         -> candidate distribution change
/clusters      -> candidate latent structure
/retrieve-next -> next information source
/rag/decide    -> sufficiency, conflict, freshness, abstention
/attention     -> intervention relevance
/feedback      -> outcome and policy-learning signal
```
