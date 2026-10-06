# ACRE-GDC v0.3 — Change Manifest

## Implementation

- Added `PlanNode` and quantity-aware plan-skeleton construction in `src/acre/core/goal_relevance.py`.
- Added optional plan-skeleton execution, readiness gating, execution counts, and composition telemetry in `src/acre/benchmarks/agents/qwen_plan_executor.py`.
- Added opt-in propagation and result fields in `scripts/run_gdc_validation.py`.
- Added the paired A–F validation runner in `scripts/run_gdc_v03_validation.py`.
- Added six focused composition tests in `tests/test_gdc_v03_composition.py`.

## Compatibility

The new behavior is feature-gated. Existing v0.1/v0.2 callers keep plan-skeleton execution disabled unless `enable_plan_skeleton=True` or `ACRE_GDC_PLAN_SKELETON=1` is set.

## Outputs

The validation run writes isolated artifacts under `results/benchmarks/acre_gdc_v03/`, including paired results, episode traces, plan nodes, recomputations, ordering violations, resource dependencies/conflicts, decision reasons, hashes, and aggregate analysis.

## Verification

The focused suite covering v0.3 composition, v0.2 repair, canonical identity, goal-directed composition, and persistence phase C completed with 25 passed tests. The full repository suite remains environment-blocked by pre-existing dependency/runtime issues documented in the handoff: Torch DLL loading, missing `pydantic_core`, and NumPy ABI mismatches.

