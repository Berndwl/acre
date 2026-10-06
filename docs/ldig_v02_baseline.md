# ACRE-LDIG v0.2 Baseline Freeze

Recorded 2026-10-05 before LDIG implementation. Repository commit: `a031f64bf90135c1797f87ff9569739e0830b577`.

The working tree was already dirty. In particular, `statuses.py`, `types.py`, and `voi.py` had pre-existing modifications, while `goal_relevance.py` and `identity.py` were untracked. LDIG freezes the exact bytes below; it does not assert that they match `HEAD`.

## Canonical core hashes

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

## Existing test inventory

There were 38 `tests/test_*.py` files. LDIG-relevant coverage existed in `test_discovery_lab.py`, `test_active_learning.py`, `test_world_model.py`, `test_external_research.py`, and `test_systems_lab.py`. The full inventory was captured by `rg --files tests` during preflight; no existing test was removed.

## LDIG-relevant modules at freeze

| Module | SHA-256 |
|---|---|
| `__init__.py` | `abda29d691d6dceb8c3156bdba95c4259e6dc1fdd270454c66e118658076a27e` |
| `artifacts.py` | `c6011c30b8561e0e6db1180f6c0559eedb1db09977eab63cd54bf56ba6ef8738` |
| `clustering.py` | `c3d13524da7b371a97fed72ac0b8ad437da4a4d3cf3dee6ad7d713e845d09b3f` |
| `contracts.py` | `cd15698777b965eb39b23270feec591e66d54c0f5438f6cb21f5b14d4d06c073` |
| `experiments.py` | `a4fbb30ac6c31c80c1d8c8571eaa86a11d50f2e3116a36dfc2ec5931f763f100` |
| `lab.py` | `afee43703dc48f46493b8435bcf8c745ea77ab73720d79f24cecdc0fe1ba5e02` |
| `rl.py` | `d746c5c711d6cdc0d551ce6ea8b25adb5e934a6ed949285284c266fa29aae869` |
| `vision.py` | `24683d60f35e75da1b73c1d58e9bfd7c70ea4f24f957fb0eaf4ab42edcc78158` |

## v0.1 result-artifact baseline

| Track | Latest run at freeze |
|---|---|
| Active perception | `results/discovery_lab/active_perception/20261005-193636` |
| CS2 | `results/discovery_lab/cs2/20261005-192316` |
| Perception | `results/discovery_lab/perception/20261005-193636` |
| RL teacher | `results/discovery_lab/rl_teacher/20261005-193937` |
| Transfer | `results/discovery_lab/transfer/20261005-194013` |
| Unsupervised | `results/discovery_lab/unsupervised/20261005-193633` |
| World model | `results/discovery_lab/world_model/20261005-193638` |

## Freeze rule

LDIG changes must remain in the Discovery Lab adapters, benchmarks, routes, UI, scripts, tests, docs, and results. A post-run hash audit must reproduce every core hash above. Any mismatch invalidates the core-freeze claim unless separately justified under the five-part architecture-change gate.
