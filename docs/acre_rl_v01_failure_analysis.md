# Failure Analysis

The simulator did not show a success regression for ACRE-RL: 6/6 holdout goals succeeded, matching ACRE-HAND. RL-RAW failed 0/6, supporting the value of the structured feature contract in this small test.

The live Mineflayer comparison completed with ACRE-HAND 5/5 and ACRE-RL 5/5. The learned policy made zero live selections and routed all decisions to the hand selector. The primary failure class is therefore `FALLBACK_TOO_EARLY`, not learned-policy superiority or a causal-model failure. No live automation benefit was established.
