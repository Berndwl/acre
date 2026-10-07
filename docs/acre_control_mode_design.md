# ACRE control-mode design

Control is allocated by responsibility, not by model name.

| Mode | Model responsibility | Current status |
|---|---|---|
| CONTROL_DIRECT | None | PRODUCT_READY |
| CONTROL_ARGUMENT_ONLY | Bind a selected capability's arguments | BETA |
| CONTROL_SEMANTIC_ACTION | Emit one action from a narrow vocabulary | RESEARCH_ONLY |
| CONTROL_MODEL_SELECT | Select within an ACRE-reduced set and bind | EXPERIMENTAL |
| CONTROL_FULL_MODEL | Decide need, capability and arguments | RESEARCH_ONLY |
| CONTROL_ESCALATE | Defer to a stronger route, user or missing evidence | RESEARCH_ONLY |

The allocator consumes goal, known state, candidates, risk and an empirical profile. It first respects deterministic completion and action policy. It then uses frozen profile thresholds. It contains no `if gemma` or `if qwen` rule.

The v0.1 allocator is intentionally transparent, but the experiment falsified its current granularity and thresholds: sparse capability profiles produced excessive escalation. A production successor needs sample-count-aware pooling, explicit confidence bounds, separate ASK_USER/RETRIEVE/LARGER_MODEL escalation targets, and holdout gates.

Execution remains separate from preparation. `DISPATCHED != SUCCEEDED`; side-effecting operations define postconditions and must be checked against actual fixture or world state.

