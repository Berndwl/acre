# ACRE reference isolation

The v0.1 integrity benchmark uses separate immutable contracts:

- `ActorTask`: goal, current state, allowed actions, UI/failure context.
- `EvaluationSpec`: expected action and independently scored backend effects.

`ActorTask` contains none of the forbidden evaluator fields. The browser executor accepts only a `Proposal`; it does not import or accept `EvaluationSpec`. The scorer is the only runtime component that consumes expected effects.

The anti-leak contradiction forced `notifications=false` while the evaluator expected `true`. Edge executed `false`, the backend remained false, and the scorer returned `VERIFIED_FAILURE`. The wrong-action canary forced `CANCEL` instead of `UPDATE`; Edge executed `CANCEL` and the scorer failed it. Across the empirical matrix, all 200 parsed proposals equalled executor input and zero proposal-execution mismatches occurred.

Verdict: **CONTROL_INTEGRITY_SUPPORTED**.
