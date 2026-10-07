# ACRE Model Interface Ablation

Ten identical Gemma 4 12B tasks were evaluated through four interfaces after the primary frozen-prompt run.

| Interface | Accuracy |
|---|---:|
| Native OpenAI function call | 10% |
| Structured JSON tool selection | 20% |
| Free-form semantic action | 30% |
| ACRE-preselected tool + argument only | 100% |

The structured primary run additionally showed 0% bare-JSON validity but 100% deterministic adapter validity because Gemma consistently wrapped valid objects in Markdown fences. This makes the distinction between semantics and serialization material.

The argument-only result does not mean Gemma learned better tool calling. ACRE removed tool-need and tool-selection decisions; Gemma received a smaller extraction problem. Some arguments were deterministic and can be extracted without a model in production.

The native-function result was not the best interface for this provider/model/template combination. Provider behavior matters: LM Studio applies its own Gemma chat template and accepts `reasoning_effort=none`. A direct llama.cpp equivalence run was blocked because no standalone HTTP server was available.

Verdict: **ACRE_ARGUMENT_ONLY_BEST**.
