# ACRE Local Model Provider Matrix v0.1.1

## Discovered local stack

| Provider | Endpoint | Status | Notes |
|---|---|---|---|
| LM Studio | `http://127.0.0.1:1234/v1` | READY / EXECUTED | OpenAI-compatible API; provider-applied chat templates |
| llama.cpp server | `http://127.0.0.1:8080/v1` | BLOCKED_SERVER_INTERFACE | No standalone server on PATH; LM Studio's bundled 20 KB wrapper exposed no CLI output or HTTP listener |

Ollama was not queried or used by the v0.1.1 implementation.

## Exact LM Studio inventory

| API ID | File | Params | Quant | Tool trained | Vision | Role |
|---|---|---:|---|---|---|---|
| `google/gemma-4-12b` | `lmstudio-community/gemma-4-12B-it-GGUF/gemma-4-12B-it-Q4_K_M.gguf` | 12B | Q4_K_M | yes | yes | primary, full run |
| `unsloth/gemma-4-12b-it` | `unsloth/gemma-4-12b-it-GGUF/gemma-4-12b-it-Q4_K_S.gguf` | 12B | Q4_K_S | yes | yes | same instruct weight family; optional quant variant |
| `qwen` | `unsloth/qwen/Qwen3.8-27B-IQ4_XS.gguf` | 27B | IQ4_XS | yes | no | comparator, full run |

LM Studio's catalog ID `google/gemma-4-12b` points to an instruction-tuned `-it` GGUF. It is not evidence of a separate base model. Consequently the Q4_K_S entry was treated as a quantization/source variant, not as the requested base-model ablation.

LM Studio reported a maximum model context of 262,144 tokens. The primary Gemma instance was observed loaded with an 8,192-token context. Benchmark requests used `temperature=0`, `max_tokens=128`, and `reasoning_effort=none`. The latter is an interface setting: without it, Gemma consumed the entire output budget as reasoning tokens and returned no action content.

Canonical machine-readable inventory: `results/browser_computer_use_v011/provider_readiness/models.json`.
