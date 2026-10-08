# Generic run loop

`POST /v2/runs` accepts a goal plus structured requirements. If requirements are omitted, v2 may derive simple requirements from registered capability effects and authority metadata. It refuses a goal that provides neither usable requirements nor suitable capabilities.

Each cycle updates the GoalFrontier, marks executable PlanSkeleton nodes, checks completion and budgets, chooses an eligible requirement, discovers a capability, selects a control mode, prepares and executes one action, verifies the observed effect, records evidence, and replans.

Managed execution uses the existing executor registry. `BYO_EXECUTOR` pauses with `WAITING_FOR_EXECUTOR`; the caller reports results to the action result endpoint. A BYO write with a verification capability creates a separate read action. Dispatch is never treated as proof of effect.

Loop protection combines a signature of the open frontier, selected requirement, capability, and state with budgets for steps, actions, observations, writes, replans, experiments, model calls, runtime, and consecutive no-progress cycles.

Restart support restores the persisted action ledger and idempotency keys. The alpha tests prove completed writes are not repeated when a completed run is reloaded. Crash recovery during every possible dispatch/report boundary still needs fault-injection coverage.

`python scripts/run_acre_v2_generic_benchmark.py` executes the controlled Generic Run Loop Benchmark v0.1: 80 scenarios across eight domains, including 32 scenarios with at least four action cycles. It is a deterministic architecture test, not evidence for real-world domain or model generalization.
