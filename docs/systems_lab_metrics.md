# Systems Lab Metrics

Shared trace fields include episode, step, state fingerprint, goal, observations, beliefs, uncertainties, available actions, model calls, hypotheses, predictions, selected action, actual result, reward and goal progress.

Primary metrics by gate:

- Causal Science: experiments until causal target recovery, false promotions, experiment cost, information gain.
- Race Teacher: environment interactions to target, clean-lap episodes, crashes, adaptation interactions after shift.
- Model Arbitration: task success, cost, latency/call proxies, large-model calls, unnecessary escalation and missed escalation.
- LifeOps: useful intervention precision, missed important events, unnecessary interruptions, NO_ACTION accuracy and attention load.
- Robot Skills: task success, steps, skill reuse/failure, reasoning calls and novel-context recovery.

The integrated metric `INTELLIGENCE_COST_PER_SUCCESSFUL_GOAL` remains planned until LifeOps and arbitration are independently evaluated.
