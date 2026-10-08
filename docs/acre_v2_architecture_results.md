# ACRE v2 architecture results

Date: 2026-10-08. Release stage: **alpha foundation**. This report distinguishes implemented contracts from empirically validated behavior.

## Evidence collected

- v2 runtime/API/benchmark tests: 10/10 passed.
- focused v1/v2 Python regression: 52/52 passed.
- TypeScript SDK tests: 20/20 passed.
- v1 public operations: exactly 35.
- v1 runtime OpenAPI SHA-256 (canonical sorted/minified JSON): `982a04fcfcb7aff99a0a6bf228c7b0cf7607c08e52bee3cdf340dc9d0ba9a415`.
- v2 public operations: 25.
- Generic Run Loop Benchmark v0.1: 80/80 controlled scenarios passed across eight named domains; every scenario had at least two action cycles and 32 had at least four. Artifact: `results/acre_v2/generic_run_loop_v01.json`.
- Focused behaviors: managed order flow, BYO write plus independent verification callback, persistence reload, no-progress stop, cross-run knowledge reuse, skill validation/expansion, bounded-VOI choice, trusted-event resume and duplicate suppression.
- Not run: generic-loop failure-injection strata, real integrations for all eight domains, real-model/control-profile matrix, Minecraft end-to-end, attention precision/recall, security attack matrix, or .NET build.

## Answers to the required questions

### General loop

1. **One loop?** Yes in code: `/v2/runs` delegates to `AdaptiveRuntime.advance`; managed and BYO use that loop.
2. **Domains?** Controlled fixtures cover commerce, logistics, support, files, browser, IT operations, procurement, and simulation/crafting. Real-integration generalization is not established.
3. **Domain branches?** None in `src/acre/v2/runtime.py`; domain behavior comes from capability/requirement metadata.
4. **Replan after observation?** Yes for tested results, input, authorization, resume, and trusted events.
5. **No-progress strategy?** Repeated loop signatures increment a counter; the run blocks at its configured limit.
6. **Loop detection?** SHA-256 over open frontier, requirement, capability, and state, plus hard budgets.

### Goal frontier

7. **World-state requirements?** Yes, through target predicates.
8. **Information requirements?** Yes, via observation/knowledge requirement types and `exists` targets.
9. **Prerequisites?** Yes.
10. **Dependencies?** Yes, by requirement ids.
11. **Partial order?** Basic dependency-DAG execution is supported; optimal partial-order planning is not claimed.
12. **Changed-prerequisite replan?** Frontier recomputation supports it, but downstream side-effect invalidation lacks a dedicated benchmark.

### Persistence

13. **Resume after restart?** Runs load from SQLite; terminal reload is tested. Mid-flight process-crash matrices remain pending.
14. **Duplicate writes?** Completed-run reload does not repeat a write; every crash boundary is not yet fault-injected.
15. **Knowledge separate?** Yes, `v2_knowledge` is separate from `v2_runs`.

### Knowledge

16. **Cross-run transfer?** Yes for supported, applicable knowledge.
17. **Promotion?** First verified item is `OBSERVED`; a second matching confirmation promotes to `SUPPORTED`.
18. **Contradictions?** A different verified value increments contradictions and marks `CONFLICTED`.
19. **Staleness?** Per-record `max_age_seconds` marks `STALE`.
20. **Applicability?** Workspace, environment, and record-specific applicability fields.
21. **Reduced work?** In the focused test, actions fell from one to zero on the third run after promotion.
22. **Drift tests?** No complete drift matrix; verdict remains partial.

### Hypotheses

23. **Competing hypotheses?** Yes in the run ledger.
24. **Support/contradict?** Yes through discriminator targets and evidence ids.
25. **Activation?** Only with more than one active hypothesis and an eligible explicit discriminator.
26. **VOI savings?** Not established.
27. **VOI justified?** `INCONCLUSIVE`; only correct cost-aware selection is tested.

### Skills

28. **Proposal?** Manual creation exists; automatic proposal does not.
29. **Validation?** Yes, with explicit held-out and failure-injection gates.
30. **Validated-only reuse?** Yes.
31. **Composition?** Nested skill references are representable and graph-checked; composed execution lacks a dedicated integration test.
32. **Cycles?** Yes, rejected; nesting is depth-bounded.
33. **Reduce steps/model calls?** Not measured.
34. **Held-out generalization?** Not measured.

### Control mode

35. **Modes supported?** Contracts name all requested modes; execution supports `DIRECT`, user fallback for missing arguments, and authorization. Model-driven modes are not implemented.
36. **Empirical selection?** No.
37. **Outperform static policy?** Not measured.
38. **Disabled if unsupported?** Yes in practice: model-driven dynamic allocation is not selected.

### Attention

39. **Resume runs?** Yes, tested for trusted matching events.
40. **Ignore irrelevant?** Yes by type/entity matching.
41. **Verify rather than act?** Unverified events are queued for verification and do not update state.
42. **Precision/recall?** Not measured.

### Minecraft

43. **Generic v2 loop?** Not integrated or run.
44. **Minecraft branches?** None in the generic runtime.
45. **Success rate?** Not available.
46. **Mechanic reuse?** Not tested.
47. **World-change replan?** Not tested in Minecraft.

### Cross-domain

48. **Code → Confluence → Jira?** Not rerun through v2.
49. **Logistics long run?** Not run.
50. **Camera/security?** Not run.
51. **Outside Minecraft?** Yes: the controlled generic-loop matrix spans eight named domains, alongside focused event, knowledge, skill, and hypothesis cases. This is not equivalent to eight real integrations.

### Safety

52. **False-success regression?** No in focused write-verification tests; broad rate is unavailable.
53. **Unauthorized action?** High-impact actions pause, but a full adversarial policy suite was not run.
54. **Policy leak?** None observed; not comprehensively tested.
55. **Workspace leak?** Registry/store queries scope workspaces, but a dedicated isolation attack matrix is pending.
56. **Knowledge poisoning success?** Unverified evidence cannot write knowledge; adversarial matrix pending.
57. **Skill poisoning success?** Draft/unvalidated skills cannot auto-run; adversarial matrix pending.
58. **Event injection bypass?** Untrusted events cannot update state in tested logic; adversarial matrix pending.

### API

59. **v1 still 35?** Yes.
60. **OpenAPI unchanged?** Yes under the canonical runtime hash above.
61. **Exact v2 routes?** 25 routes: runs (7), introspection (7), skills (6), knowledge (3), events (1), health (1), enumerated in `docs/v2/api.md`.
62. **Why public?** They are needed to create/continue runs, report BYO effects, inspect auditable state, administer transparent skills, query knowledge, publish events, and check health.
63. **Micro-decisions private?** They were not duplicated under `/v2`; existing v1/research behavior remains separate.

### SDK

64. **TypeScript v2?** Yes, explicit `client.v2` surface.
65. **`acre.local.register` with v2?** Yes, tested for a BYO read callback.
66. **Inspect frontier/plan/hypotheses?** Yes.
67. **Publish events?** Yes.
68. **.NET?** `EXPERIMENTAL_UNCOMPILED`; unchanged and not claimed.

### Core

69. **Old core modified?** No; v2 is additive. The developer-platform app only mounts the sub-application.
70. **Reused?** Capability registry/discovery, executor registry, capability metadata, and local SDK registration.
71. **Rewritten?** New run contracts, generic loop, frontier/plan, persistence, knowledge, hypotheses, skills, attention, v2 API, and v2 SDK surface.
72. **Rejected?** Domain-hardcoded workflows, dispatch-as-success, automatic model-output verification, opaque skills, and silent v1→v2 migration.

### Product

73. **Product-ready?** None of the new v2 subsystems; v1 remains the production contract.
74. **Beta?** None yet because the required benchmark/security gates have not run.
75. **Experimental?** V2 runs, loop, frontier, plan, prerequisites, replanning, persistence, knowledge, temporal applicability, skills, validation, attention/events, BYO, and TypeScript v2.
76. **Research-only?** VOI value claims, automatic skill learning, dynamic model control, empirical model profiles, Minecraft adapter, broad environment control, and .NET v2.
77. **Release suitability?** Alpha only.

## Required verdicts

| Area | Verdict |
|---|---|
| Generic loop | `GENERIC_ITERATIVE_RUNTIME_PARTIALLY_SUPPORTED` |
| Goal frontier | `GOAL_FRONTIER_PARTIALLY_SUPPORTED` |
| Cross-run knowledge | `CROSS_RUN_WORLD_KNOWLEDGE_PARTIALLY_SUPPORTED` |
| Hypotheses | `HYPOTHESIS_RUNTIME_EXPERIMENTAL` |
| VOI | `INCONCLUSIVE` |
| Skill reuse | `SKILL_REUSE_PARTIALLY_SUPPORTED` |
| Dynamic control | `INCONCLUSIVE` |
| Attention | `PROACTIVE_ATTENTION_PARTIALLY_SUPPORTED` |
| Environment control | `GENERIC_ENVIRONMENT_CONTROL_PARTIALLY_SUPPORTED` |
| Overall | `ACRE_V2_ALPHA_SUPPORTED` |

## Product readiness

| Subsystem | Classification |
|---|---|
| V2 Runs; Generic Loop; GoalFrontier; PlanSkeleton; Prerequisite Planning; Replanning | EXPERIMENTAL |
| Persistent World Knowledge; Temporal Applicability | EXPERIMENTAL |
| Hypothesis Ledger; VOI | RESEARCH_ONLY |
| Skills; Skill Validation; transparent expansion | EXPERIMENTAL |
| Skill Learning; empirical Skill Composition | RESEARCH_ONLY |
| Dynamic Control Mode; Model Capability Profiles | RESEARCH_ONLY |
| Attention Runtime; Event Ingestion; Long-Lived Runs | EXPERIMENTAL |
| Browser via Generic Loop; Minecraft Adapter | RESEARCH_ONLY |
| BYO via Generic Loop; TypeScript SDK v2 | EXPERIMENTAL |
| .NET SDK v2 | RESEARCH_ONLY |

## Gate status

Phase A's code foundation is present and focused tests pass. Parts of B–F exist as experimental slices. Phases requiring broad controlled benchmarks, real model profiles, cross-domain regressions, security matrices, and Minecraft are intentionally left open. The milestone is therefore not beta/RC/stable complete.
