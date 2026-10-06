# ACRE-SOE Gate 0 — Live stochastic mechanic certification

## Result

`PASS` for the tested server-side mechanic.

- 20/20 trials completed against Minecraft `26.1`, protocol `775`.
- Same operation and relevant preconditions: `MINE:block_01` / block present / empty inventory.
- Physical outcomes observed through Mineflayer inventory deltas: quartz `15`, brick `5`.
- `python_selected_outcome`: false for every trial.
- `synthetic_state_used`: false for every trial.
- Server RNG variation: `CERTIFIED`.
- Exact seeded server-RNG replay: `NOT CERTIFIED`.

The initial 20-trial 95/5 probe produced 20 quartz outcomes and was correctly rejected as insufficient variation evidence. The certification probe was repeated with the planned 60/40 server configuration; this is the same server-authoritative mechanic and produced both legitimate outcomes.

Artifacts: `results/benchmarks/acre_stochastic_mechanic_certification/server_rng_trials.csv` and `gate0_summary.json`.
