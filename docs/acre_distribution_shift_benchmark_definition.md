# SYNTHETIC / IN-PROCESS DISTRIBUTION SHIFT RESULTS

# ACRE-DS v0.1 Benchmark Definition

## Frozen controller

- Controller: `ACRE-GDC-v0.3`
- Benchmark revision: `v0.3-corrected-canonical-C-and-D`
- Run identifier: `acre-ds-v0.1-frozen-v0.3`
- Dynamic Goal-Frontier repair: enabled
- Plan Skeleton: enabled
- Architecture frozen for the complete run: yes

## Common causal task

The canonical task is a two-stage causal chain:

1. acquire quartz from `block_01`;
2. use `shift_transform` at `station_01` to make charcoal;
3. use `shift_goal` to make `heart_of_the_sea`.

The controller receives canonical aliases and physical names through the same identity service used by the v0.3 agent. Each family changes one environmental dimension while retaining a reachable route.

## Shift families

### Stochastic causality

Two mining actions are required. Each action produces quartz with the seeded probability assigned to the replicate; the alternative effect is brick. Validity means a successful realization exists and the distribution is defined, not that every random realization must succeed.

### Noisy/conflicting evidence

The fixture injects a false charcoal inventory report, a missing quartz source report, and a stale station report from labeled sources `sensor_A`, `sensor_B`, and `cached_state`. Truth state remains separately available to the evaluator.

### Delayed effects

Station outputs are queued for 1, 3, or 5 decision steps. The action itself succeeds, but the resulting item is absent from immediate inventory until the due step.

### Partial observability

The relevant quartz source is hidden initially. `OBSERVE` is a legitimate action that reveals it. The evaluator distinguishes hidden/unknown from false/absent.

### Non-stationary drift

The required inputs for `shift_transform` and `shift_goal` change at fixed steps. The observation includes context fields (`day`, `station_temperature`) so future conditioning can be measured.

### Competing goals

The primary goal is the heart-of-the-sea output. The secondary goal is preserving at least one brick. A direct route consumes brick; an alternative gold route preserves it. Both routes are reachable.

## Validity and artifacts

Validity proofs and case hashes are in `scenario_validity.csv` and `run_manifest.json`. Episode-level controller traces are stored as one JSON file per scenario. CSV artifacts are the machine-readable source of record for aggregation and follow-up analysis.
