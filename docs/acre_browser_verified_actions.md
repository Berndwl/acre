# ACRE verified browser actions

Frontend feedback is not success authority. Each mutation is checked against independent backend state.

ACRE_DECISION completed 30/40 tasks and produced ten frontend-success/backend-failure outcomes. ACRE_VERIFIED re-observed the failed postconditions, repaired only missing values and completed 40/40. It recovered 10/10 attempted repairs and reduced false success from ten to zero. ACRE_HYBRID completed 40/40 and recovered 12/12 repairs.

Delayed effects were observed within a bounded settling window; no delayed task caused a duplicate repair action. The separate blind-retry and reobserve-only baselines were not implemented, so the result supports postcondition-guided repair over no repair, not over every possible retry policy.

Verdict: **VERIFIED_BROWSER_ACTIONS_SUPPORTED** and **POSTCONDITION_BROWSER_REPAIR_SUPPORTED**, scoped to this controlled benchmark.
