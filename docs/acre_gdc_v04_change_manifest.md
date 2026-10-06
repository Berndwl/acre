# ACRE-GDC v0.4 change manifest

Added:

- `src/acre/benchmarks/agents/qwen_plan_executor.py`: context-scoped outcome evidence, bounded resampling, persistence, telemetry, explicit drift evidence.
- `src/acre/core/types.py`: minimal `ActionCandidate.expected_effects` extension.
- `scripts/run_acre_soe_gate0.py`: independent 20-trial live certification.
- `scripts/run_acre_soe_live.py`: frozen and paired live controllers.
- `scripts/run_acre_soe_deterministic_regression.py`: live deterministic/world-shift regression.
- `scripts/rebuild_acre_soe_aggregate.py`: reproducible aggregate statistics.
- `tests/test_acre_soe_v04.py`: nine focused SOE tests.

The existing v0.3/live-v0.1 result directories were not overwritten. The v0.3 controller was run with SOE disabled for the control rows.
