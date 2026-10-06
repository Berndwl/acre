# External Validation Gate v1 Baseline

Captured 2026-10-05 before any official benchmark score was produced.

## Benchmark status

| Benchmark | Status | Local root | Blocker |
|---|---|---|---|
| LongMemEval | `BLOCKED_NETWORK` | `external/benchmarks/longmemeval` target absent | GitHub clone failed: unable to connect to port 443 |
| OSWorld | `NOT_CONFIGURED` | none | no checkout/data |
| Synthetic Hospital | `NOT_CONFIGURED` | none | official source/runtime not configured |
| HealthAgentBench | `NOT_CONFIGURED` | none | official source/runtime not configured |
| SWE-bench Verified | `NOT_CONFIGURED` | none | no checkout/data |

The LongMemEval bootstrap attempt used the official source and wrote its exact stderr under `results/external_research/bootstrap/longmemeval.json`.

## Current infrastructure

Adapter contract: `src/acre/external_research/contracts.py` and `adapters.py`.

Bootstrapper: `scripts/bootstrap_external_benchmarks.py`.

External runner: `scripts/run_external_research_v01.py`.

LongMemEval preflight/official-output gate: `scripts/run_longmemeval_gate.py`.

Dashboard: `/external-research`.

Current test-file count: 39 `test_*.py` files.

Current provider files: `accounting.py`, `deterministic_provider.py`, `interface.py`, `qwen_provider.py`.

## Model configuration

No reproducible external model is configured in the current process environment. The adapter therefore reports `model_ready: false` even if a future checkout is discovered.

## Core freeze

External Validation Gate v1 added no files under `src/acre/core/`. Existing working-tree changes in core were preserved and are not attributed to this gate.

The aggregate hash recorded by the existing baseline remains the reference until a clean repository snapshot is available.
