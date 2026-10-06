# Systems Lab Failure Taxonomy

The lab retains first-causal-failure discipline. Required classes are:

`MODEL_HALLUCINATION_ACCEPTED_AS_TRUTH`, `MODEL_PROPOSAL_FAILURE`, `ACRE_WRONG_EXPERIMENT_SELECTION`, `ACRE_OVER_INVESTIGATION`, `RL_SAMPLE_INEFFICIENCY`, `RL_POLICY_OVERFIT`, `SKILL_OUT_OF_CONTEXT`, `WORLD_MODEL_MISMATCH`, `WORLD_MODEL_OVERTRUST`, `MODEL_ROUTING_FAILURE`, `UNNECESSARY_LARGE_MODEL_CALL`, `MISSED_MODEL_ESCALATION`, `USER_ATTENTION_OVERLOAD`, `NO_ACTION_FAILURE`, `SIMULATOR_INVALID` and `BENCHMARK_EXPLOITATION`.

For each failure report the first state where another reasonable system decision could have prevented the later symptom. A model disagreement is proposal disagreement, not Belnap conflict, until environment evidence supports a world contradiction.
