# ACRE-AIL v0.1 results

The seeded 365-day run generated 3,096 unlabeled digital records. Separate 30-, 90-, and 365-day manifests are preserved. Hidden regimes were evaluator-only and absent from discovery features.

1. **Decision-useful contexts?** Weakly. The best hidden-regime alignment was 0.185, so discovered contexts are candidates, not reliable semantic regimes.
2. **Best clustering method?** Hierarchical clustering on structured features led overall (alignment 0.185). MiniBatch K-Means led on hybrid features (0.146); HDBSCAN trailed there (0.041).
3. **Hierarchical value?** It added value for structured features, but not for hybrid or embedding-only representations. Coarse-to-fine downstream value remains unproven.
4. **Anomaly usefulness?** Isolation Forest alone created noise. It is useful only as a candidate generator.
5. **Does ACRE suppress irrelevant anomalies?** Yes: relevance filtering removed false alerts while preserving the anomaly detector's important-event recall.
6. **Can bandits reduce interruptions?** The contextual policy reduced regret substantially; interruption reduction depends on the explicit ACRE relevance gate and is reported separately from utility.
7. **Preference learning after change?** Not established. The run exposes a drift-sensitive policy, but this milestone does not justify calling clicks stable preferences.
8. **Active acquisition cost?** Yes. It matched fetch-all decision accuracy with fewer queries.
9. **How much less fetched?** 357 versus 960 source queries: 62.8% fewer.
10. **Does drift detection reduce stale errors?** Mixed. Page-Hinkley detected the schedule shift, but false alarms and post-shift error remain important limitations.
11. **Embedding versus keyword?** Tied on the small controlled retrieval set.
12. **Hybrid versus embedding-only?** No accuracy gain on this easy set.
13. **ACRE-RAG versus top-k?** It adds correct abstention for conflict and stale-only evidence; the simple query-accuracy benchmark was tied.
14. **Fewer documents/tokens?** Yes: 9 versus 15 documents, a 40% reduction in the evaluated queries.
15. **Correct abstention?** Yes for preserved conflict and stale-document cases.
16. **Largest contribution?** Active retrieval produced the clearest efficiency gain; ACRE relevance produced the clearest alert-precision gain.
17. **No measurable value?** Clustering made no contribution to the integrated attention score, hybrid retrieval tied the simpler baselines, and removing anomaly detection improved the chosen composite score. Those modules need harder data or better integration before product use.
18. **Core change justified?** No. All work fits service, adapter, and research layers; the frozen ACRE core remains unchanged.

These are controlled synthetic results, not claims about production users. Full machine-readable results are in `results/adaptive_intelligence/integrated/metrics.json`.
