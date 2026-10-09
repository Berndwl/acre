# ACRE Public API v1.1 — Runs + Goals results

## Outcome

The public model is now lifecycle-based: **Runs execute bounded work; Goals
maintain persistent objectives by spawning normal Runs.** The canonical
OpenAPI contains 55 operations: the original 35 plus exactly 20 Goal
operations, with no `/v2` or `/v1/workflows` route.

The former `/v2` alpha was not present in tagged/released history. Its useful
frontier, plan, hypothesis, knowledge, skill and attention concepts were
migrated; its independent public runtime and SDK namespace were removed from
recommended use.

## Required answers

### API

1. **Yes.** `POST /v1/runs` and `POST /v1/goals` are the two entrypoints.
2. **Yes for request/execution behavior.** Goal metadata is additive and null on standalone Runs.
3. **Yes.** Goal creation evaluates state, waits, or creates bounded child Runs.
4. **Yes: 55.**
5. **Yes.** All original method/path operations remain; existing Run payloads remain valid.
6. **Yes: 20.**
7. **No.**
8. **No.**

### Runtime

9. **Yes.** `GoalController` is separate from `DeveloperPlatformRuntime`.
10. **Yes.** It invokes the existing Run runtime and stores real Run IDs.
11. **Yes.** GoalController performs no capability execution.
12. **Yes.** The shipping test creates observation and mutation Runs.
13. **Yes.** Waiting, paused, blocked and already-satisfied Goals can have no active Run.
14. **Yes.** Failure updates its requirement; it is not an automatic Goal failure.
15. **Yes.** Only `VERIFIED_SUCCESS/PARTIAL` results are ingested, as OBSERVED or VERIFIED provenance.
16. **Yes.** Frontier and plan are recomputed after each child termination.
17. **Yes, basic bounded detection.** Repeated failure signatures and no-progress count are persisted.

### State

18. **Yes.** Frontier requirements are part of the Goal snapshot.
19. **Yes.** Plan nodes are Goal-owned.
20. **Yes.** One persistent Goal ledger spans child Runs.
21. **Yes.** Every evidence item records source Run and Goal revision.
22. **Yes.** Objective changes increment revision; children record revision at start.
23. **Yes, conservatively.** A stale child result is traced and not merged into current Goal state.

### Knowledge

24. **Yes.** The existing workspace/environment store is reused.
25. **Yes.** Only linked records appear under a Goal route.
26. **Yes, when learning policy promotes the observation and scope matches.**
27. **Partially.** Separate records preserve competing observations; richer conflict reconciliation remains experimental.
28. **Yes.** Cancellation never deletes shared records.

### Skills

29. **Yes.** The existing shared store is reused.
30. **Yes.** Applicability creates Goal references; there is no top-level CRUD API.
31. **Partially.** Empirical validation is reused; automatic proposal from repetition remains experimental.
32. **Yes, after validation and applicability matching.**
33. **Yes.** Cancellation does not delete skills.

### Events

34. **Yes.** Global ingress matches workspace Goals.
35. **Yes.** Targeted ingress is supported.
36. **Yes.** `(event_id, goal_id)` is unique.
37. **Yes.** A relevant event re-evaluates a waiting Goal and may create a Run.
38. **Yes.** Policy-mismatched events are stored as ignored and never trigger execution.
39. **Yes.** Paused Goals store events but schedule nothing.

### Run relationship

40. **Yes.** `parent_goal_id`, revision, origin, trigger and target requirements are additive fields.
41. **Yes.** `parent_goal_id` is null and origin is `STANDALONE`.
42. **Yes.** Goal run history returns the actual Run resources/IDs.
43. **Yes.** Detailed action events remain on Run trace; Goal trace contains lifecycle/reconciliation only.

### Restart

44. **Yes.** Waiting Goal snapshots, plans, frontiers and event history reload from SQLite.
45. **Partially.** An active Run ID is preserved and not duplicated while the Run runtime can recover that Run; generic Run durability remains the existing runtime's responsibility.
46. **Partially.** One-active-child and existing Run idempotency prevent normal duplication; crash recovery depends on Run persistence.

### Migration

47. **Frontier, plan, hypotheses and attention** became Goal state/subsystems.
48. **Long-horizon reconcile, replan, event matching and cumulative budgets** became GoalController internals.
49. **Capabilities, executors, verification, knowledge and skills** remain shared services.
50. **The independent `/v2` HTTP runtime, top-level knowledge/skill CRUD, v2 health and recommended `acre.v2` SDK** were removed.
51. **No automatic data migration.** The alpha was unreleased; the mapping/inventory is documented for local development data.
52. **No.** Repository tags/releases show no external v2 contract.
53. **Not applicable;** no alias is mounted.

### SDK

54. **Yes.** TypeScript `acre.runs.run` is unchanged.
55. **Yes.** TypeScript and the small Python client expose `goals.create`.
56. **Yes.** GoalHandle exposes state/frontier/plan/evidence/hypotheses.
57. **Yes.** It exposes Goal-scoped knowledge and skills.
58. **Yes.** TypeScript uses the Goal SSE endpoint.
59. **Yes.** `acre.v2` is removed from the recommended TypeScript surface.
60. **EXPERIMENTAL_UNCOMPILED.** Goal contracts/client methods were added, but this host has no `dotnet` executable, so build/test promotion is not claimed.

### Performance

61. **No architectural regression expected.** Standalone Run never loads Goal state; targeted regression behavior remains green.
62. **Yes.** The Goal store/controller is touched only by Goal imports/routes.
63. **Small deterministic SQLite/reconciliation overhead.** No model call is introduced by reconciliation itself; a formal latency distribution was not run.

### Security

64. **No observed workspace leak.** Goal list/shared lookup are workspace-scoped.
65. **No.** Child Runs retain existing action authorization.
66. **No observed regression.** Dispatch results are not accepted as persistent truth.
67. **No.** Event payload is forced to `UNVERIFIED` and cannot alter policy or state directly.
68. **No direct bypass.** Knowledge writes require verified/observed child output plus opt-in learning policy; conflict refinement remains experimental.
69. **No.** Goal validation delegates to the existing empirical validation gate.

### Product

70. **Yes.** “Do now = Run; maintain over time = Goal” replaces generation-based v1/v2 language.
71. **PRODUCT_READY:** bounded Runs, additive child metadata, route contract, Goal read/control, child Run linkage, verified reconciliation.
72. **BETA:** persistent scheduling, events, maintenance lifecycle, Goal-scoped knowledge/skills, Python Goal handle.
73. **EXPERIMENTAL:** automatic skill proposals, rich knowledge conflicts, cross-process active-Run recovery metrics and long-horizon production soak.
74. **Not yet an unconditional production release.** The API contract and core architecture are supported, but active-child crash recovery and full .NET/long-horizon validation remain release gates.

## Verdicts

- `RUN_BACKWARDS_COMPATIBILITY_SUPPORTED`
- `GOAL_CONTROLLER_SUPPORTED`
- `GOAL_CHILD_RUN_ARCHITECTURE_SUPPORTED`
- `GOAL_EVENT_RUNTIME_SUPPORTED`
- `GOAL_SCOPED_KNOWLEDGE_PARTIALLY_SUPPORTED`
- `GOAL_SCOPED_SKILLS_PARTIALLY_SUPPORTED`
- `V2_TO_GOALS_MIGRATION_PARTIALLY_SUPPORTED`
- `PUBLIC_V1_1_NOT_READY`

The last verdict is intentionally stricter than route completion: it reflects
the unclosed active-child crash-recovery and full SDK parity gates rather than
inflating the implementation result.
