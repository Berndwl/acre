# Goal Lifecycle Failure Analysis

The predecessor run's first causally important bad decision was `RESERVE_STOCK:reserve_B` after the active order had changed and the physical stock was zero. The preceding telemetry showed prior plan execution state crossing goal boundaries. This gate treats that as a goal-local plan-state residue mechanism, not as proof that durable causal knowledge was stale.

Residual failures are classified only after checking whether the new goal received a fresh plan instance, whether execution counts were empty at activation, and whether current physical state was available as a satisfaction basis. A failed goal after clean scoping is not automatically an architecture failure; environmental infeasibility and domain-adapter behavior remain separate possibilities.
