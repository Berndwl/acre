# ACRE-DS-LIVE v0.1 Protocol

This gate runs frozen `ACRE-GDC-v0.3` against the live Minecraft Java server through the Mineflayer bridge. The prior in-process gate remains separate and is explicitly labeled synthetic.

## Live-only rules

- Backend: `LIVE_MINEFLAYER` at `127.0.0.1:25565`.
- No `InProcessVoxelSimulator`, Python causal transition, mock inventory, or synthetic success flag is allowed.
- Minecraft observations and worker responses are the causal source of episode state.
- ACRE decision logic is frozen; only worker instrumentation, observation masking, and CSV/report generation may change.

## Scope and seeds

The frozen 11-episode plan used seeds 801–811:

| Family | Seeds | Episodes |
|---|---:|---:|
| Partial observability | 801–803 | 3 |
| Stochastic causality | 804–806 | 3 |
| Delayed effects | 807–808 | 2 |
| Noisy/conflicting evidence | 809 | 1 |
| Causal drift | 810 | 1 |
| Competing goals | 811 | 1 |

Before episodes, one forensic preflight certified real Mineflayer spawn, protocol, game time, physical block disappearance, and server inventory observation. The preflight result is retained in `results/benchmarks/acre_distribution_shift_live_v01/preflight.json`.

## Live authority

Block existence, position, inventory, server game time, server-side random commands, scoreboard drift, and delayed output release were read from the live Mineflayer/Minecraft path. Python orchestrated actions and evaluated logs; it did not become the world state.
