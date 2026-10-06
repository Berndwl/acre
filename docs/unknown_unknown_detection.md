# ACRE-RW: Unknown-Unknown Detection

## 1. The Need for Inadequacy Detection

Standard LLM agents fail when their initial hypothesis set is flawed: they continue cyclically ranking wrong candidates or hallucinations.
In ACRE-RW:
> Saying **"MY CURRENT EXPLANATIONS ARE INADEQUATE"** is an explicit, successful epistemic state.

---

## 2. Inadequacy Triggers

The `HypothesisSpaceMonitor` continuously monitors the investigation and triggers `HYPOTHESIS_SPACE_INADEQUATE` upon:
1. **Complete Candidate Elimination**: All active hypotheses have been contradicted by observations.
2. **Repeated Prediction Mismatches**: Consecutive predictions fail across active hypotheses.
3. **Negligible Information Gain**: Consecutive experiments produce negligible information gain ($IG < 0.01$).
4. **Persistent Conflict**: Unresolvable Belnap lattice conflicts persist across steps.

---

## 3. Search Broadening Mechanisms

When inadequacy is detected, the monitor emits specific recovery recommendations:
- Expanding AST traversal depth from 1 to 3 hops
- Requesting alternative novel mechanisms from the LLM with negative constraint prompts
- Broadening git diff range to older revisions
- Injecting active runtime probes and OpenTelemetry distributed tracing
