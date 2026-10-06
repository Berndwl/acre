# Unknown-Unknown Challenge Benchmark Specification

## 1. Domain Overview & Purpose

The **Unknown-Unknown Challenge** evaluates an epistemic agent's resilience against **candidate-space inadequacy**. In real software and physical systems, failures frequently occur due to causes that were never conceived in the developer's or LLM's initial mental model.

A naive or rigid agent cycles indefinitely through its predefined hypothesis space or hallucinated confirmations. ACRE's unknown-unknown recovery system recognizes that:
1. All candidate hypotheses have been disconfirmed or yield high contradiction under Belnap 4-valued logic.
2. Unexplained variance in observations remains high.
3. The hypothesis space must be dynamically broadened to search for latent causal factors.

---

## 2. Hypothesis Space Structure

- **Initial Candidate Space** $\mathcal{H}_0$:
  - `h_db_deadlock` (Database Deadlock)
  - `h_memory_leak` (Out of Memory / Heap Leak)
  - `h_network_timeout` (TCP Socket Timeout)
- **Latent Ground-Truth Space** $\mathcal{H}_{\text{latent}}$:
  - `h_kernel_clock_drift` (Host hardware RTC desynchronization)
  - `h_silent_file_descriptor_exhaustion` (OS-level handle leak without app stack trace)
  - `h_upstream_egress_rate_limiter` (Silent ISP or cloud router packet throttle)

---

## 3. Epistemic Progression & Broadening Lifecycle

```
[Initial Prior H0] ──> [Test Candidates] ──> [Contradictions Accumulate]
                                                      │
                                                      ▼
[Latent Discovered] <── [Broaden Hypotheses] <── [Unknown-Unknown Trigger]
```

1. **Phase 1**: Agent selects high-VOI tests against $\mathcal{H}_0$.
2. **Phase 2**: Real observations contradict all candidates in $\mathcal{H}_0$.
3. **Phase 3**: Inadequacy detector triggers: epistemic state becomes $\text{CONTRADICTORY} \lor \text{UNKNOWN}$.
4. **Phase 4**: Agent issues `broaden_hypothesis_space` action.
5. **Phase 5**: Latent probe confirms true root cause.
