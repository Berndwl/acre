# GoalFrontier and PlanSkeleton

A requirement contains an id, type, human description, machine-checkable target, dependency ids, optional capability/query, arguments, priority, and optionality.

Supported public requirement types include observation, state, precondition, resource, quantity, policy, user decision, action, verification, and knowledge requirements. Statuses include `OPEN`, `SATISFIED`, `PARTIALLY_SATISFIED`, `BLOCKED`, `CONFLICTED`, `STALE`, `FAILED`, and `NOT_APPLICABLE`.

Targets currently support `exists`, `equals`, `contains`, `gte`, `lte`, and `truthy`. Dependencies form a partial order: only nodes whose dependencies are satisfied become executable. After every result, input, authorization, trusted event, or resume, the frontier and plan are revised.

The current alpha marks changed prerequisites on the next frontier update, but comprehensive invalidation of already-completed downstream side effects has not yet been benchmarked.
