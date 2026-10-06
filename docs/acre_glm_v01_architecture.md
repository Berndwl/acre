# ACRE-GLM v0.1 Architecture

The minimal repair introduces a generic goal lifecycle boundary in `AdaptiveACREAgent`:

- durable knowledge remains persistent: hypotheses, skills, validated operations and outcome evidence;
- goal-local state is reset at a new `(goal_instance_id, goal_version)` boundary: plan execution counts, plan skeleton, repair context, prediction trajectory, mismatch streaks and resampling context;
- each goal receives a plan instance identity and each plan node receives a scoped instance identity;
- plan satisfaction may be grounded in the current observed state, not only in prior execution counts.

No supply-chain-specific reasoning type was added and no temporal aging or forgetting policy was introduced.
