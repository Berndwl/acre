# ACRE Capability Discovery v0.1 — results

## Verdicts

- `CAPABILITY_GROUPS_SUPPORTED`
- `CAPABILITY_METADATA_SUPPORTED`
- `SEMANTIC_CAPABILITY_RETRIEVAL_SUPPORTED`
- `AUTOMATIC_CAPABILITY_DISCOVERY_BETA_SUPPORTED`
- `CAPABILITY_OPERATION_POLICY_SUPPORTED`
- `PUBLIC_V1_CAPABILITY_DISCOVERY_EXTENSION_SUPPORTED`

The result supports bounded capability exposure, not semantic execution authority. Hard policy filters contributed more safety and overall recall than embeddings alone. The frozen dataset contains 480 capabilities and 144 queries across 12 domains; SHA-256 is `837a3ba8032ece6c1775f379c6629a91a2b56c1ca7e42adc4cc469a7a48609e4`.

## Retrieval results

| Condition | R@1 | R@3 | R@5 | R@8 | R@10 | R@20 | MRR | nDCG@10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Lexical | 25.7% | 25.7% | 38.2% | 38.2% | 41.7% | 65.3% | 0.303 | 0.333 |
| Semantic | 41.0% | 47.9% | 50.0% | 53.5% | 59.0% | 65.3% | 0.459 | 0.457 |
| Hybrid | 41.0% | 45.1% | 49.3% | 54.9% | 62.5% | 73.6% | 0.462 | 0.474 |
| Hard filters + hybrid | 43.1% | 48.6% | 63.2% | 79.9% | 86.1% | 100% | 0.524 | 0.575 |

Real embeddings used LM Studio's OpenAI-compatible `/v1/embeddings` endpoint with `text-embedding-nomic-embed-text-v1.5`, dimension 768. On PARAPHRASE, hard-filtered hybrid Recall@5 was 62.5% versus lexical 0%. No Gemma reranker was used.

## Direct answers

1. **Did Public API increase from 29 to exactly 35 operations?** Yes.
2. **What six operations were added?** GET/POST `/v1/capability-groups`, GET/PUT/DELETE `/v1/capability-groups/{group_id}`, and POST `/v1/capabilities/discover`.
3. **Are previous v1 calls backwards-compatible?** Yes; omitted mode plus supplied capabilities remains EXPLICIT.
4. **Does EXPLICIT work identically?** Yes; AUTO defaults are not applied to legacy explicit calls.
5. **Does GROUPS work?** Yes; flat validated workspace groups form the discovery scope.
6. **Does AUTO work?** Yes, with bounded policy-first discovery.
7. **Does HYBRID work?** Yes; policy-filtered pins are combined with bounded discovery.
8. **Can groups contain mixed CRUD classes?** Yes.
9. **Does run policy filter them?** Yes; deterministic filtering precedes ranking.
10. **Is AUTO default read-only?** Yes.
11. **Can CREATE be explicitly enabled?** Yes.
12. **Can UPDATE be explicitly enabled?** Yes.
13. **Can DELETE be explicitly enabled?** Yes.
14. **Does DELETE retain authorization/risk controls?** Yes; operation permission does not bypass high-impact authorization.
15. **Can discovery-disabled capabilities be explicit?** Yes.
16. **Are they absent from AUTO?** Yes; measured leakage was 0.
17. **Does workspace isolation hold?** Yes; measured cross-workspace leakage was 0.
18. **Does group isolation hold?** Yes; group lookup and membership are workspace-scoped.
19. **Can `acre.local.register` capabilities be discovered?** Yes, after automatic metadata synchronization.
20. **Does the local BYO loop still work?** Yes; the SDK dispatches the selected callback through the unchanged result path.
21. **Does independent verification still work?** Yes; discovery does not alter verification ownership.
22. **Did false successes appear?** No in the controlled end-to-end matrix.
23. **Frozen registry size?** 480.
24. **Frozen query count?** 144.
25. **Embedding model/provider?** LM Studio, `text-embedding-nomic-embed-text-v1.5`, 768 dimensions.
26. **Lexical Recall@1/3/5/8/10/20?** 25.7/25.7/38.2/38.2/41.7/65.3%.
27. **Semantic values?** 41.0/47.9/50.0/53.5/59.0/65.3%.
28. **Hybrid values?** 41.0/45.1/49.3/54.9/62.5/73.6%.
29. **Did semantic beat lexical?** Yes: +11.8 points Recall@5 overall; larger on paraphrases.
30. **On which classes?** Most clearly PARAPHRASE, AMBIGUOUS, DIRECT_KEYWORD and near-neighbor ranking. Cross-domain and multi-step phrasing remain weaker.
31. **Did hybrid beat semantic-only?** At larger K: R@8 54.9 versus 53.5 and R@20 73.6 versus 65.3; not at every smaller K.
32. **MRR?** 0.303 lexical, 0.459 semantic, 0.462 hybrid, 0.524 hard-filtered hybrid.
33. **nDCG@10?** 0.333, 0.457, 0.474 and 0.575 respectively.
34. **Forbidden-operation exposure rate?** 0 with hard filters; unfiltered benchmark conditions intentionally exposed distractors.
35. **Policy-violation rate?** 0.
36. **Cross-workspace leakage?** 0.
37. **Discovery-disabled leakage?** 0.
38. **Candidate reduction at 500 scale?** The measured 480 registry was reduced to 8, or 98.33%; the scale test remained bounded at every size.
39. **p50/p95 latency?** Hard-filtered hybrid steady-state was 2.53/3.05 ms. Semantic-only including local query embedding was 74.55/87.43 ms.
40. **Index size?** 480 vectors, approximately 2.95 MB represented as float64 in the benchmark.
41. **Build/rebuild time?** 1.86 seconds for 480 local embeddings.
42. **Functional after restart?** Built-ins rebuild deterministically. The current server registry is in-memory, so application-defined/local capabilities must resync after restart; the SDK already does this before AUTO BYO runs.
43. **Do create/update/delete update retrieval?** Yes; vector invalidation is synchronous and tested.
44. **Safe semantic outage fallback?** Yes; HYBRID falls back to lexical after the same hard filters and traces the fallback.
45. **Does frontier-driven discovery change?** Yes; a verified two-step BYO test records distinct queries/candidates for `orders.get` and `orders.mark_shipped`.
46. **End-to-end successes?** 40/40.
47. **Results by domain?** Commerce, logistics, CRM, support, finance, procurement, calendar, email, files and HR each passed all four scope modes. DevOps and knowledge were retrieval-benchmarked but not included in the 40-run execution matrix.
48. **EXPLICIT/GROUPS/AUTO/HYBRID?** Each achieved 10/10 verified completion.
49. **Wrong capabilities executed?** 0.
50. **Automatic writes outside policy?** 0.
51. **Unauthorized retrieval effects?** 0; discovery itself cannot execute.
52. **Schemas reaching the model at registry size 500?** Zero reached a generative model in the benchmark; at most eight candidates were exposed to the ACRE selection layer, versus the all-tools baseline of the full registry.
53. **Comparison with all-tools?** 480 registered became eight candidates, a 60× exposure reduction. No unreasonable 500-tool Gemma prompt was run.
54. **Incremental Gemma reranking value?** Not measured in v0.1.
55. **Enable Gemma reranking by default?** No; hybrid retrieval already works without an additional model call and no incremental evidence exists.
56. **Did OpenAPI validate?** Yes; OpenAPI 3.1 contract tests pass at exactly 35 operations.
57. **Do Swagger/ReDoc show the APIs?** Yes, through `Capabilities` and `Capability Groups` tags.
58. **Did TypeScript SDK tests pass?** Yes, including scope serialization, group CRUD, discovery and AUTO local callback dispatch.
59. **Exact .NET status?** `EXPERIMENTAL_UNCOMPILED`; contracts were extended, but no .NET toolchain was available.
60. **Was ACRE core changed?** No. Aggregate `src/acre/core/*.py` SHA-256 remained `2fed9aab55c145dd7d6eee05901b819211b5f26c59e31d0158e3f73be38dd041`.
61. **Suitable for Public v1?** Yes as BETA: safety gates and end-to-end behavior passed, while retrieval quality and server persistence limits remain explicit.
62. **Documented limits?** Metadata quality affects ranking; AUTO is not authorization; scores are not confidence; semantic retrieval may fall back; ambiguous goals may require ASK_USER; local handlers must be connected; writes require explicit operation permission; high impact retains authorization; top-K is capped at 50 and defaults to 8.

## Product readiness

| Component | Status |
|---|---|
| Capability metadata | PRODUCT_READY |
| Capability Groups API / TypeScript SDK | BETA |
| Explicit scope | PRODUCT_READY |
| Group, AUTO and HYBRID scope | BETA |
| CRUD filtering and lexical fallback | PRODUCT_READY |
| Semantic retrieval / embedding provider | BETA |
| Discovery debug API | BETA |
| Local capability AUTO discovery | BETA |
| .NET discovery contract | EXPERIMENTAL |

## Limitations

Retrieval metadata is developer-controlled and must be maintained. AUTO never implies permission. Absolute scores are provider-dependent ranking signals. The registry is currently process-local; durable application capability persistence remains outside this v1 implementation. Recall@8 was 79.9%, so ambiguous or unsupported goals can still block or ask the user. State-changing AUTO operations require explicit policy, and high-impact actions retain their existing authorization requirements.
