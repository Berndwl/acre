# ACRE-DS-LIVE v0.1 Next Frontier

## Recommendation

Do not implement a broad v0.4 architecture during this gate. The live evidence justifies one focused next experiment:

### Priority 1: live stochastic outcome modelling

The same frozen v0.3 controller failed in 2/3 live stochastic episodes after server-random alternative outcomes. A next gate may evaluate bounded resampling, empirical outcome confidence, and selective rule invalidation, but must be a separate architecture experiment with its own frozen baseline.

### Priority 2: temporal prediction windows

Delayed outputs caused 4 live prediction mismatches while both goals succeeded. This is a secondary calibration frontier, not yet the primary architecture justification.

### Do not prioritize observation planning yet

The synthetic observation failure did not reproduce live. v0.3 selected the real observation action after exploration and completed 3/3 episodes. A harder live partial-observability design may be warranted later, but current evidence does not justify a v0.4 observation planner by itself.

All prior v0.3 identity, ordering, resource, persistence, and plan-skeleton certifications remain unchanged.
