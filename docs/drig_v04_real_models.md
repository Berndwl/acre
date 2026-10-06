# ACRE-DRIG v0.4 — real local models

## Backend

- LM Studio OpenAI-compatible localhost API
- llama.cpp CUDA runtime `2.51.0`
- RTX 5070 Ti, 16,303 MiB VRAM
- sequential model loading
- model file hashes recorded in `results/drig_v04/model_readiness.json`

Cold load was 7.64 seconds for Gemma 12B and 13.18 seconds for Qwen 27B. Repeated-agent comparisons use warm inference latency; loading remains separate.

## Aggregate primary results

| Condition | Success | Observation cost | Calls | Tokens | Warm model latency | End-to-end latency |
|---|---:|---:|---:|---:|---:|---:|
| 12B only | 0.90 | 2.616 | 1.96 | 939.9 | 4.22 s | 6.18 s |
| 12B + ACRE | 1.00 | 2.254 | 0.20 | 69.3 | 0.39 s | 2.49 s |
| 27B only | 0.58 | 0.696 | 1.54 | 515.0 | 53.66 s | 54.19 s |
| 27B + ACRE | 1.00 | 2.510 | 0.20 | 52.5 | 7.67 s | 17.25 s |

The larger model suffered substantial schema/compatibility and premature-stop failures: 22 malformed outputs across its model-only matrix, versus five for 12B-only. ACRE did not treat malformed model output as verified state; it retained structured fallback checks, which preserved success at additional observation cost.

The smaller tier plus ACRE matched the larger tier plus ACRE on task success and beat larger-model-only on success, calls, latency and warm compute. This is a result on this controlled benchmark—not evidence that a 12B model is generally as capable as a 27B model.

