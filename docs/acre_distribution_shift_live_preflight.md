# ACRE-DS-LIVE v0.1 Live Preflight

## Verdict

`LIVE_CAUSAL_PREFLIGHT = PASS`

The forensic preflight reached a real Mineflayer spawn against `127.0.0.1:25565` using Minecraft `26.1` / protocol `775`. It observed a real cobblestone block, removed it with `bot.dig()`, observed the block become air, and observed the server inventory transition from empty to a cobblestone stack.

Authority evidence: bot entity `4536`, dimension `overworld`, server game time `1830068` to `1830315`, physical block transition `cobblestone` to `air`, Mineflayer inventory observation empty to `{cobblestone: 1}`, and `synthetic_state_used=false`.

## Consequence

The live milestone proceeded into all 11 frozen episodes. No synthetic fallback, Python causal transition, mock inventory, or simulated success flag was used. The synthetic results remain under `results/benchmarks/acre_distribution_shift_v01/` and are not mixed with this live gate.

## Recorded preflight artifact

The raw result is stored in `results/benchmarks/acre_distribution_shift_live_v01/preflight.json`.

## Required retry condition

The initial login error was traced to an overlong preflight username in the first adapter attempt. The corrected protocol-valid username was used for the passing preflight.
