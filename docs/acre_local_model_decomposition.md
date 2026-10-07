# Local-model decomposition: what survived falsification

The broad architectural claim survived only partially.

What held:

- Deterministic DIRECT completion produced the best Gemma aggregate result: 43.8% versus 27.5% full-model control.
- Capability preselection preserved 25% success as the pool grew from 5 to 50 tools, while full-model success fell to zero at 20 and 50.
- Verification eliminated false success on 20 controlled cross-domain execution failures.
- Qwen improved materially under narrow control: argument-only and dynamic both reached 50% on its 32-task comparator.
- A novel capability was safely escalated from metadata and schema without model-specific tuning.

What did not hold:

- Gemma argument-only was not generally strong outside browser tasks.
- Capability-level profiles did not materially beat domain/global/static policies.
- The frozen dynamic allocator over-escalated and lost to the simpler direct hybrid.
- Native function syntax success did not translate into semantic correctness.

The justified product model is therefore narrower: use DIRECT whenever authoritative state and arguments permit it; use capability preselection to shrink toolsets; enable argument-only selectively where local evidence supports it; always verify side effects; and keep dynamic profile routing experimental until better calibrated.

