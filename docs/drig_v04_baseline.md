# ACRE-DRIG v0.4 — real-model validation baseline

Recorded before primary real-model evaluation on 2026-10-05/06.

## Frozen research state

- Repository commit: `a031f64bf90135c1797f87ff9569739e0830b577`
- Frozen DRIG selector SHA-256: `8f24ffd53c0753c38924dcb551503d494c59ff892295b1f6a51132a468b4f779`
- Focused v0.3 suite: 16 tests passed before v0.4 additions.
- v0.3 reference: 100% controlled success; proxy `LLM_ONLY` 1.074 calls/success and proxy `LLM_PLUS_ACRE` 0.20; information costs 1.764 and 2.23 respectively.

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

## Ready model tiers

- Evaluated `LOCAL_SMALL`: Gemma 4 12B Q4_K_M. The label means the smaller available experimental tier; the actual 12B size is always reported.
- `LOCAL_MEDIUM`: not configured; a second 12B quantization was not misrepresented as a distinct tier.
- Evaluated `LOCAL_LARGE`: Qwen3.8 27B IQ4_XS.
- Remote tiers: `BLOCKED_REMOTE_PROVIDER`.

Backend: LM Studio localhost OpenAI-compatible API, llama.cpp CUDA runtime, RTX 5070 Ti 16 GB, sequential model loading, 1024-token context, temperature 0 for primary runs, `reasoning_effort=none`, strict JSON schema.

