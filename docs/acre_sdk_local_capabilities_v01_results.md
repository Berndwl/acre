# ACRE SDK Local Capabilities v0.1 — results

## Verdict

The TypeScript local-capability path is suitable as the recommended **BETA** BYO developer experience. Developers register existing functions once and use the normal `runs.run` method. The SDK performs only client orchestration; ACRE still chooses capabilities, verifies effects, repairs and stops. Public API v1 remains unchanged.

## Direct answers

1. **Can developers register local TypeScript functions?** Yes, through typed `acre.local.register<TArgs,TResult>` registrations.
2. **Does registration use the existing Capability API?** Yes. `local.sync()` and automatic BYO startup use GET/POST `/v1/capabilities`.
3. **Did Public API remain exactly 29 operations?** Yes; no endpoint was added.
4. **Is ACRE core unchanged?** Yes. The before/after `src/acre/core/*.py` aggregate SHA-256 is `2fed9aab55c145dd7d6eee05901b819211b5f26c59e31d0158e3f73be38dd041`.
5. **Does `acre.local.register` exist?** Yes, alongside `unregister`, `has`, `list`, and `sync`.
6. **Is registration idempotent?** Yes for an identical definition. A handler may be rebound at application startup without duplicating remote metadata.
7. **Are conflicting definitions detected?** Yes. Material supplied fields are compared and `CAPABILITY_DEFINITION_CONFLICT` contains a diff.
8. **Can read handlers provide observations?** Yes; their structured result is posted as observed state.
9. **Can write handlers execute BYO actions?** Yes.
10. **Does callback success remain unverified?** Yes. A write result is reported as executor success and ACRE transitions it to `EXECUTED_UNVERIFIED`.
11. **Can another local read verify the write?** Yes. The real integration executes `orders.get → orders.mark_shipped → orders.get`.
12. **Does false-success protection still work?** Yes; the existing false-success regression remains green and write callback output is not verification evidence.
13. **Does partial detection still work?** Yes; existing multi-effect regression remains green.
14. **Does targeted repair still work?** Yes; existing repair regression remains green.
15. **Are duplicate actions deduplicated?** Yes, by action ID across executing, outcome-pending and reported states.
16. **Can SSE reconnect without duplicate write execution?** Yes. A disconnect/reconnect test completes with one handler invocation.
17. **Can result reporting retry without rerunning the callback?** Yes. The outcome is cached separately and the report is retried.
18. **Are handler arguments schema-validated?** Yes, before invocation.
19. **Are callback results schema-validated?** Yes when an output schema is declared. `sanitizeResult` runs before validation/reporting.
20. **Are handler timeouts supported?** Yes; default 30 seconds, configurable per capability, with `AbortSignal` and a structured failure.
21. **Are thrown errors coherent?** Yes; they become `LOCAL_HANDLER_FAILED` executor failures and do not crash the loop.
22. **Are concurrent runs isolated?** Yes; action/run context and deduplication are action-scoped. Concurrent-run tests pass.
23. **What happens when a handler is missing?** `LOCAL_HANDLER_NOT_REGISTERED` is surfaced with run/action identity; no fallback executes and the server run remains inspectable.
24. **What happens after process restart?** Handlers must be registered again. Server run, action, evidence and trace state remain server-side.
25. **Are callbacks persisted server-side?** No.
26. **Are credentials kept inside the customer process?** Yes, provided developers do not put secrets in capability metadata or returned state.
27. **Does the BYO gallery use the new path?** Yes. The browser registers two local handlers and calls `acre.runs.run`; a browser integration test reaches verified success.
28. **Does raw BYO remain supported?** Yes. `runs.create` plus `actions.result`, the legacy executor registration, and `runWithLocalExecutors` remain available.
29. **Does Managed execution remain unchanged?** Yes.
30. **Did TypeScript tests pass?** Yes: 15/15 SDK tests passed. The surrounding Public API/runtime/gallery regression was 68/68, including a real Public API process integration and browser execution.
31. **Exact .NET status?** `EXPERIMENTAL_UNCOMPILED`. The earlier minimal local executor exists, but parity local registration was not claimed or compiled because no .NET toolchain is installed.
32. **Recommended TypeScript BYO experience?** Yes, at BETA maturity.

## Product readiness

| Component | Status | Basis |
|---|---|---|
| TypeScript Local Capability Registry | BETA | Typed API, metadata sync, conflict and idempotency tests |
| Automatic BYO Dispatch | BETA | Mock and real Public API integration |
| Argument Validation | BETA | Required/type/enum/object/array coverage; intentionally not a full JSON Schema engine |
| Result Validation | BETA | Output schema and sanitizer tests |
| Idempotency Handling | BETA | Live-process action dedupe and result-report retry; no exactly-once claim |
| SSE/Reconnect Handling | BETA | Incremental SSE, reconnect fallback and duplicate-event protection tested |
| Concurrent Runs | BETA | Concurrent action/run isolation tested |
| Examples Integration | PRODUCT_READY | SDK-first modal and real browser test |
| .NET Local Capability API | EXPERIMENTAL | Minimal legacy loop only; uncompiled |

## Boundary and limitations

This release promises at-most-once local callback dispatch within one live SDK process, idempotency-key propagation, and independent verification. It does not promise exactly-once execution across a customer-process crash. Callback source and credentials never enter server capability metadata or trace. `WAITING_FOR_USER` and `WAITING_FOR_AUTHORIZATION` are deliberately returned to the application rather than handled automatically.
