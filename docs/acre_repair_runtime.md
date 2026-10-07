# Postcondition-guided repair

Repair begins from failed observable effects, not from a generic retry instruction.

- Partial transition: repair only missing effects.
- Unknown outcome: verify before retry.
- Failed precondition: observe or repair the precondition.
- Repeated unchanged failure: stop with `NO_PROGRESS`.
- Exhausted budget: `FAILED_REPAIR_BUDGET`.

Full replay of a partially successful action can duplicate or overwrite completed work. In the benchmark, targeted partial handling raised safe success from 66.7% to 80.0%. Removing repair entirely reduced it to 40.8%.

Repair stays deterministic in v0.1. A language model may later interpret genuinely semantic output, but it cannot self-certify an effect or override action policy.

