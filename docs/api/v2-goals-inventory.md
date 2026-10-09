# v2 to Goals inventory

This inventory was captured before the v1.1 refactor. The `/v2` alpha was
present only as uncommitted workspace code: the repository has no release tag
for it and the committed history identifies v1 as the public release. It is
therefore removed from the canonical HTTP surface rather than retained as a
public compatibility API.

| Existing item | Classification | v1.1 destination |
|---|---|---|
| `POST /v2/runs` and the adaptive run identity | MIGRATE_TO_GOAL | `POST /v1/goals`; a Goal owns durable objective state |
| `/v2/runs/{id}` lifecycle and introspection | MIGRATE_TO_GOAL | the 18 goal-scoped lifecycle/introspection operations |
| `/v2/runs/{id}/actions/{id}/result` | REUSE_AS_RUN_INTERNAL | existing v1 Run/Action result reporting; child Runs remain normal Runs |
| adaptive `advance` execution loop | REUSE_AS_RUN_INTERNAL | split: GoalController reconciles; existing `DeveloperPlatformRuntime` executes |
| requirements/frontier/plan/hypotheses contracts | MIGRATE_TO_GOAL | durable Goal-owned state |
| v2 knowledge store | SHARED_SERVICE | internal shared store, exposed only through a Goal-scoped view |
| v2 skill store and validation | SHARED_SERVICE | internal shared store, exposed only through a Goal-scoped view and validation route |
| v2 attention-event store | MIGRATE_TO_GOAL | Goal event ingress, relevance, dedupe and history |
| `/v2/skills*`, `/v2/knowledge*` | REMOVE_FROM_PUBLIC_SURFACE | no top-level v1 resource routes |
| `/v2/events` | MIGRATE_TO_GOAL | `POST /v1/goals/events` and targeted Goal events |
| `/v2/health` | REMOVE_FROM_PUBLIC_SURFACE | canonical `/health` reports v1.1 |
| TypeScript `client.v2` | REMOVE_FROM_PUBLIC_SURFACE | `client.goals` and `GoalHandle`; v1 Run SDK unchanged |
| generic v2 benchmark and 80 scenarios | RESEARCH_ONLY | retained as repository research evidence, not a product endpoint |
| v2 API/docs/tests | REMOVE_FROM_PUBLIC_SURFACE | replaced by run-vs-goal docs and v1.1 contract tests |
| capability discovery, executors and action verification | SHARED_SERVICE | unchanged v1 services used by every child Run |

The key invariant is that a Goal never executes a capability itself. It creates
a bounded v1 Run, observes the Run's verified result, and then reconciles the
Goal frontier.
