# Systems Lab Architecture

```text
FoundationModelProvider ─┐
WorldModelProvider ──────┼─> Systems Lab controller ─> EnvironmentAdapter
PolicyProvider ──────────┘              │                    │
                                       └─> ACRE evidence     └─> verified result
```

Every playground implements a common environment-style surface: reset, observe, goals, available actions, execute, advance time, ground truth and goal satisfaction. The `SystemsLabSession` is generic and does not know domain semantics.

The initial implementation uses deterministic mock providers and seeded simulators. Model calls, proposals, predictions, ACRE beliefs and environment observations retain separate provenance labels. A prediction or learned action never mutates truth without a resulting environment observation.
