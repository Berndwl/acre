# ACRE Browser / Computer Use v0.1.1 Results

## Verdicts

- Gemma: **GEMMA_4_12B_ACRE_SUPPORTED**
- Tool calling: **ACRE_TOOL_CONTROL_PRIMARILY_ROUTING_BENEFIT**
- Model interface: **ACRE_ARGUMENT_ONLY_BEST**
- Model scaling: **ACRE_HELPS_ALL_TESTED_TIERS**

The main question is answered positively for the tested system: Gemma 4 12B is viable as a semantic specialist when ACRE owns state, routing, capability selection, verification, retry, and stopping. It is not viable here as an unassisted strict tool controller.

## Integrity and scope

The same 50 frozen v0.1 structured-browser tasks, prompt template, answer keys, conditions, and failure taxonomy were reused. v0.1 artifacts were not overwritten. Frozen hashes for ACRE core, public decision core, DRIG selector, v0.1 benchmark, fixture, tasks, prompt template, and tool schema are stored in `results/browser_computer_use_v011/summary/frozen_manifest.json`.

All v0.1.1 model inference used LM Studio or attempted the direct llama.cpp path. Ollama was not used. v0.1 real-browser evidence remains historical regression evidence; v0.1.1 focused on the unresolved real-model matrix and did not claim a new visual or native-desktop benchmark.

## Primary comparison

| Model | Condition | Success | Obs/success | Screenshots/success | Model calls/success | Tokens/success | Actions/success | False success | Recovery | Latency |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Qwen 9B historical | Model only | 30% | 3.47 | 3.47 | 3.33 | 572 | 3.33 | 20% | 0 | 34.1 s |
| Qwen 9B historical | Full ACRE | 80% | 2.13 | 0.05 | 0.88 | 151 | 1.50 | 0% | 10 | 19.1 s |
| No model | Static structured browser | 70% | 1.43 | 0.00 | 0.00 | 0 | 1.43 | 0% | 0 | 0.4 s |
| Gemma 4 12B Q4_K_M | Strict model only | 0% | n/a | n/a | n/a | n/a | n/a | 20% | 0 | 44.2 s |
| Gemma 4 12B Q4_K_M | Validated interface | 30% | 3.33 | 0.13 | 3.33 | 635 | 3.33 | 20% | 0 | 44.2 s |
| Gemma 4 12B Q4_K_M | ACRE decision | 80% | 1.25 | 0.05 | 0.88 | 167 | 1.25 | 20% | 0 | 31.2 s |
| Gemma 4 12B Q4_K_M | Active perception | 64% | 1.56 | 0.06 | 1.09 | 209 | 1.56 | 20% | 0 | 31.2 s |
| Gemma 4 12B Q4_K_M | Full ACRE | 80% | 2.13 | 0.05 | 0.88 | 167 | 1.50 | 0% | 10 | 31.2 s |
| Qwen 27B IQ4_XS | Strict model only | 0% | n/a | n/a | n/a | n/a | n/a | 20% | 0 | 458.2 s |
| Qwen 27B IQ4_XS | Validated interface | 8% | 12.50 | 0.50 | 12.50 | 2,168 | 12.50 | 20% | 0 | 458.2 s |
| Qwen 27B IQ4_XS | ACRE decision | 80% | 1.25 | 0.05 | 0.88 | 152 | 1.25 | 20% | 0 | 321.7 s |
| Qwen 27B IQ4_XS | Active perception | 54% | 1.85 | 0.07 | 1.30 | 226 | 1.85 | 20% | 0 | 321.7 s |
| Qwen 27B IQ4_XS | Full ACRE | 70% | 2.43 | 0.06 | 1.00 | 174 | 1.71 | 0% | 10 | 321.7 s |

Strict model-only is zero because Gemma wrapped all 50 JSON objects in Markdown fences and Qwen did so on 47/50. The validated rows strip only those fences. They are the fair semantic baseline; strict rows measure interface compliance.

## Required answers

1. **Did Gemma 4 12B Instruct actually run?** Yes, all 50 frozen tasks plus a 10-task four-interface ablation.
2. **Provider?** LM Studio OpenAI-compatible API.
3. **Exact model ID?** `google/gemma-4-12b`.
4. **Quant/config?** `gemma-4-12B-it-Q4_K_M.gguf`, Q4_K_M, observed 8,192 loaded context, temperature 0, 128 output tokens, `reasoning_effort=none`, provider-applied template.
5. **Gemma model-only success?** 0% strict; 30% after deterministic fence repair.
6. **Gemma + Full ACRE?** 80%.
7. **Tasks avoiding Gemma?** 15/50.
8. **Did active perception reduce model calls?** Yes: 50 to 35 total; per success 3.33 validated to 1.09.
9. **Screenshots?** 0.13 to 0.06 per success versus validated; model-only v0.1-style accounting is 3.47 to 0.06.
10. **Was success acceptable?** Active perception alone reached 64%; Full ACRE reached 80%. Efficiency must therefore be paired with the full loop.
11. **Raw tool-needed accuracy?** 70%; unnecessary tools were proposed on all 15 no-model tasks.
12. **Raw tool-selection accuracy?** 28.6% on 35 relevant tasks.
13. **Argument accuracy?** 50% in the full raw task labels.
14. **Schema/serialization accuracy?** 0% bare JSON; 100% after deterministic Markdown-fence repair.
15. **Largest ACRE improvement?** Capability routing/responsibility reduction, then verification; schema repair alone only restores semantic evaluation.
16. **Was native function calling better than structured JSON?** No: 10% versus 20% on the focused subset.
17. **Was free-form semantic action better?** Yes at 30%, but still weak.
18. **Was argument-only more reliable?** Yes, 100% on ten frozen tasks.
19. **How much comes from avoiding tool selection?** Raw correct tool selection was 10/35; ACRE preselected the capability for those cases and avoided 15 unnecessary model routes.
20. **How much comes from verification?** It removed a 20% false-success rate and recovered all ten injected failures, although the aggregate 80% matched ACRE Decision because separate wrong actions remained.
21. **No-model routing contribution?** Fifteen correct deterministic routes, saving 30% of model calls.
22. **Stopping contribution?** No actions occurred after goal completion. Verification deliberately added 25 postcondition observations; these are not unnecessary perception.
23. **Qwen 27B direction?** Yes: validated 8% to Full ACRE 70%.
24. **Does ACRE help Gemma more?** Both gain substantially; Gemma gains +50 points over validated versus +62 for Qwen. Gemma's final absolute success is higher.
25. **Can Gemma + ACRE compete with the larger model?** Yes in this suite: 80% versus Qwen 27B + ACRE at 70% and Qwen model-only at 0% strict/8% validated.
26. **Latency/tokens cost?** Gemma Full ACRE used 167 tokens/success and 31.2 s aggregate model latency; Qwen used 174 and 321.7 s. Gemma was about 10.3× faster in aggregate model latency.
27. **Are provider differences material?** LM Studio interface behavior is material (`reasoning_effort`, Markdown fences). Direct provider equivalence is inconclusive because standalone llama.cpp serving was blocked.
28. **Did a model-specific issue require a core change?** No. It was handled in the provider/interface adapter.
29. **Does evidence justify a core change?** No.
30. **Is Gemma + ACRE viable?** Yes for the tested structured browser/tool-use decomposition; not yet product-ready for general visual or native desktop use.

## UI shift and strata

Gemma Full ACRE held 80% on both 30 base and 20 shifted tasks. Validated Gemma also held 30% in both, so this matrix does not show an additional relative shift advantage; it shows no regression under the controlled shifts. Qwen Full ACRE held 70% in both partitions. Five injected failures were recovered in each partition for each Full ACRE run.

Gemma Full ACRE achieved 100% on the 15 Tier-0 deterministic tasks, 68.8% on 16 Tier-2 semantic tasks, and 73.7% on 19 Tier-4 recovery/shift tasks. This reinforces the product split: deterministic paths should remain deterministic, with Gemma reserved for bounded semantics.

## Limitations

- The primary and secondary Gemma catalog entries are both instruction-tuned weights with different quantization/source; no genuine base model was identified.
- Direct llama.cpp provider equivalence is blocked by the installed server interface.
- Time-to-first-token, VRAM, RAM, and CPU telemetry were not exposed consistently and were not inferred.
- The v0.1.1 condition scores are control-system simulations over real model decisions using the frozen v0.1 evaluator. No new third-party website actions were performed.
- Visual and native desktop conclusions remain unchanged: insufficient visual evidence and `BLOCKED_ENVIRONMENT` for native desktop.

The falsifiable conclusion survives: the system became substantially more reliable by asking Gemma to solve a smaller semantic problem, not by making Gemma's raw tool-calling weights better.
