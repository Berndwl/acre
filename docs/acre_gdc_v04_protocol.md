# ACRE-GDC v0.4 / ACRE-SOE protocol

The milestone tests one narrow question: can a stable live operation be represented as having more than one empirically observed outcome without treating the first surprise as causal drift?

Gate order:

1. Gate 0 independently certifies server-authoritative variation.
2. Gate 1 reruns frozen v0.3 on seeds 804, 805, and fresh seed 812 with two source blocks.
3. Gate 2 enables the minimal context-scoped outcome model and bounded resampling.
4. Gate 3 runs nine focused SOE tests plus the preserved v0.3 focused baseline.
5. Gate 4 runs five live replicates per controller at 80/20 and 60/40 with four source blocks. Exact RNG sequence pairing is not claimed.
6. Gate 5 reruns deterministic chain, partial observability, delayed effects, and a server world-shift case.

The resampling bound is two additional physical samples per unresolved surprise event. A failed physical action, changed precondition, goal completion, or bound exhaustion ends the resampling event.
