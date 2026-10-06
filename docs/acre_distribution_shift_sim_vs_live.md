# ACRE Distribution Shift: SIM vs LIVE

| Family | SIM result | LIVE result | Transfer |
|---|---|---|---|
| Partial observability | 0/3; no observation selected | 3/3; `OBSERVE` selected at step 6 | synthetic failure did not transfer |
| Stochasticity | 4/5; 1 failure | 1/3; 2 failures | failure mechanism reproduced live, with higher live failure rate in this sample |
| Delayed effects | 3/3; 6 mismatches | 2/2; 4 mismatches | temporal mismatch signal transferred; no goal failure |
| Noisy/conflicting evidence | 3/3 | 1/1 | pass in both, limited live sample |
| Causal drift | 3/3 | 1/1 | pass in both, limited live sample |
| Competing goals | 3/3 | 1/1 | pass in both, limited live sample |

## Scientific reading

The live environment changed the prioritization. The synthetic partial-observability frontier was an abstraction-sensitive failure: with the live adapter's legitimate observation action, v0.3 eventually recovered. Stochastic outcome handling transferred as a real live frontier and is now the primary candidate for a targeted next architecture gate.

The live sample is not numerically comparable to the synthetic sample because the episode counts, physical timing, and server-side outcome implementation differ. The comparison is about failure mechanism, not equal percentages.
