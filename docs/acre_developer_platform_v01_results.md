# ACRE Developer Platform v0.1 — Results

## Outcome

ACRE now has a coherent developer-facing control runtime rather than a set of disconnected research endpoints. The same run state machine drives Managed and Bring Your Own Executor ownership, action preparation, independent verification, partial detection, guided repair, stopping, structured trace, and SSE.

Working end-to-end on this host:

- `POST /v1/runs`, `GET /v1/runs/{id}`, cancellation and user input.
- Managed `LOCAL_FUNCTION`, `HTTP`, and `CONTROLLED_BROWSER` executors.
- BYO read, write, verification observation, false-success recovery, partial repair, error, unknown outcome, and idempotent run creation.
- Capability and executor registration with workspace IDs and secret references.
- Action prepare, execute, result, verify, repair, authorize, and inspection.
- Summary/full traces and real SSE delivery.
- TypeScript SDK, local callback loop, SSE parser, Managed and BYO examples.
- Developer Playground backed by the real APIs.
- OpenAPI 3.1 document with 44 paths.
- Real Gemma 4 12B semantic selection followed by controlled execution and verification.

The ACRE core was not changed. Its hash remained `1d1d29516a46c6adba384507664d2bc66c0f1c26f18e75a5a15adb56790583d3`.

## End-to-end evidence

| Flow | Result |
|---|---|
| Managed order mutation + read-back | `VERIFIED_SUCCESS` |
| Managed executor false-success | Detected, repaired, `VERIFIED_SUCCESS` |
| Managed partial city/postcode update | `VERIFIED_PARTIAL`, postcode-only repair, `VERIFIED_SUCCESS` |
| BYO read → write → client read-back | `VERIFIED_SUCCESS` |
| BYO false-success | Failed verification → client repair → read-back → `VERIFIED_SUCCESS` |
| Ambiguous Alex | `WAITING_FOR_USER` with two options |
| High-impact action | `WAITING_FOR_AUTHORIZATION` |
| Managed HTTP executor | `VERIFIED_SUCCESS` |
| Managed controlled-browser executor | `VERIFIED_SUCCESS` |
| Real Gemma Rome selection | selected `file_731`, one model call, `VERIFIED_SUCCESS` |
| TypeScript Managed example | Executed against local HTTP API, `VERIFIED_SUCCESS` |
| TypeScript BYO example | Executed against local HTTP API, `VERIFIED_SUCCESS` |

The real semantic run used LM Studio `gemma-native`, selected the approved Rome quote from three candidates, used 170 tokens, exposed no chain-of-thought, attached through `fixture-browser`, and verified the attachment through a separate draft read.

## Tests and performance

- Python platform plus existing public-decision/verified-action contracts: **52 tests passed** in the final suite.
- TypeScript SDK: **3/3 tests passed**.
- TypeScript Managed and BYO examples: both executed successfully against the running API.
- .NET: source and example projects are complete, but no .NET runtime/compiler exists on this host, so compilation and callback execution are unverified here.

Controlled local measurements:

- 20 Managed read runs over HTTP: median **3.36 ms**, range 2.96–14.28 ms.
- Retained SSE event snapshot: **16.03 ms**.
- Real Gemma semantic call: **537.61 ms**.
- Full real semantic run measured by the runtime: **537.90 ms**.

These are local fixture measurements, not production capacity claims.

## Safety and provenance

- Executor results transition to `EXECUTED_UNVERIFIED`; they never directly grant verified provenance.
- State-changing actions record decision/preparation, exact executor input, executor identity, result, verification observation, per-effect status, repair, and terminal state.
- Model output is `MODEL_PROPOSAL`; only observed postconditions become `VERIFIED_CURRENT_RESULT`.
- Traces contain concise structured reasons but no chain-of-thought or scratchpad.
- Secret-like fields are recursively redacted. Executor resources return `credential_configured`, never credential values.
- BYO writes are never executed server-side. Managed execution always names its executor.
- High-impact authorization remains separate from semantic confidence.

## Readiness classification

| Surface | Classification | Basis |
|---|---|---|
| `POST /v1/runs` | BETA | Working state machine and E2E tests; in-memory storage only |
| BYO Executor | BETA | Full callback/verification/repair loop works |
| Managed Execution | BETA | Three working local adapters; no production connector hardening |
| Trace | BETA | Complete, ordered, redacted structured trace |
| SSE events | BETA | Real SSE works; retained/single-process stream, no durable broker |
| Capability registry | BETA | Generic schema and workspace field; in-memory persistence |
| Executor registry | EXPERIMENTAL | Local/HTTP/browser work; credential resolver and remaining types pending |
| Verified Action API | BETA | Integrated with established Verified Action Runtime |
| TypeScript SDK | BETA | Tests and both examples executed locally |
| .NET SDK | EXPERIMENTAL | Implemented but not compiled on this host |
| Playground | BETA | Real APIs, Managed/BYO, traces, state diff, model badge and demos |

External developer beta is justified for local controlled deployments of Runs, BYO, Managed local functions, trace, verified actions, TypeScript SDK, and Playground. HTTP/browser connectors and registries need production persistence, authentication, credential resolution, and concurrency hardening before production use.

## Direct answers to the 27 questions

1. **Goal + capabilities only?** Yes. Basic argument extraction handles identifiers; richer integrations can provide context without changing the lifecycle.
2. **BYO end-to-end?** Yes.
3. **Managed end-to-end?** Yes.
4. **BYO verification?** Yes, through a client-owned verification action and observed state.
5. **Managed verification?** Yes, through the registered verification capability.
6. **False-success recovery in both?** Yes; tested in both ownership modes.
7. **Partial success in both?** The common action model represents partial state; Managed targeted repair is tested, and BYO uses the same failed-effect repair loop.
8. **Wait for user?** Yes, `WAITING_FOR_USER` plus `/input`.
9. **Wait for authorization?** Yes, `WAITING_FOR_AUTHORIZATION` plus `/authorize`.
10. **Trace reconstructs execution?** Yes for controlled v0.1 actions: exact arguments, executor, result, observation, effect checks, repair and terminal state are present.
11. **No chain-of-thought?** Correct; structured events only.
12. **No secrets?** Registered secret references are never returned; secret-like trace/config keys are redacted.
13. **SSE?** Yes, verified through the real HTTP endpoint and SDK parser.
14. **.NET high-level runs?** Implemented in source.
15. **.NET BYO callbacks?** Implemented in source, but not executable on this host because .NET is absent.
16. **TypeScript parity?** Yes for high-level runs, BYO callbacks, trace/error handling and SSE; tests executed.
17. **Playground real runs?** Yes; it calls `/v1/runs`, result, input and trace APIs.
18. **Managed/BYO switch?** Yes.
19. **Model usage?** Yes, with no-model/Gemma badge and counts.
20. **Verification?** Yes, expected effects and status are shown.
21. **Repair?** Yes, trace and repair count are shown.
22. **State diffs?** Yes, before/after panels.
23. **Visible zero-model run?** Yes, badge remains `NO MODEL USED` and usage is zero.
24. **Semantic ambiguity invokes Gemma?** Yes when `AUTO` receives a semantic candidate set; the real Rome run proved this. `NO_MODEL` asks the user instead.
25. **Stops after verified success?** Yes; terminal runs emit `GOAL_VERIFIED` then `RUN_COMPLETED` and schedule no further action.
26. **Core change required?** No.
27. **Ready for external beta?** Runs, BYO, Managed local functions, trace/SSE, Verified Actions, TypeScript SDK and Playground—within a local controlled deployment boundary.

## Known limitations

- Registries and runs are in memory; restart persistence is not implemented.
- Authentication is trusted-local mode with API-key-compatible client plumbing, not workspace IAM.
- SSE is single-process retained-event delivery rather than a durable async event bus.
- Webhook signing is designed but not implemented.
- Mixed execution remains design-only.
- .NET compilation is blocked by the host's missing .NET 8 toolchain.
- HTTP and controlled-browser executors are functional reference adapters, not hardened production connectors.
- The API does not silently fall back when the configured semantic model is unavailable; it blocks explicitly.

## Artifacts

- OpenAPI: `openapi/acre-developer-platform-v01.json`
- Product evidence: `results/developer_platform_v01/summary/full_results.json`
- Real semantic trace: `results/developer_platform_v01/integration/real_semantic_run.json`
- Performance: `results/developer_platform_v01/integration/performance.json`
- TypeScript: `sdk/typescript`
- .NET: `sdk/dotnet/Acre.Client`
