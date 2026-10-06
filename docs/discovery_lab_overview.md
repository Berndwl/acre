# ACRE Discovery & Perception Lab v0.1

ACRE-DP tests whether useful world structure can be discovered before it is given semantic or causal status. It is isolated in `src/acre/discovery_lab`; the canonical ACRE core is frozen.

## Truth boundary

Clusters, detector outputs, foundation-model interpretations, and learned dynamics predictions are provenance-bearing candidates. Only an environment observation or verified result can establish what happened. `CandidateRegime.semantic_label` is therefore `null` and its initial epistemic state is `UNKNOWN`.

## Playgrounds

| Route | Primary question | v0.1 execution gate |
|---|---|---|
| `/discovery-lab/unsupervised` | Do latent regimes improve decisions? | dependency-free |
| `/discovery-lab/perception` | When is vision reliable? | torch/torchvision/Pillow and pretrained weights |
| `/discovery-lab/cs2` | Do offline behavioral regimes shift? | licensed local `.dem` plus `demoparser2` |
| `/discovery-lab/active-perception` | Where should the system look next? | dependency-free generated scene |
| `/discovery-lab/rl-teacher` | Does teaching reduce real interactions? | Gymnasium plus Stable-Baselines3 |
| `/discovery-lab/world-model` | When can imagined rollouts be trusted? | Gymnasium plus PyTorch |

Run `python scripts/run_discovery_lab.py --playground all`. Each run writes the mandatory manifest, metrics, failures, trace, plot, and summary structure beneath `results/discovery_lab/`.

## Claim discipline

An unavailable dependency or dataset yields a blocker, not a substitute score. Controlled generated scenes are identified as such. The CS2 adapter is offline-only and implements no input automation, live tracking, or game integration.
