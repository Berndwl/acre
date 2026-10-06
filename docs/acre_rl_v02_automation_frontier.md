# Automation–Robustness Frontier

The machine-readable frontier is in `results/benchmarks/acre_rl_v02_policy_trust/automation_frontier.csv`.

| Regime | Automation | Success | Interpretation |
|---|---:|---:|---|
| T0 HAND_ONLY | 0.0% | 100.0% | Safe baseline |
| T1 VERY_CONSERVATIVE | 0.0% | 100.0% | Safe but no automation |
| T2 BALANCED | 0.0% | 100.0% | Safe but no automation |
| T3 AGGRESSIVE | 0.0% | 100.0% | Safe but no automation |
| T4 RL_ALWAYS | 98.6% | 0.0% | Catastrophic overtrust |

The observed frontier is therefore degenerate: the tested trust signals do not expose a safe operating point between HAND and RL_ALWAYS. Maximizing automation alone is not a valid objective.
