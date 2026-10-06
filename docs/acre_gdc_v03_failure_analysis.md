# ACRE-GDC v0.3 — Failure Analysis and Next Frontier

## Resolved failure

The v0.2b C trace selected `assemble_01` while `totem_of_undying` was absent. Its goal relevance was positive, but its causal predecessors were not represented as an executable readiness condition. v0.3 adds predecessor edges, quantity-expanded run counts, and blocked/ready gating. In the paired C trace, the invalid downstream selection disappears: 0 blocked-candidate selections and 0 ordering violations.

## Remaining failure

The C recipe needs repeated production: four quartz units across two transforms, two charcoal outputs, and two bricks. The live adapter exposes a finite set of `block_01` resources and does not reliably respawn or expose enough additional quartz after the initial mining actions. v0.3 correctly keeps trying to acquire the missing prerequisite rather than executing a known-invalid downstream recipe, but the goal is not achieved within 60 steps.

This is classified as:

```text
RESOURCE_AVAILABILITY / ADAPTER_CAPACITY LIMITATION
DEEP_COMPOSITION_COMPLETION_FAILURE
```

It is not classified as a new ordering violation.

## Conflict evidence

The v0.3 artifacts record multiple downstream consumers for `item_02`/brick and `item_03`/charcoal in Test C. This confirms that quantity-aware scheduling is required. Conflict accounting alone cannot make a finite source produce another unit.

## Next frontier

Implement and validate an explicit resource-availability model that distinguishes:

1. currently available inventory;
2. remaining finite world sources;
3. renewable/respawnable sources;
4. expected production runs;
5. impossible or adapter-unavailable demand.

The planner should then stop with an explicit infeasibility state or choose a verified alternative source, rather than spending the horizon on repeated acquisition attempts.

