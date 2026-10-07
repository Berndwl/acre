# ACRE v1 Examples Gallery Results

## Verdict

The Examples Gallery is suitable for inclusion in ACRE v1.0.0. Controlled demos, trace/API/code views, and BYO interaction are release-ready. Live Browser examples remain BETA because external pages and local model interfaces can still fail honestly at runtime.

The implementation is declarative: one internal registry supplies 25 scenarios to reusable gallery components. The gallery imports the official `@acre/sdk/browser` client and every live run starts through `acre.runs.create`, which serializes to `POST /v1/runs`; there is no example decision engine and no `example_id` branch in ACRE. Trace, state, evidence, frontier, user-input, and BYO result operations also use SDK methods. Controlled fixture worlds are isolated by the public run identifier and start from deterministic state. Equivalent raw API examples remain available in every modal.

## Validation evidence

- Exactly 25 primary examples across 11 categories; the largest category has 5 examples (20%).
- 24 Managed examples and 1 BYO example.
- 18 read-only/no-mutation examples and 7 state-changing examples.
- 7 scenarios are explicitly zero-model-capable with visible deterministic calculations; 15 have a meaningful bounded model role.
- Two required repair demos execute real verification failure/partial-success paths.
- Public HTTP smoke covered false success, partial repair, ASK_USER/resume, no-action, calendar read/write, inventory, configuration safety, filesystem verification, and BYO waiting.
- The Rome quote workflow ran through Public HTTP with Gemma: 1 model call, 1 action, 1 verification observation, `VERIFIED_SUCCESS`.
- External Managed Browser smoke: planet research `VERIFIED_SUCCESS` with 4/4 evidence and deterministic Venus selection; Java disambiguation `VERIFIED_SUCCESS` with 1995; Python documentation `VERIFIED_SUCCESS` with supported answer `None` from the exact `dict.get` anchor.
- Gallery plus relevant Public v1/browser/action regression suite: 63 passed. The focused gallery/API subset includes explicit gold-leakage assertions, anchor-perception coverage and unavailable-provider failure handling.
- TypeScript SDK: 5 passed.
- Public OpenAPI remains 29 operations. `/examples` routes are excluded from OpenAPI.
- `src/acre/core/session.py` remains `EAF811BB0E5846E53082675598A3B695A6327CBE32E1D0324D6D7140C00E2F3D`.
- LM Studio was stopped and the Gemma model unloaded after validation. Every test-owned Python/API process exited; one independent Windows process-inventory query was denied by permissions.

## Required questions

1. **Exactly 25 use cases?** Yes.
2. **Categories?** 11.
3. **Does one dominate?** No; Customer Operations is largest at 5/25 (20%).
4. **Managed?** 24.
5. **BYO?** 1.
6. **Read-only?** 18 intended no-mutation workflows.
7. **State-changing?** 7.
8. **Zero-model capable?** 7 are explicitly marked. Their derived result fields are absent from request fixtures and produced by visible deterministic calculations.
9. **Meaningful Gemma use?** 15 define bounded semantic roles; Rome, planet, Java and calendar argument binding were exercised with the real local model.
10. **Repair?** 2 required examples.
11. **Real partial success?** Yes; `VERIFIED_PARTIAL` appears before targeted postcode repair.
12. **Real ASK_USER?** Yes; the Alex run reaches `WAITING_FOR_USER` and resumes through `/input`.
13. **BYO waiting?** Yes; the order example reaches `WAITING_FOR_EXECUTOR`.
14. **Controlled examples use Public v1?** Yes; integration tests use a real local HTTP server and `POST /v1/runs`.
15. **Live browser uses Managed Browser?** Yes, read-only with the existing executor.
16. **Real run_id?** Yes for every execution.
17. **Trace?** Yes, through `/v1/runs/{id}/trace`.
18. **SSE live UI?** Yes, `EventSource` subscribes to `/events`; terminal events refresh run and trace state.
19. **State?** Yes for investigation runs.
20. **Evidence?** Yes for investigation runs.
21. **Frontier?** Yes for investigation runs.
22. **Write verification?** Yes; actions show prepared/executed/verified state and before/after data.
23. **False success genuinely detected?** Yes; verification fails before one repair and final success.
24. **Partial repair avoids replay?** Yes; the repair arguments contain only `postcode`.
25. **No-action dispatches zero writes?** Yes in tested support/configuration scenarios.
26. **cURL?** Yes, generated from the exact request.
27. **TypeScript?** Yes, using the actual SDK shape.
28. **.NET with honest status?** Yes; `EXPERIMENTAL_UNCOMPILED` is displayed.
29. **LIVE WEB labels?** Yes on all five external examples.
30. **Controlled labels?** Yes on controlled cards.
31. **Public API still 29?** Yes.
32. **ACRE core unchanged?** Yes; frozen hash matches.
33. **Demo-specific runtime branches?** None introduced. Fixture operations are world behavior; registry data never changes controller logic.
34. **Secrets?** None. Scenarios contain demo-local IDs and public URLs only.
35. **Processes cleaned?** Test API processes exited; LM Studio was unloaded/stopped; managed runs invoke browser cleanup. Windows denied one independent process enumeration.
36. **Suitable for v1.0.0?** Yes, with the live external subset explicitly marked BETA.

## Product readiness

| Component | Readiness | Note |
|---|---|---|
| Examples Gallery | PRODUCT_READY | 25 searchable/filterable examples and stable deep links |
| Controlled Demo Fixtures | PRODUCT_READY | deterministic run-scoped state |
| Live Browser Examples | BETA | external change and local model interface failures remain visible |
| Trace Viewer | PRODUCT_READY | summary/full structured trace, no chain-of-thought |
| Evidence Viewer | BETA | applies to investigation runs |
| Frontier Viewer | BETA | applies to investigation runs |
| API Examples | PRODUCT_READY | exact request plus follow-up calls |
| TypeScript Examples | PRODUCT_READY | SDK tests green |
| .NET Examples | EXPERIMENTAL | contract exists; uncompiled status is shown |
| BYO Interactive Demo | PRODUCT_READY | success/failure result reporting through Public v1 |

## Resolved documentation-perception failure

The Python documentation example originally reached the correct `#dict.get` URL but omitted that late-page definition from the bounded fragment window. Anchor-aware perception now promotes the active definition and its following description ahead of the general page fragments. The repeated public run recorded supported evidence from `fragment_1`, answered `None`, and completed as `VERIFIED_SUCCESS`. If extraction still fails on a semantically matched anchor, recovery no longer wanders to a related but incorrect documentation page.

If LM Studio is not running, asynchronous investigation decomposition now terminates cleanly as `VERIFIED_FAILURE` with reason `MODEL_PROVIDER_UNAVAILABLE`. The background thread no longer emits an uncaught exception or leaves the run stuck in `RUNNING`.

## Model-boundary correction

An audit found that several early gallery fixtures contained derived answers or prebound semantic choices. Those shortcuts were removed from the calendar, invoice, inventory, catalog and configuration demos. Their outputs are now computed from raw fixture facts. Natural-language calendar scheduling now makes one bounded Gemma call for title and duration, then uses deterministic availability code for the slot. The ASK_USER example now uses the generic candidate-ambiguity contract; the runtime no longer contains a literal `Alex` trigger, and the selected recipient is part of the independently verified effect.
