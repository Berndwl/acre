# ACRE-GDC v0.2 Change Manifest

## Scope and isolation

v0.1 artifacts remain in `results/benchmarks/acre_goal_directed_composition/`. v0.2 artifacts are isolated in `results/benchmarks/acre_gdc_v02/`. The v0.2 wrapper enables dynamic repair and changes the output directory/version only through environment defaults; the original runner remains v0.1-compatible when those defaults are absent.

## v0.2a — audit-only gate

- Added `scripts/run_gdc_v02_gate1_audit.py` and its JSON evidence artifact.
- Confirmed Test C operation coverage and proposal recall are both 1.0.
- No policy, planner, or runtime action-space injection was used.

## v0.2b — dynamic frontier repair

- `src/acre/benchmarks/agents/qwen_plan_executor.py`
  - Added a feature-gated repair mode (`enable_dynamic_repair=False` by default).
  - Parses missing-ingredient quantity evidence.
  - Retains a failed producer as `CONTRADICTION` instead of treating a quantity/precondition mismatch as impossibility.
  - Applies operation-local input quantity overrides.
  - Tracks frontier version, invalidating evidence, retained/affected candidate nodes, repair actions, stale-path actions, and quantity revisions.
  - Prioritizes a producer of the newly observed missing quantity during `REGIME_R_REPAIR`.
- `scripts/run_gdc_validation.py`
  - Added isolated result/version configuration.
  - Preserved scoreboard metadata through the worker adapter.
  - Added scoreboard condition to Test D’s `transform_01` recipe.
  - Expanded scenario hashing to cover recipe and world-shift metadata.
  - Added repair metrics to episode and paired CSVs.
- `scripts/run_gdc_v02_validation.py`
  - Isolated v0.2b live runner; old/control episodes keep dynamic repair disabled.
- `scripts/analyze_gdc_v02.py`
  - Produces `aggregate_analysis.json` from completed traces/CSVs.
- `tests/test_gdc_v02_repair.py`
  - Five focused regression tests for contradiction retention, quantity revision, operation locality, alternative producers, and v0.1 feature-gating.

## Benchmark representation correction discovered during Gate 2

Test D’s original representation made the revised requirement infeasible: three quartz blocks existed, but two could be consumed before the step-6 shift, leaving fewer than the new requirement of three. The v0.2 scenario adds two quartz sources. This is a benchmark-feasibility correction, not oracle injection; the v0.1 result directory is not rewritten.

## Verification

- Focused suite: 19 passed.
- Gate 1: operation coverage PASS, proposal recall 1.0.
- Live v0.2b A–F run: 5/6 GDC goals achieved; Test C remains a composition failure.
- Full repository suite is not claimed as passing because the existing environment has Torch DLL, `pydantic_core`, and NumPy ABI/collection failures documented during the v0.1 handoff.
