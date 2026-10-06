# ACRE-TER v0.1 Forensic Audit

The full LC-v0.2 suite contains 658 stale rows and 11 independent stale roots; the integrated run contains 64 stale rows from 2 roots. The dominant roots are supplier availability contradictions, not goal-local plan leakage. Root cascades and downstream actions are in `root_causal_stale_events.csv`.

The 811 integrated insufficient-stock loops are recorded separately because they are not represented as supplier-unavailable stale rows; current-state applicability is tested directly in the focused historical regression.
