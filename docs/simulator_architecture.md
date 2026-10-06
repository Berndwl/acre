# Simulator Architecture

`ScenarioSimulator` is the common adapter interface:

- `reset(seed, preset)`
- `getGroundTruth()` / `get_ground_truth()`
- `getObservableState()` / `get_observable_state()`
- `getAvailableActions()` / `get_available_actions()`
- `execute(action, params)`
- `advanceTime(amount)` / `advance_time(amount)`
- `getGoals()` / `get_goals()`
- `isGoalSatisfied()` / `is_goal_satisfied()`

The simulator is the causal authority. `UseCaseLabSession` only consumes generic observations and action metadata, maintains provenance-aware beliefs and exposes a GoalFrontier. Domain code never mutates ACRE core internals.

Presets are deterministic-first (`easy`, `dynamic`, `adversarial`) and every session records its seed. Domain entities are canonical strings, not simulator object references.
