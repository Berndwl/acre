# ACRE Public API v1 — contract-freeze results

## Verdict

**PUBLIC_API_V1_FREEZE_SUPPORTED.** The canonical product app now exposes one run-centric OpenAPI 3.1 contract with 28 operations. Research and benchmark surfaces are absent by default. Managed, BYO, verification, repair, trace, SSE, persistent investigation, a real controlled Wikipedia browser run, and real Gemma 4 12B inference were exercised through Public v1.

## Contract and route audit

The exact method/path snapshot is `openapi/public-v1-routes.json`. It contains `GET /health`; run creation/read/cancel/input; trace/events; state/evidence/frontier; action prepare/read/execute/result/verify/repair/authorize; capability CRUD; executor CRUD; and advanced `POST /v1/next`.

| Classification | Count | Disposition |
|---|---:|---|
| Previous standalone developer API | 50 | Replaced as product entrypoint |
| PUBLIC_V1 | 28 | Frozen and snapshot-tested |
| RESEARCH | 5 | Optional child app only |
| INTERNAL UI/schema routes | 5 | `/playground`, `/openapi.json`, `/docs`, OAuth redirect, `/redoc` |
| BENCHMARK | 0 mounted | Repository-only |
| DEPRECATED Public v1 | 0 | None |

The optional research child exposes `/research/v4/compile`, `/research/v4/reason`, `/research/v4/solve`, `/research/v5/world`, and `/research/benchmarks`, plus its own documentation. It is mounted only when `ACRE_ENABLE_RESEARCH_API=true`; its paths never enter the parent OpenAPI document.

## Validation evidence

- Public OpenAPI: 3.1.0, 28 unique operations, valid references, unique operation IDs, ordered public tags, and no research or benchmark routes.
- Public contract/regression selection: **79 passed**.
- TypeScript SDK: **4 passed**.
- .NET: not compiled; `dotnet` is not installed on the milestone host.
- Real HTTP smoke artifact: `results/public_api_v1/smoke/http-full.json`.
- Managed deterministic: `VERIFIED_SUCCESS`, zero model calls.
- Verified repair: `VERIFIED_SUCCESS`, one repair action, two verification observations.
- BYO Executor: `VERIFIED_SUCCESS` through pending action/result reporting.
- Real Gemma/browser investigation: run `run_243f6f25a4ca480da809e7eed08b0b56`, `VERIFIED_SUCCESS`, 4/4 evidence, Venus selected by deterministic maximum, 5 Gemma calls, 12 browser observations, 106 trace events.
- Swagger and ReDoc both use the same public `/openapi.json`; route tests confirm both surfaces exist.
- Public examples/schema were scanned for secrets, hidden prompts, internal keys, and benchmark gold-answer content; none was embedded. API-key field names in SDK configuration are contracts, not secret values.

The first sandboxed browser attempt correctly failed with `ERR_NETWORK_ACCESS_DENIED`. The identical repository-runner request then passed after the local API process received read-only network access. Codex Computer Use was never used.

## Core integrity

No core file changed in this milestone; the Git diff for all three is empty.

| Frozen component | Before | After |
|---|---|---|
| ACRE core `src/acre/core/session.py` | `EAF811BB0E5846E53082675598A3B695A6327CBE32E1D0324D6D7140C00E2F3D` | same |
| Decision core `src/acre/public_api/engine.py` | `AB053BD81E4863A259B114ED8E0AB1C67E3B39F8E3D88DFF6F160B9D77D1A5DC` | same |
| Verified Action Runtime `src/acre/verified_actions/runtime.py` | `E7BD9CA8105D177DEB10882EEA19EC916472FFA0B77166663528C4E789279187` | same |

## Product readiness

| Surface | Readiness | Reason |
|---|---|---|
| Runs API | PRODUCT_READY | Frozen contract and real HTTP smokes |
| Trace API | PRODUCT_READY | Summary/full plus SSE tested |
| Investigation API | BETA | Generic contract works; broader non-browser deployment evidence is still limited |
| Actions API | PRODUCT_READY | Lifecycle, verification, repair, authorization contract |
| Capabilities API | BETA | CRUD is stable; adapter ecosystem remains small |
| Executors API | BETA | CRUD and current adapters work; no claim for OpenAPI/MCP/filesystem adapters |
| Advanced `/next` | BETA | Stable advanced adapter over the existing decision engine |
| Swagger | PRODUCT_READY | Public OpenAPI only |
| ReDoc | PRODUCT_READY | Public OpenAPI only |
| TypeScript SDK | BETA | Four namespaces, run helpers, BYO loop, tests pass |
| .NET SDK | EXPERIMENTAL | Surface aligned by inspection; no compiler available |
| Playground | BETA | Public routes only; Managed, BYO, semantic, repair, investigation, trace and SSE demos |

## Required questions

1. **What endpoints are Public API v1?** The 28 operations in `openapi/public-v1-routes.json`: health; runs; trace/events; state/evidence/frontier; actions; capability CRUD; executor CRUD; and advanced `/v1/next`.
2. **Which legacy endpoints were removed from public docs?** Top-level `/compile`, `/reason`, `/solve`, every `/world*` route, laboratory/model-profile/platform aliases, scenario endpoints, and benchmark execution/reset routes.
3. **Where are research APIs now located?** In the optional `/research` child app, grouped under `/research/v4/*`, `/research/v5/*`, and `/research/benchmarks`, disabled by default.
4. **How many public routes remain?** 28 method/path operations.
5. **Does Swagger expose only Public v1?** Yes, plus unversioned health as explicitly required.
6. **Does ReDoc expose only Public v1?** Yes, using the same canonical schema.
7. **Does OpenAPI contain any benchmark routes?** No.
8. **Does OpenAPI contain any research routes?** No.
9. **Does `POST /v1/runs` work end-to-end?** Yes, for deterministic, semantic/browser, BYO, repair, and investigation runs.
10. **Does Managed Execution still work?** Yes; the HTTP smoke reached `VERIFIED_SUCCESS`.
11. **Does BYO Executor still work?** Yes; pending actions were executed by the smoke client and reported through `/result` until verified completion.
12. **Does verification still work?** Yes; dispatch was kept separate from verified observed effect.
13. **Does repair still work?** Yes; injected false success required one repair and then verified successfully.
14. **Does Trace still work?** Yes; the browser smoke produced 106 structured events without chain-of-thought.
15. **Does SSE still work?** Yes; endpoint media type, serialization, SDK parsing, and playground replay are tested.
16. **Do state/evidence/frontier work?** Yes; the real browser run returned four provenance-linked evidence records and a complete 4/4 frontier.
17. **Does browser use work through `/v1/runs`?** Yes; the controlled read-only Wikipedia run completed through the standard run contract.
18. **Does browser use require any public browser-agent API?** No. Browser is an executor plus a capability family.
19. **Does the TypeScript SDK map cleanly to Public v1?** Yes: `runs`, `actions`, `capabilities`, and `executors`, with run-level trace/events/state/evidence/frontier/cancel helpers and passing tests.
20. **What is the verified status of the .NET SDK?** EXPERIMENTAL. Its four namespaces and run helpers are aligned in source, but compilation could not be verified because .NET 8 is unavailable.
21. **Does Playground use only Public API v1?** Yes. It calls runs, run input/trace/events, and action result only; no research or benchmark route is referenced.
22. **Did the public cleanup change ACRE core?** No; all three frozen components remained byte-identical.
23. **What compatibility guarantees are now defined?** No removal/rename/incompatible reinterpretation inside v1; additive optional fields/endpoints/events are allowed; clients tolerate unknown optional fields/events; breaking changes require v2; deprecation precedes removal; idempotency is defined for run creation and managed action execution.
24. **Is this API suitable to freeze as Public v1?** Yes. The smallest coherent run/action/capability/executor contract supports the demonstrated runtime. Individual BETA/EXPERIMENTAL implementations retain their readiness labels without weakening the external route freeze.
