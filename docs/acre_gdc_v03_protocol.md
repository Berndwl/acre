# ACRE-GDC v0.3 — Deep Causal Composition Protocol

## Objective

Validate whether a minimal causal composition layer can convert known operation recipes into a quantity-aware partial-order plan, and prevent selection of goal-relevant actions whose prerequisites are not ready.

## Frozen comparison

- Baseline: `ACRE-GDC-v0.2b`, dynamic repair enabled, plan skeleton disabled.
- Candidate: `ACRE-GDC-v0.3`, dynamic repair enabled, plan skeleton enabled.
- Same scenario and memory snapshot are used for each paired episode.
- Scenario and memory hashes must match between baseline and candidate.
- Horizon and evaluator remain unchanged.

## Test matrix

| Test | Scenario | Purpose |
|---|---|---|
| A | `persist_L2_s401_ep2_Y` | canonical shallow composition |
| B | `persist_L2_s402_ep2_Y` | alternate shallow composition |
| C | `persist_L4_s401_ep2_Y` | deep multi-stage composition and ordering gate |
| D | `persist_L3_s401_ep3_Z` | world-shift plus dynamic repair regression |
| E | `persist_L2_s401_ep4_W` | known-chain execution |
| F | `persist_L2_s501_ep1_X` | zero-memory / recovery regression |

## Required telemetry

The candidate emits plan nodes, dependencies, ready/blocked/satisfied states, required/available/reserved resources, recomputation count, ordering violations, blocked-candidate selections, decision reasons, and paired episode metrics.

## Gate interpretation

- Ordering gate: no blocked candidate may be selected and no ordering violation may occur.
- Regression gate: A, B, D, E, and F must preserve success.
- Deep-composition gate: C must be evaluated separately; failure is reported as a remaining frontier when the ordering gate itself passes.
- No success claim is made from a trace that merely avoids an invalid action; goal achievement remains the decisive end-to-end criterion.

## Reproduction

```powershell
$py='C:\Program Files\NVIDIA Corporation\Nsight Systems 2025.6.3\host-windows-x64\python\bin\python.exe'
$env:PYTHONPATH='C:\Users\Gebruiker\Documents\playground\.venv\Lib\site-packages'
& $py scripts\run_gdc_v03_validation.py
```

For C-only forensic replay:

```powershell
$env:ACRE_GDC_TEST_CASE='TEST_C_L4_s401_ep2_Y'
& $py scripts\run_gdc_v03_validation.py
```

