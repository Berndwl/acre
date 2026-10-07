# ACRE empirical model capability profiles

Profiles are local empirical records, not universal model scores or calibrated probabilities. They are keyed by model, domain, capability and responsibility, and were frozen from calibration data before test evaluation.

## Test profile summary

| Model | Scope | Full | Reduced select | Semantic action | Argument only | Direct hybrid | Dynamic |
|---|---:|---:|---:|---:|---:|---:|---:|
| Gemma 4 12B | 80 test+holdout | 27.5% | 15.0% | 6.3% | 18.8% | 43.8% | 37.5% |
| Qwen 27B | 32 stratified tasks | 28.1% | 37.5% | 31.3% | 50.0% | 50.0% | 50.0% |

Gemma's argument-only performance was browser 50.0%, calculator 33.3%, files/email/database/RAG 16.7%, and calendar/search 0%. Qwen showed a stronger narrow-control profile, but its sample is smaller and must not be read as a full benchmark.

## Granularity finding

Gemma capability-level dynamic routing achieved 37.5%; domain- and global-profile routing each achieved 36.3%, and the static domain policy achieved 36.3%. Sparse capability cells therefore did not justify the added granularity. The capability router allocated 50/80 tasks to escalation, including 42 tasks outside the T5 escalation stratum.

Recommended next iteration: pool sparse capability cells, require a minimum sample count, separate abstention from large-model escalation, and preregister thresholds against a larger calibration split. Do not update profiles online without a controlled validation and rollback process.

The API route `GET /v1/models/{id}/capabilities` labels results `EMPIRICAL_LOCAL_PROFILE` and returns `universal_claim: false`.

