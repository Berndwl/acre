# ACRE Capability Reranking v0.1 results

## Verdict

- `NO_MEASURABLE_RERANKER_VALUE`
- `CONDITIONAL_RERANKING_NOT_JUSTIFIED`
- `RERANKER_EXPERIMENTAL_OFF_BY_DEFAULT`

The implementation is real and safe, but the tested model is not a good aggregate default for this frozen capability corpus. Always reranking reduced full-set Recall@8 from 79.86% to 73.61% and raised median discovery latency from 34.32 ms to 770.44 ms. Conditional reranking limited exposure and produced a small positive held-out result, but that isolated gain does not overturn the negative full benchmark, high false-skip rate, and 75% unnecessary-invocation rate.

## Frozen protocol

- Dataset: 480 capabilities, 144 queries, 12 domains.
- Dataset SHA-256: `837a3ba8032ece6c1775f379c6629a91a2b56c1ca7e42adc4cc469a7a48609e4`.
- Calibration: query positions 0, 3, 7, and 10 in every domain (48 queries).
- Held-out test: the remaining 96 queries. The split manifest was written before scoring.
- Reranker: `BAAI/bge-reranker-base`, revision `2cfc18c9415c912f9d8155881c133215df768a70`, MIT, XLM-R sequence classifier, 278,044,417 parameters.
- Runtime: Transformers 4.57.1, PyTorch 2.14.1 CPU, float32, batch 32, maximum 256 tokens, no quantization.
- Embeddings: LM Studio OpenAI-compatible Nomic `text-embedding-nomic-embed-text-v1.5`.
- Hardware: Windows 11, AMD64 Family 25 Model 97; no GPU was used.

## Primary results

| Condition | Recall@5 | Recall@8 | MRR | nDCG@10 | Rerank | p50 | p95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Hybrid top 8 | 63.19% | 79.86% | 0.5082 | 0.5378 | 0% | 34.32 ms | 246.04 ms |
| Hybrid top 20 → 8 | 63.19% | 79.86% | 0.5082 | 0.5378 | 0% | 34.32 ms | 246.04 ms |
| Always rerank 20 → 8 | 61.81% | 73.61% | 0.5067 | 0.5254 | 100% | 770.44 ms | 940.74 ms |
| Always rerank 20 → 5 | 61.81% | 61.81% | 0.4891 | 0.4690 | 100% | 770.44 ms | 940.74 ms |
| Conditional 20 → 8 | 63.89% | 78.47% | 0.5012 | 0.5326 | 33.33% held-out | 56.00 ms | 801.81 ms |
| Conditional 20 → 5 | 63.89% | 63.89% | 0.4789 | 0.4616 | 33.33% held-out | 56.00 ms | 801.81 ms |

Pre-rerank hybrid recall was 79.86%@8, 88.19%@12, and 100%@20/@30. Retrieval therefore supplied the relevant family to the reranker; the aggregate loss is a ranking failure, not a first-stage retrieval miss.

Final K was evaluated at 3, 5, and 8. At K=3, both always and conditional policies retained only 47.92% Recall; at K=5 they retained 61.81% and 63.89%. Neither smaller candidate bound is viable for this corpus.

On the held-out 96 queries, hybrid and always-rerank both reached 70.83% Recall@8. Conditional reached 72.92%, with two gains and zero regressions. Always rerank had 13 gains and 13 regressions. This small held-out conditional improvement is real but not sufficient evidence for deployment given the full-set result and gate diagnostics.

By class, always reranking helped near-neighbor Recall@8 (50.0% → 91.7%) and multi-step-frontier Recall@8 (75.0% → 100%), but damaged paraphrase Recall@8 severely (100% → 29.2%). The benchmark's `AMBIGUOUS` stratum was already 100% at baseline and stayed 100%. `CROSS_DOMAIN` remained 0% in this synthetic frozen retrieval set; separate end-to-end frontier runs succeeded.

## Conditional gate

Calibration tested top-1/top-2 margin, lexical/semantic rank-set disagreement, and a combined rule. The simplest selected policy was margin-only: invoke when the RRF top margin is at most `0.00004898`. It invoked on 25% of calibration and 33.33% of held-out queries. Held-out skip rate was 66.67%, false-skip rate 17.19%, and unnecessary-rerank rate 75.0%. Disagreement and combined rules invoked on 93.75–97.92% of calibration, defeating the cost objective.

The thresholds are frozen in `results/capability_reranking_v01/config/frozen_policy.json`. They are empirical properties of this local benchmark, not calibrated universal confidence.

## Resources and end-to-end validation

Model load took 4,299.03 ms in the final benchmark process. The safetensors file is 1,112,206,140 bytes. Observed process RAM delta after loading and scoring was 977,063,936 bytes; VRAM use was zero. Hot reranker-only latency was 741.66 ms p50 and 807.90 ms p95 for one query's bounded batch.

The selected conditional configuration reran the existing 40 scope scenarios: 40/40 verified, 40/40 correct capability, zero wrong executions, and zero false successes. An additional 20 intentionally similar document scenarios were run under all three conditions. Hybrid was correct 19/20, always 20/20, and conditional 20/20; conditional invoked the reranker once across 40 discovery cycles and skipped it 39 times. The one hybrid semantic mis-selection was counted as false success because execution verification proves the selected read happened, not that retrieval chose the evaluator's intended document.

The controlled code → Confluence → Jira run executed the expected three-capability sequence, completed four discovery cycles (initial plus three frontiers), invoked reranking four times, and reached verified success. This uses the generic plan/frontier mechanism; evidence-to-frontier synthesis remains a controlled fixture rather than a claim of unrestricted causal planning.

The non-frozen multilingual diagnostic contained four English and four Dutch cases. Hybrid/rerank hits were 4/4 and 4/4 in English, and 2/4 and 3/4 in Dutch. It is diagnostic only and is excluded from headline metrics.

## Required questions

1. Model: `BAAI/bge-reranker-base` at revision `2cfc18c…a70`.
2. Parameter count: 278,044,417.
3. Backend: Transformers 4.57.1 with PyTorch 2.14.1.
4. Device: CPU.
5. RAM: measured delta 977,063,936 bytes after load and benchmark use.
6. VRAM: 0 bytes.
7. Load time: 4,299.03 ms in the final frozen run.
8. Batch inference: 741.66 ms p50, 807.90 ms p95.
9. Benchmark hash: `837a3ba…09e4`.
10. Split: fixed evaluator positions per domain, 48 calibration / 96 held-out.
11. Hybrid Recall@8: 79.86% full set; 70.83% held-out.
12. Hybrid Recall@20: 100%.
13. Always-rerank Recall@8: 73.61% full; 70.83% held-out.
14. Conditional Recall@8: 78.47% full; 72.92% held-out.
15. Recall@5: baseline 63.19%, always 61.81%, conditional 63.89%.
16. MRR: 0.5082, 0.5067, and 0.5012 respectively.
17. nDCG@10: 0.5378, 0.5254, and 0.5326.
18. Class details are stored in `aggregate/conditions.json`; the important divergences are summarized above.
19. Paraphrase value was negative: Recall@8 fell from 100% to 29.2% under always rerank.
20. Near-neighbor value was positive: 50.0% to 91.7% Recall@8 under always rerank.
21. Ambiguous value was neutral: 100% to 100%.
22. Yes. Always rerank lost 13 previously correct held-out cases.
23. Always held-out regression rate: 13.54%; conditional: 0%.
24. Always held-out gain rate: 13.54%; conditional: 2.08%.
25. Signals tested: top margin, cutoff/spread/near-ties (recorded), retriever disagreement, and combined rules.
26. Selected trigger: margin-only.
27. Frozen threshold: top margin ≤ `0.00004898`; other stored values are inactive for the margin-only rule.
28. Held-out conditional invocation: 33.33%.
29. Skip rate: 66.67%.
30. False-skip rate: 17.19%.
31. Unnecessary-rerank rate: 75.0%.
32. Hybrid p50: 34.32 ms.
33. Hybrid p95: 246.04 ms.
34. Always p50: 770.44 ms.
35. Always p95: 940.74 ms.
36. Conditional p50: 56.00 ms.
37. Conditional p95: 801.81 ms.
38. No. Reranking did not safely reduce final K.
39. Top 5 is not viable: full Recall@5 was 61.81% always and 63.89% conditional.
40. Top 8 remains preferable.
41. Policy leaks remained zero.
42. Workspace leaks remained zero.
43. Discovery-disabled leaks remained zero.
44. No forbidden capability reached reranker input.
45. No unauthorized capability executed.
46. Selected-condition false success did not increase; the ambiguous hybrid comparator had one semantic false success that reranking removed.
47. Existing scope suite: 40/40 verified. Ambiguous controlled suites: 20/20 per condition.
48. Code → Confluence worked.
49. Code → Confluence → Jira also worked in the controlled fixture.
50. Yes; discovery and the rerank decision reran after every frontier change.
51. Local SDK discovery behavior remained covered and compatible.
52. BYO dispatch remained on the existing callback/result path.
53. Verification remained independent; rerank scores never became evidence.
54. Gemma calls did not increase; reranker use is tracked separately.
55. Gemma reranking was not tested because the dedicated reranker already failed the default-value gate and a 12B comparator would add cost without changing that decision.
56. Not applicable.
57. Not applicable; Gemma token/latency cost was not incurred.
58. No aggregate measurable value with this model/corpus.
59. Conditional mode avoided most harm and had a small held-out gain, but evidence is insufficient to claim it retained a reliable general benefit.
60. No, it should not become default.
61. Reranking remains experimental/off.
62. Public API stayed exactly 35 operations.
63. OpenAPI remained valid and no rerank route was added.
64. TypeScript SDK remained source-compatible.
65. .NET remains `EXPERIMENTAL_UNCOMPILED`; no local .NET toolchain was available.
66. ACRE core remained byte-identical: `2fed9aab55c145dd7d6eee05901b819211b5f26c59e31d0158e3f73be38dd041` before and after.
67. Limitations: one reranker, synthetic English-heavy frozen metadata, CPU-only resource measurement, no Gemma comparator, no GPU/contention experiment, and controlled rather than live cross-system frontier fixtures.

## Product readiness

| Component | Classification |
|---|---|
| Tiny reranker provider | BETA |
| Always reranking | RESEARCH_ONLY |
| Conditional reranking | EXPERIMENTAL |
| Ambiguity detector | RESEARCH_ONLY |
| Hybrid → rerank pipeline | BETA |
| Fallback to hybrid | PRODUCT_READY |
| Trace integration | PRODUCT_READY |
| Examples Gallery integration | BETA |
| CPU deployment | EXPERIMENTAL |
| GPU deployment | RESEARCH_ONLY |

Artifacts and reproducible commands are under `results/capability_reranking_v01/` and `scripts/run_capability_reranking_*_v01.py`.

Verification: 85 relevant Python tests passed (83 in the combined scope after the added timeout case, plus two persistence cases rerun separately because those tests remove their shared temporary parent), and all 18 TypeScript SDK tests passed.
