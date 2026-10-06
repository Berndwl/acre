# ACRE Decision-Relevant Information Gain v0.3

## Research question

Can a goal-conditioned epistemic controller acquire lower-cost information than domain-agnostic uncertainty heuristics while preserving task success across different partially observed environments?

## Frozen mechanism

The shared selector performs discrete counterfactual branch analysis:

1. determine whether `U=true` and `U=false` imply different best decisions;
2. estimate whether an available information action resolves that blocking unknown;
3. reject temporally inapplicable evidence;
4. rank remaining actions by `decision impact × resolution power ÷ cost`;
5. emit `STOP_GATHERING` when no unresolved item can change the current decision.

The selector contains no domain names, action IDs, domain-specific weights or hidden evaluator truth. Its frozen SHA-256 is recorded in `results/drig_v03/selector_freeze.json`.

## Five environments

- Vision: front/top/side/multi-view camera actions, aliasing, hidden grasp property, stale views and object rotation prerequisites.
- Causal: correlation probes, irrelevant interventions, full graph sweeps and targeted replicated interventions. Decision sufficiency is evaluated separately from full-model recovery.
- Debugging: logs, lint, targeted tests, configuration/test mapping and expensive full-suite execution.
- Troubleshooting: status/network/power/service-panel diagnostics with redundant, current and stale checks.
- LifeOps: previous action, weather, passive device/presence checks and an explicitly expensive user interruption.

Every environment includes irrelevant uncertainty, expensive globally informative observations, cheap decision-sufficient checks, misleading local confidence, no-action cases, multi-step cases, unnecessary-model cases and semantically ambiguous cases.

## Experimental discipline

- Development domains: vision and causal.
- Held-out domains: debugging, troubleshooting and LifeOps.
- Seeds: 20 fixed seeds (`301..320`).
- Instances per seed/domain: 10.
- Selector frozen before held-out evaluation.
- Controlled LLM conditions use transparent deterministic semantic-provider profiles. They are useful for policy isolation but are not hosted-model capability claims.
- Oracle has evaluator access only and is never exposed to an agent.

## Baselines

`RANDOM`, `GREEDY_CONFIDENCE`, `MAX_ENTROPY`, `COST_NORMALIZED_INFORMATION_GAIN`, `LLM_ONLY`, `ACRE_NO_LLM`, `LLM_PLUS_ACRE`, `ORACLE`, plus the mandatory `ACRE_ALWAYS_INVESTIGATE` stop-gathering ablation.

