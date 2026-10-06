# External Benchmark Adapters

The generic adapter surface is `prepare`, `reset`, `observe`, `available_actions`, `execute`, `is_terminal`, `score`, evaluator-only ground truth, metadata and cleanup. Ground truth is never returned to the evaluated agent.

Registered benchmarks:

- LongMemEval and LongMemEval-V2 investigation path
- OSWorld
- Synthetic Hospital
- HealthAgentBench
- SWE-bench Verified

The current workspace has no official checkout, dataset, VM/container or harness for these benchmarks. Each adapter therefore returns `BLOCKED_MISSING_OFFICIAL_CHECKOUT_OR_DATA` rather than synthetic scores. Official source references are recorded in the adapter metadata and artifacts.
