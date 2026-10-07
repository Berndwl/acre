# ACRE Public API v1 release candidate

## Release gate

Verdict: `ACRE_PUBLIC_V1_RELEASE_CANDIDATE_SUPPORTED`.

The public contract remains 29 operations. No research route appears in the public OpenAPI document. Swagger and ReDoc use the same public-only schema. Browser hardening changed executor/runtime implementation and trace events, not public primitives.

The release gate is satisfied:

- Managed and BYO runs are covered by passing end-to-end regressions.
- cancel, input, and persisted resume remain available.
- dispatch is not treated as success; independent verification, partial detection, repair, and false-success protection pass.
- Investigation State, Evidence, Frontier, persistence, and restart/resume pass.
- trace and live SSE work.
- TypeScript SDK passes 5/5 tests.
- .NET surface is implemented but remains `EXPERIMENTAL_UNCOMPILED` because `dotnet` is unavailable.
- artifacts contain no detected secrets; page text remains untrusted data; allowed origins are enforced.
- the targeted final regression set passed 94 tests.

An unrestricted repository-wide collection was attempted but is not a valid green/failed signal for this milestone: unrelated historical suites require unavailable optional `transformers` and `httpx2` dependencies, and old inaccessible pytest temp directories also caused collection errors. No unrelated toolchains were installed. The complete relevant Public v1/browser/control regression selection is green.

## Product readiness

| Surface | Readiness |
|---|---|
| Runs API | `BETA` |
| Trace | `BETA` |
| SSE | `BETA` |
| State | `BETA` |
| Evidence | `BETA` |
| Frontier | `BETA` |
| Resume | `BETA` |
| Verified Actions | `BETA` |
| Repair | `BETA` |
| BYO Executor | `BETA` |
| Managed Local Function | `BETA` |
| Managed HTTP | `BETA` |
| Managed Browser | `BETA` |
| Capabilities | `BETA` |
| Executors | `BETA` |
| Advanced `/next` | `BETA` |
| TypeScript SDK | `BETA` |
| .NET SDK | `EXPERIMENTAL` (`EXPERIMENTAL_UNCOMPILED`) |
| Swagger | `PRODUCT_READY` |
| ReDoc | `PRODUCT_READY` |
| Playground | `BETA` |

## Frozen v1 mental model

```text
POST /v1/runs
  ├─ status / input / cancel / resume
  ├─ trace / events
  └─ state / evidence / frontier

/v1/actions
/v1/capabilities
/v1/executors
/v1/next
  └─ advanced convenience decisions
```

After this freeze, new browser behavior should be delivered as executor/capability implementation, not new `/v1/browser/*` routes. Breaking public-contract changes require v2.

## Explicitly out of scope for v1

- fully autonomous arbitrary-web browsing;
- guaranteed extraction on every site or page layout;
- general native computer use;
- unrestricted high-impact actions;
- learned or self-modifying routing;
- autonomous self-improvement, swarms, or a new world model;
- universal SaaS credential management;
- perfect multi-hop/entity resolution;
- screenshots or vision-first browsing as the default;
- production authentication redesign, billing, or multi-tenant cloud control plane.

## Post-v1 candidates

- provider-level JSON-constrained output hardening for documentation extraction;
- broader held-out browser domains and accessibility-tree recall studies;
- improved multi-hop entity handoff without new public primitives;
- compiled .NET CI on a host with the supported SDK;
- credential/security hardening for production managed executors.

