# ACRE-GDC v0.2b Live Results

Run metadata:

- Run ID: `gdc-20261003T153459Z`
- Version: `ACRE-GDC-v0.2b-dynamic-frontier-repair`
- Backend: live Mineflayer/Minecraft at `127.0.0.1:25565`
- Paired cases: 6, 12 episodes

## Paired outcome

| Case | Control | v0.2b GDC | Control steps | GDC steps |
|---|---:|---:|---:|---:|
| A | Fail | Pass | 30 | 5 |
| B | Fail | Pass | 30 | 5 |
| C | Fail | Fail | 60 | 60 |
| D | Fail | Pass | 45 | 20 |
| E | Fail | Pass | 30 | 5 |
| F | Fail | Pass | 30 | 5 |

Aggregate: control `0/6`, v0.2b GDC `5/6`; actions `225 -> 100` (55.6% fewer); mean safe-action hoarding `27.4% -> 0.0%`. The v0.2b agent executed 54 goal-frontier actions out of 100 and 21 global exploration actions; no surplus-suppression actions were needed in these short successful paths.

## Repair-specific result

Repair was triggered in two GDC episodes: Test C and Test D. Using the strict definition “repair is successful only when the route recovers and the episode reaches its goal”, success was 1/2 = **50% when triggered**, and 1/6 = **16.7% over all GDC cases**. Test D is the positive recovery case; Test C exits repair-related states but still fails to compose the final chain.

Test D details: invalidation was observed at step 9 after the first missing-ingredient failure; the dynamic frontier reached version 7, used 9 repair actions, and reached the goal at step 20. The world-shift table records detection at step 6 and successful recovery after the revised requirement became actionable.

## Post-hoc Test C validity correction

The historical v0.2 Test C used scenario hash `a017347f9fb4ca51`. A later resource-feasibility audit established that this fixture supplied only two quartz sources while the certified chain required four. Therefore the v0.2 Test C failure is retained as historical trace evidence, but its composition-failure attribution is not a clean capability conclusion. The corrected canonical Test C hash is `a617bc195fe91410`; that corrected scenario passed in the subsequent v0.3 certification at 16 steps.

Canonical machine-readable outputs: [aggregate_analysis.json](/C:/Users/Gebruiker/Documents/playground/results/benchmarks/acre_gdc_v02/aggregate_analysis.json), [paired_old_vs_gdc.csv](/C:/Users/Gebruiker/Documents/playground/results/benchmarks/acre_gdc_v02/paired_old_vs_gdc.csv), [episodes.csv](/C:/Users/Gebruiker/Documents/playground/results/benchmarks/acre_gdc_v02/episodes.csv).
