# Provider Contracts

`FoundationModelProvider` proposes hypotheses or strategies. `WorldModelProvider.predict(state, action)` returns a prediction, never a verified state. `PolicyProvider.select(state, candidates)` chooses behavioral candidates but cannot write ACRE truth. An environment adapter owns ground truth and consequences. `Evaluator`-style outputs are represented in the seeded experiment records.

Supported model profiles are `NONE`, `SMALL_LOCAL`, `LARGE_LOCAL`, `REMOTE_FRONTIER` and `MOCK_DETERMINISTIC`. Profiles describe capability and cost classes; core routing must not branch on vendor/model names.
