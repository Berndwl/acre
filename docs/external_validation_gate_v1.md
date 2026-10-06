# ACRE External Validation Gate v1

## EXTERNAL VALIDATION GATE: NOT PASSED

The operational bootstrap and status machine are implemented. The scientific gate is not passed because no official benchmark data/evaluation path is currently available in the workspace.

## LongMemEval

Status: `NOT_CONFIGURED` / `BLOCKED_NETWORK` after bootstrap attempt. No official score, frozen instance subset or controller comparison is claimed. The next required artifacts are leakage audit, deterministic development manifest, official scores, `comparison.csv`, episode traces and first-causal-failure analysis.

Once the official checkout and dataset exist, prepare the first fixed subset with:

```powershell
python scripts/run_longmemeval_gate.py --subset-size 20
```

This validates the official JSON structure, excludes evaluator answers from the agent view, records the repository commit and dataset hash, and writes the leakage audit. It intentionally stops with `NOT_RUN` until a real official evaluator has produced LM0–LM3 outputs. The supported completion form is:

```powershell
python scripts/run_longmemeval_gate.py --subset-size 20 --official-command "<official evaluator command>" --official-scores C:\path\to\official_scores.json
```

The supplied score file must contain results for `LM0`, `LM1`, `LM2` and `LM3`; this project does not calculate substitute scores.

## RL Teacher

The existing controlled teacher result is not external validation. The next gate must use a mature external RL environment with identical RL architecture/reward/hyperparameters across R0–R4.

## World Model

The controlled world-model trust experiment is plumbing/integration evidence only. It must be followed by a genuinely learned dynamics model and an unannounced dynamics shift.

## Model Arbitration

The current controlled router result is not a Pareto conclusion. External validation must compare success against total cost, latency and model calls.

## Self-improvement

Current verified filtering demonstrates data hygiene only. A valid self-improvement claim requires held-out before/after adaptation on external traces.

## Core decision

No ACRE core modification is justified. Existing external-resource blockers are operational, not reproduced architecture failures.
