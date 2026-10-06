# ACRE Decision-Relevant Information Gain v0.3 — baseline

Recorded: 2026-10-05 (Europe/Berlin)

## Repository state

- Commit: `a031f64bf90135c1797f87ff9569739e0830b577`
- Predecessor: completed ACRE-LDIG v0.2
- Core policy: byte-frozen; adapters and research modules only
- Full `pytest --collect-only -q`: 108 tests collected and 25 pre-existing collection errors. These errors are outside DRIG and are retained as baseline rather than silently hidden.
- Focused pre-DRIG suite: `tests/test_discovery_lab.py tests/test_ldig_v02.py` — 10 passed.

## Frozen core SHA-256

| File | SHA-256 |
|---|---|
| `explain.py` | `2dceeb00aba35f7444955ff6bff3dcddc814bfe8577db9e227fd3d55f2e21d41` |
| `goal_relevance.py` | `3948c848755555ad0984b225c5c036ad7e51a30e2bd73b8750cd4d82c0bc42f5` |
| `identity.py` | `2ee42dc3d6375d7c090c3bd2bff87979fcd62a05c4069e403df8b9795b2d24a9` |
| `reasoner.py` | `20c8b8a9fc40e375cee23116c28c3eeec0d382eef67ac0dd1398f4779c73c523` |
| `session.py` | `eaf811bb0e5846e53082675598a3b695a6327cbe32e1d0324d6d7140c00e2f3d` |
| `statuses.py` | `8040308fed490ba157711b330ae8a149dcdc7f62b06ce0c6527a9bc9b39d4aa7` |
| `types.py` | `f48162db593de459244662cf5b04851b05cb424c001257876ddc62a74baa2771` |
| `voi.py` | `95c63995788dd65ec4ccf1ae13e2432121336a81821a8afcec9682f7b6c045cd` |

## Existing DRIG-related implementation

- `src/acre/core/voi.py`: frozen value-of-information primitives.
- `src/acre/core/goal_relevance.py`: frozen goal-relevance behavior.
- `src/acre/core/types.py`: frozen temporal/provenance types.
- `src/acre/discovery_lab/ldig_experiments.py`: v0.2 anti-greedy controlled benchmark.
- Existing model arbitration and novelty routing remain available; v0.3 will add only a research hook, not a second arbitration system.

## Model-provider configuration

The v0.2 Discovery Lab uses deterministic local policy/model proxies plus local pretrained Torchvision where explicitly recorded. No external provider credential is required. DRIG fixed-model comparisons will use preregistered deterministic semantic-provider profiles (`small-semantic-proxy-v1` and `strong-semantic-proxy-v1`) with explicit call/token accounting. They are benchmark policies, not claims about a hosted frontier model. Provider ID, parameters and prompt hash must be written to every relevant run.

