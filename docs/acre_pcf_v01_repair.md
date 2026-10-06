# PCF Narrow Repair

The repair adds no new memory, temporal, stochastic, or planning subsystem. Supply-chain observations now expose generic `effect_state_authoritative` and `pending_effects` telemetry. `GoalRelevanceEngine.build_plan_skeleton` uses current plus pending effects for such adapters and does not treat execution counters as durable satisfaction. Legacy adapters without the flag retain the prior execution-count behavior, preserving the existing focused contract.

This directly addresses the observed transition: operation executed ≠ resulting goal-relevant state still present. It also prevents duplicate ordering while a delayed effect is pending.

Files changed: `src/acre/core/goal_relevance.py`, `src/acre/benchmarks/domains/supply_chain/transfer_gate.py`, and focused PCF tests. No forgetting, decay, retrieval, RL, Bayesian, or general stochastic-planner logic was added.
