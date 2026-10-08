# Control modes

The contracts name `DIRECT`, `ARGUMENT_ONLY`, `SEMANTIC_ACTION`, `MODEL_SELECT`, `FULL_MODEL`, `ASK_USER`, and `ESCALATE`.

The alpha selector executes `DIRECT` when required arguments are already available. Missing required arguments currently produce an `ARGUMENT_ONLY` trace decision followed by `WAITING_FOR_USER`; no model binder is invoked. High-impact capabilities pause for explicit authorization.

Therefore the type system is broader than the implemented selector. Empirical model capability profiles, actual semantic/model modes, escalation, and a calibrated dynamic allocation benchmark are not implemented and must not be described as supported.
