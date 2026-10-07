# ACRE-AIL v0.2 results

## Scope and validity

The frozen v0.1 baseline was recorded before v0.2 evaluation. Five seeds were used for retrieval, RAG, attention, bandits and drift, with separate held-out project/source configurations. The hard evaluation contains 300 retrieval tasks, 250 RAG tasks, attention streams at 100/500/1,000 events per day, eight drift patterns, and an extended 365-day pipeline. A real generative LLM provider was unavailable; `LLM_SELECT` is explicitly recorded as a local semantic-selection proxy.

Required verdicts:

- `ACTIVE_RETRIEVAL_SUPPORTED`
- `NO_INCREMENTAL_ANOMALY_VALUE`
- `CLUSTERING_NOT_CURRENTLY_PRODUCT_JUSTIFIED`
- `CONSERVATIVE_DRIFT_REDUCES_FALSE_REWRITES_BUT_ADDS_LATENCY`
- `ACRE_RAG_SUPPORTED` on this controlled hard synthetic benchmark

## Direct answers

1. **Does active retrieval still reduce queries?** Yes: 3.38 versus 9.50 sources per task.
2. **Reduction percentage?** 64.4%.
3. **Accuracy preserved?** Yes. ACRE active and fetch-all both achieved 86.0% task accuracy; holdout accuracy was 84.3% for both.
4. **Early stopping?** 86.0% of primary tasks and 84.3% of holdout tasks.
5. **Does cost-aware outperform relevance-only?** No. Accuracy, queries and cost were identical; no incremental benefit was measured.
6. **Does ACRE-RAG improve correctness?** Yes in this synthetic set: 100% including correct abstention versus 27.6–30.8% for forced-answer baselines.
7. **Only efficiency/abstention?** The measured correctness gain comes primarily from abstaining on unanswerable cases. ACRE-RAG also used 400 documents versus 750–1,250.
8. **Stale-evidence errors?** Zero for ACRE-RAG; 50 for each forced-answer baseline.
9. **Unresolved conflicts?** Zero for ACRE-RAG; 50 per forced-answer baseline.
10. **Incremental anomaly value after relevance?** No. Adding anomaly reduced recall rather than improving the relevance/bandit policy.
11. **Does direct anomaly hurt?** Yes. At 500 events/day it produced 399 false alerts, 0.5% precision and only 3.6% recall.
12. **Is the contextual bandit useful across seeds?** Mixed. It was stable and reduced interruptions, but had worse regret and utility than static in the standalone bandit benchmark.
13. **Interruptions reduced?** Yes: mean 273.8 versus 352.6 for static across five seeds.
14. **Important-event recall preserved?** No. Bandit + ACRE recall was 12.5% versus 28.6% for ACRE relevance alone. This remains a tuning blocker.
15. **Does drift confirmation reduce false alarms?** Yes: 134 to 99; still too noisy for automatic persistent adaptation.
16. **Added latency?** Mean confirmation latency increased from 1.6 to 4.6 days: +3.0 days.
17. **False policy rewrites prevented?** Five, reducing 15 to 10.
18. **Does clustering improve a downstream metric?** No; measured incremental precision and recall were both zero.
19. **Park clustering?** Yes for the current product path. Preserve it as research-only candidate discovery.
20. **Largest measurable value?** Active retrieval: equal accuracy with 64.4% fewer source queries.
21. **Zero measurable value?** Clustering and cost-aware scoring beyond relevance/authority ordering.
22. **Which component hurts?** Direct anomaly intervention and anomaly intersection after ACRE relevance; both lose useful recall.
23. **Core change justified?** No. Service, policy, dataset and adapter changes were sufficient.
24. **Product-ready APIs?** None are promoted to fully product-ready from synthetic evidence alone. Search, RAG, retrieve-next and attention are BETA.
25. **Which remain experimental?** Drift and feedback are experimental; anomaly/clusters/regimes are parked; discover remains research-only.
26. **Proceed to active-perception research?** Yes as a motivated hypothesis. The 64.4% retrieval reduction justifies a browser/computer-use experiment, not a product claim.

## Interpretation

The evidence supports active, early-stopping retrieval and explicit evidence sufficiency. It does not support automatic trust in anomaly, cluster or raw drift signals. Conservative drift confirmation reduces policy damage but remains noisy. Attention needs a better recall/precision frontier before production use.

Machine-readable results are in `results/adaptive_intelligence_v02/integrated/full_results.json`; API classifications are in `docs/acre_ail_v02_api_readiness.md`.
