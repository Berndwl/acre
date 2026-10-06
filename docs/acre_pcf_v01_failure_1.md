# PCF Failure 1 — order_026

`order_026` was created on day 76 with deadline day 91. At interaction 305 ACRE correctly ordered component B from supplier G. At interaction 309 it correctly reserved the delivered B. The first causally important failure was the next decision, interaction 310: the candidate `ORDER:supplier_G:order_G` was present and physically applicable, but its PlanSkeleton node was marked `SATISFIED` solely from `executed_runs=1` (`GOAL_LOCAL_EXECUTION`) even though current B inventory was zero and no B delivery was pending. The selector therefore suppressed the valid recovery candidate and repeatedly selected component-A actions.

The trace shows this was not a temporal-evidence invalidation, skill invalidation, prediction mismatch, or dynamic-repair failure. The candidate was generated, but plan satisfaction overrode current resulting state. The counterfactual re-order of supplier G would have restored the missing prerequisite and preserved a feasible route before the deadline.

Classification: `PLAN_COMPOSITION_FAILURE` with an effect-state verification defect. It is a reproducible architectural failure, not a generic memory-aging failure. The frozen behavior reproduced in 4/4 fresh seeds.
