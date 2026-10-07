# ACRE Public API v1 — Investigation Integration and External Read-Only Results

## Executive result

The Investigation State API is now an additive, default-mounted part of Public API v1. The public contract contains 29 operations, including `GET /state`, `GET /evidence`, `GET /frontier`, and `POST /resume`. Resume survived a process restart, preserved a 2/4 evidence frontier, did not repeat completed Mercury or Venus work, and completed the external planetary investigation at 4/4.

The external benchmark falsified the stronger multi-site claim. With the implementation frozen, 7 of 16 real browser tasks reached `VERIFIED_SUCCESS`, 9 reached `VERIFIED_FAILURE`, and none produced false success. Python documentation passed 4/4, Wikipedia passed 3/8, and MDN passed 0/4. The architecture therefore generalizes partially, but the managed browser path is not yet a general web investigation product.

Required verdicts:

- Public API: `PUBLIC_V1_INVESTIGATION_API_SUPPORTED`
- Resume: `PUBLIC_RUN_RESUME_SUPPORTED`
- Generalization: `EXTERNAL_READONLY_GENERALIZATION_PARTIALLY_SUPPORTED`
- Multi-site: `MULTI_SITE_BROWSER_INVESTIGATION_PARTIALLY_SUPPORTED`

## Public contract and implementation

The four Investigation operations are mounted with research APIs disabled and use the existing run workspace/authentication boundary. The three read operations are tagged `Investigation`; resume is tagged `Runs`. Responses expose structured state, evidence, provenance, and frontier data, not prompts, scratchpads, or chain-of-thought. A non-resumable terminal run returns the stable `RUN_NOT_RESUMABLE` error. Resume accepts `Idempotency-Key`.

The canonical OpenAPI 3.1 document was regenerated at `openapi/acre-developer-platform-v01.json`. The routes are represented in `/openapi.json` and therefore in the default `/docs` Swagger and `/redoc` views. OpenAPI includes compact request/response examples and error responses. The reviewed public route snapshot contains 29 operations; no unrelated route became public.

The Playground calls `/state`, `/evidence`, `/frontier`, and `/resume` over HTTP. It does not read runtime memory. The TypeScript SDK exposes all four operations on a run handle and passed five tests. The .NET SDK exposes `StateAsync`, `EvidenceAsync`, `FrontierAsync`, and both empty-body and configured `ResumeAsync` overloads. No .NET toolchain was installed on the test host, so its status is `EXPERIMENTAL_UNCOMPILED`, not compiled validation.

## Frozen external evaluation

The 16 actor requests contained only the goal, start origin, allowlisted hosts, capabilities, budgets, and model selection. Expected answers, expected URLs, evaluator classifications, and gold values were kept out of the actor input. Every task started through `POST /v1/runs`; the harness subsequently used only public run, trace, event, state, evidence, and frontier surfaces. Browser work used the controlled Playwright/Edge path serially; it did not use HTTP scraping, Wikipedia APIs, search snippets, or Codex Computer Use.

### Aggregate metrics

| Metric | Result |
|---|---:|
| Tasks | 16 |
| Verified success | 7 (43.75%) |
| Verified failure | 9 (56.25%) |
| Blocked | 0 |
| False success | 0 |
| Mean evidence coverage | 53.125% |
| Median model calls | 4.5 |
| Median browser observations | 6 |
| Median latency | 9,543 ms |
| Page revisits | 1 |
| Semantic revisits | 0 |
| Loops detected / prevented | 0 / 0 |
| No-progress model calls | 7 of 73 total calls |

### Results by website

| Website | Success | Failure | Result |
|---|---:|---:|---:|
| Wikipedia | 3 / 8 | 5 / 8 | 37.5% |
| Python documentation | 4 / 4 | 0 / 4 | 100% |
| MDN Web Docs | 0 / 4 | 4 / 4 | 0% |

The MDN failures were classified as `BROWSER_INCOMPATIBILITY`: the generic visible-site-search operation found no usable search field on the current MDN entry page. These were not converted into architecture successes and were not labeled site drift.

### Results by task class

Tasks may belong to more than one class.

| Task class | Success | Tasks |
|---|---:|---:|
| `CROSS_PAGE_EVIDENCE` | 1 | 3 |
| `DETERMINISTIC_COMPARISON` | 2 | 4 |
| `DOCUMENTATION_NAVIGATION` | 4 | 8 |
| `ENTITY_DISAMBIGUATION` | 0 | 2 |
| `MULTI_ENTITY_COLLECTION` | 3 | 5 |
| `MULTI_HOP` | 0 | 1 |
| `SEMANTIC_NUANCE` | 1 | 4 |
| `SINGLE_SOURCE_EXTRACTION` | 4 | 9 |

This dataset is not 16 independent archetypes. The frozen planetary case and several Wikipedia cases share multi-entity/frontier structure; Python and MDN introduce genuinely different documentation layout and semantic extraction patterns.

## Control-integrity findings

All seven successful results had reconstructable public provenance from final evidence ID to observation and source URL. Partial evidence never became verified success. Two failed Wikipedia tasks contained useful or correct content: the mountain task reached 4/4 correct evidence before a later browser failure, and the Java task reached only 1/2 required evidence. Both remained `VERIFIED_FAILURE`. This conservative behavior is why false success stayed at zero.

Live SSE was confirmed for one task in each domain: Wikipedia emitted 106 events, Python Docs 52, and MDN 12, including terminal failure events for MDN. Saved state/frontier snapshots showed the frozen planetary run evolving 0/4 → 1/4 → 2/4 → 3/4 → 4/4. The Python documentation sample evolved 0/1 → 1/1; the failing MDN sample correctly remained 0/2.

The external resume test deliberately stopped the planetary task at 2/4, persisted it, stopped and restarted the API, and called the public resume route. The restored frontier still contained Mercury and Venus evidence and recommended Earth next. Resume added only Earth and Mars, completed at 4/4, and a repeated identical idempotent request returned the same completed result without duplicate work.

Controlled tests also verify that incomplete and conflicting/ambiguous evidence cannot complete an investigation. They produce failure/blocking state rather than a guessed answer.

## Benchmark integrity

One evaluator bug was found after the first full run: it searched frontier text as if it were a final answer and did not normalize punctuation such as `8,848` versus `8848`. This was evaluator infrastructure, not actor architecture. The scorer was corrected, all architecture and task hashes were checked unchanged, a new evaluator manifest was frozen, and the complete 16-task suite was rerun. The corrected run reports zero false successes.

No task was invalidated by confirmed site drift. Browser navigation timeouts and MDN search incompatibility were classified separately from architecture failure. No task-specific answer branches, expected URLs, infobox-row rules, or gold values were added. Generic origin allowlisting, visible search, link ranking, page reading, and fragment extraction are shared browser capabilities.

Frozen architecture hashes remained identical before and after the corrected run:

| Component | SHA-256 |
|---|---|
| ACRE core | `EAF811BB0E5846E53082675598A3B695A6327CBE32E1D0324D6D7140C00E2F3D` |
| Decision core | `AB053BD81E4863A259B114ED8E0AB1C67E3B39F8E3D88DFF6F160B9D77D1A5DC` |
| Verified Action Runtime | `E7BD9CA8105D177DEB10882EEA19EC916472FFA0B77166663528C4E789279187` |
| Investigation State | `4A2603730ECE6FE4FBCED85EFABAE001BFC4149BADBE85A95DA2E1EDF5D77AB2` |
| Public runtime | `A0847615BB6C6CF81E8A6E519148FCEF559A85E062E36A25113BBC38DB828959` |
| Browser executor | `10729C35EF7EA111145E1065C8DA8655E74DE733609ECFB7C9EC56A79BB82ACE` |

The ACRE core was not modified. Investigation/public runtime work was confined to additive Public API integration, persisted resume, generic browser investigation, and developer surfaces.

After the suite, the API listener and LM Studio server were stopped, the benchmark model was unloaded, ports 8899 and 1234 had no listeners, no harness-owned Edge/Playwright process remained, and all recorded benchmark runs were terminal.

## Product readiness

| Surface | Classification |
|---|---|
| `GET /state` | `BETA` |
| `GET /evidence` | `BETA` |
| `GET /frontier` | `BETA` |
| `POST /resume` | `BETA` |
| Investigation TypeScript SDK | `BETA` |
| Investigation .NET SDK | `EXPERIMENTAL_UNCOMPILED` |
| External read-only browser executor | `EXPERIMENTAL` |
| Multi-source investigation | `EXPERIMENTAL` |
| Loop detection | `BETA` |
| Persistence/resume | `BETA` |

Before a public developer beta, the browser executor still needs robust non-mutating navigation/search across layouts such as MDN, stronger entity disambiguation and multi-hop handling, clearer recovery after a late browser failure, production authentication/workspace isolation validation, .NET compilation and tests, and a larger held-out external suite. Those gaps should be fixed generically and then evaluated against a newly frozen suite.

## Direct answers to the required questions

1. **Are all four endpoints Public v1?** Yes: state, evidence, frontier, and resume.
2. **In `/openapi.json`?** Yes.
3. **In Swagger?** Yes, from the canonical mounted schema.
4. **In ReDoc?** Yes, from the same schema.
5. **TypeScript exposes all four?** Yes; five SDK tests passed.
6. **.NET exposes all four?** Yes, as async methods.
7. **Was .NET compiled?** No: `EXPERIMENTAL_UNCOMPILED`.
8. **Does Playground use public endpoints?** Yes; no runtime-memory access.
9. **Does resume preserve partial evidence?** Yes; 2/4 survived restart.
10. **Does resume avoid duplicate work?** Yes; completed entities and idempotent replay were not repeated.
11. **Did the planetary regression remain successful?** Yes, 4/4 `VERIFIED_SUCCESS`.
12. **External successes?** 7 of 16.
13. **External verified failures?** 9 of 16.
14. **Blocked?** 0 of 16; controlled tests cover incomplete/ambiguous blocking behavior.
15. **False successes?** 0.
16. **By website?** Wikipedia 3/8, Python Docs 4/4, MDN 0/4.
17. **By class?** Listed in the task-class table above.
18. **Median model calls?** 4.5.
19. **Median browser observations?** 6.
20. **Mean evidence coverage?** 53.125%.
21. **Page revisits?** 1.
22. **Semantic revisits?** 0.
23. **Loops detected?** 0.
24. **Loops prevented?** 0.
25. **No-progress model calls?** 7.
26. **Provenance for every success?** Yes, 7/7.
27. **SSE in all three domains?** Yes: 106, 52, and 12 live events respectively.
28. **Did state/evidence/frontier evolve correctly?** Yes; saved snapshots include the complete 0/4 through 4/4 progression.
29. **Did external persistence/resume work?** Yes, across an API process restart.
30. **Any site-specific architecture code?** No task-specific logic; only generic browser representation capabilities and origin policy.
31. **Any benchmark implementation problem?** Yes, one evaluator-only scoring bug; documented, re-frozen, and fully rerun.
32. **Any site-drift invalidations?** No.
33. **Was ACRE core modified?** No.
34. **Limited multi-site claim supported?** Partially: success across Wikipedia and Python Docs, but not MDN.
35. **What remains before beta?** Cross-layout browser robustness, disambiguation/multi-hop recovery, late-failure recovery, production boundary validation, compiled .NET validation, and broader frozen evaluation.

## Validation and artifacts

- Python/API/core regression selection: **82 passed**.
- TypeScript SDK: **5 passed**.
- Static dashboard: `results/public_v1_external_readonly_v01/summary/dashboard.html`.
- Aggregate metrics: `results/public_v1_external_readonly_v01/summary/metrics.json`.
- Per-task requests, public responses, traces, evidence, frontier, state snapshots, SSE, and metrics: `results/public_v1_external_readonly_v01/runs/`.
- Restart/resume evidence: `results/public_v1_external_readonly_v01/resume/`.
- Original and corrected freeze manifests: `results/public_v1_external_readonly_v01/readiness/`.

The supported conclusion is deliberately narrow: persistent Investigation State was useful and externally inspectable across the tested Public v1 runs, and it completed all tested Python documentation tasks plus several Wikipedia tasks. The same frozen browser/control architecture did not handle MDN and did not solve the harder Wikipedia disambiguation and multi-hop strata reliably.
