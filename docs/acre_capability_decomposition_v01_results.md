# ACRE Capability Decomposition & Tool Control v0.1 — Results

## Verdict

This milestone produced a useful negative result. Decomposing control helped, but the strongest earlier browser result did not generalize uniformly and the frozen capability-profile router over-escalated.

- `CAPABILITY_DECOMPOSITION_PARTIALLY_SUPPORTED`
- `ARGUMENT_ONLY_DOMAIN_DEPENDENT`
- `STATIC_CONTROL_EQUALLY_GOOD`
- `ACRE_HELPS_ALL_TIERS_BUT_SCALE_GAP_REMAINS`
- `ACRE_TOOL_CONTROL_PRIMARILY_ROUTING`

The result does **not** support the claim that Gemma becomes a generally reliable argument binder, or that the present dynamic allocator is product-ready.

## Protocol

The frozen dataset contains 120 tasks: 15 tasks in each of browser, files, calendar, email, database, search, calculator and RAG. The split was fixed before evaluation at 40 calibration, 64 test and 16 holdout tasks (`sha256 ea43d443204d3fda536d05a0968ca1eeb2fb81d211d24dbc88da18a246a2ae39`). Profiles and thresholds were derived only from calibration. Gemma ran the complete matrix; Qwen ran a predeclared 32-task stratified comparator, so Qwen percentages are not a full-matrix estimate.

Real inference used LM Studio's OpenAI-compatible API. Gemma used `google/gemma-4-12b` / `gemma-4-12B-it-Q4_K_M.gguf` (12B, Q4_K_M); Qwen used `qwen` / `Qwen3.8-27B-IQ4_XS.gguf` (27B, IQ4_XS). Temperature was zero, reasoning effort was `none`, and context length was 8192 where loaded. Ollama was not used.

## Primary results

| Model | Control mode | Tasks | Success | Tool select | Arg accuracy | False success | Calls/success | Tokens/success | Median model latency |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Gemma 12B | FULL_MODEL | 80 | 27.5% | 61.3% | 27.5% | 0% | 3.64 | 4,283 | 812 ms |
| Gemma 12B | ARGUMENT_ONLY | 48 | 18.8% | 100% | 18.8% | 0% | 5.33 | 558 | 512 ms |
| Gemma 12B | DIRECT_WHERE_POSSIBLE | 80 | **43.8%** | 72.5% | 43.8% | 0% | 1.60 | 412 | 453 ms |
| Gemma 12B | DYNAMIC_ACRE | 80 | 37.5% | 66.3% | 37.5% | 0% | 1.87 | 1,982 | 726 ms |
| Qwen 27B | FULL_MODEL | 32 | 28.1% | 62.5% | 28.1% | 0% | 3.56 | 3,945 | 4,219 ms |
| Qwen 27B | ARGUMENT_ONLY | 16 | **50.0%** | 100% | 50.0% | 0% | 2.00 | 204 | 1,065 ms |
| Qwen 27B | DYNAMIC_ACRE | 32 | **50.0%** | 75.0% | 50.0% | 0% | 1.50 | 1,164 | 1,803 ms |

Latency rows measure model latency and are not end-to-end hardware-normalized comparisons. Gemma and Qwen scopes differ.

Gemma argument-only success by domain was browser 50.0%, calculator 33.3%, files/email/database/RAG 16.7%, and calendar/search 0%. This is materially weaker than the earlier browser-only 100% result.

The frozen dynamic policy allocated 24/80 tasks to DIRECT, 3 to ARGUMENT_ONLY, 3 to SEMANTIC_ACTION, and 50 to ESCALATE. It was too conservative: 42 of the 50 escalations were outside the evaluator's T5 escalation stratum. This is the main reason dynamic control did not beat the direct hybrid.

## Toolset size, interface and verification

| Available tools | Full-model success | ACRE-preselected success |
|---:|---:|---:|
| 5 | 8.3% | 25.0% |
| 20 | 0% | 25.0% |
| 50 | 0% | 25.0% |

On eight representative T2 tasks, native function calling was schema-valid 75% of the time but achieved only 12.5% complete semantic success. Paraphrased descriptions achieved 25%. Interface repair alone therefore does not explain the failures.

Twenty injected execution failures covered browser, files, calendar and email (five each). With verification and one controlled recovery, all 20 were detected and recovered with 0% false success. Without verification, false success was 100% on this deliberately failure-only slice. The slice establishes mechanism efficacy, not a population prevalence estimate.

Holdout preserved the direction that dynamic control was not superior: Gemma FULL_MODEL and DYNAMIC_ACRE both achieved 18.8%, while the static policy achieved 12.5%. The novel currency-conversion capability was correctly placed into ESCALATE because no authoritative exchange rate was available; it was not falsely completed.

## Required ablations

| Condition | Gemma success | Interpretation |
|---|---:|---|
| Full dynamic | 37.5% | Frozen profile allocator |
| minus empirical profile | 36.3% | Only 1.3 points lower; negligible value here |
| minus capability preselection | 27.5% | 10 points lower |
| minus deterministic DIRECT | 28.8% | 8.8 points lower |
| minus verification | 31.3%, 6.3% false success | Verification matters under injected failures |
| minus escalation | 27.5% | Escalation path can help, but current trigger greatly overuses it |

The largest general contribution was deterministic DIRECT routing; preselection was especially valuable with 20–50 tools. Capability-level empirical routing contributed little and overfit sparse calibration cells.

## Direct answers to the 37 final questions

1. **Does Gemma argument-only generalize outside browser use?** Partly, but weakly and not reliably.
2. **In which domains?** Some signal appeared in calculator, files, email, database and RAG; only browser reached 50%.
3. **Where does it fail?** Calendar and search were 0%; the other non-browser domains remained low.
4. **Gemma's weakest responsibility?** Narrow semantic-action generation in this matrix (6.3%), followed by reduced-set selection (15%).
5. **Gemma's strongest responsibility?** Deterministic/direct work delegated away from the model; among model roles, full control scored 27.5%, but argument binding used far fewer tokens and varied sharply by domain.
6. **Qwen's profile?** On 32 tasks: full 28.1%, reduced selection 37.5%, semantic action 31.3%, argument-only 50%, dynamic 50%.
7. **Do profiles differ materially?** Yes. Qwen was much stronger at narrow binding and reduced control, though slower.
8. **How often is DIRECT sufficient?** 24/80 Gemma test+holdout tasks completed with zero model calls (30%).
9. **How often is ARGUMENT_ONLY sufficient?** On its 48 applicable Gemma tasks, 9 succeeded (18.8%); the frozen allocator chose it only 3 times.
10. **How often is SEMANTIC_ACTION required?** The allocator chose it 3/80 times; the evaluator labels more T2/T3 cases as semantically relevant, but Gemma solved only 3/48 in that interface.
11. **How often is FULL_MODEL genuinely required?** The experiment does not establish a reliable percentage; broad control was not the best aggregate mode.
12. **How often is escalation necessary?** Eight T5 tasks existed in test+holdout. The router escalated 50 times, so its necessity detector is not reliable.
13. **Does dynamic beat one fixed mode?** It beats FULL_MODEL but loses to DIRECT_WHERE_POSSIBLE.
14. **Does dynamic beat static per-domain rules?** No meaningful difference: 37.5% versus 36.3%.
15. **Does capability-level reliability beat global reliability?** By only 1.3 points (37.5% versus 36.3%).
16. **Does it overfit?** Yes: sparse capability cells caused 50/80 escalations and poor holdout behavior.
17. **Does preselection help with 5 tools?** Yes, 25.0% versus 8.3%.
18. **With 20 tools?** Yes, 25.0% versus 0%.
19. **With 50 tools?** Yes, 25.0% versus 0%.
20. **How does full selection degrade?** It fell from 8.3% at five tools to 0% at 20 and 50.
21. **Does ACRE preserve performance better?** Yes on this 12-task scaling slice; preselected success stayed at 25%.
22. **What percentage of successful goals require zero model calls?** The reported overall zero-model completion rate is 30% of all 80 goals; all 24 were successful direct completions.
23. **How many model calls were avoided?** 24/80 versus ALWAYS_FULL_MODEL.
24. **How many large-model calls were avoided?** Not estimable fairly from the 32-task Qwen comparator. No unsupported extrapolation is made.
25. **Gemma + ACRE latency?** DYNAMIC_ACRE median model latency was 726 ms; direct hybrid was 453 ms among task rows.
26. **Qwen + ACRE latency?** DYNAMIC_ACRE median model latency was 1,803 ms on the 32-task comparator.
27. **Can Gemma + ACRE compete with Qwen model-only?** Gemma dynamic was higher success (37.5% versus 28.1%) and faster in these unequal scopes; this is directional, not a matched full-matrix proof.
28. **Can Gemma + ACRE compete with Qwen + ACRE?** Not on success: 37.5% versus 50.0%; Gemma was faster.
29. **Quality/latency frontier?** Gemma direct hybrid is the best measured low-latency point; Qwen dynamic offers higher measured success at materially higher latency.
30. **Does verification reduce false success outside browser?** Yes across four side-effect domains in the controlled failure slice.
31. **Which component contributes most?** Deterministic DIRECT; preselection dominates in large toolsets.
32. **Which contributes nothing?** Capability-level profiling adds almost no value over domain/global/static policies in this version; current escalation thresholds harm allocation quality.
33. **Does the novel capability work without model tuning?** Registration and safe placement work; it correctly escalates rather than inventing a rate.
34. **Does holdout preserve direction?** Yes: no dynamic advantage and low absolute success remain.
35. **Was an ACRE core change justified?** No. Core hashes remained frozen; work stayed in adapters, fixtures and product surfaces.
36. **Which modes are product-ready?** DIRECT and verification. See the readiness table below for the rest.
37. **Is a capability-profile LocalLM runtime justified?** As an experimental runtime, yes; as a production allocator, not yet.

## Product readiness

| Component | Status |
|---|---|
| DIRECT control | PRODUCT_READY |
| ARGUMENT_ONLY | BETA |
| SEMANTIC_ACTION | RESEARCH_ONLY |
| MODEL_SELECT | EXPERIMENTAL |
| FULL_MODEL | RESEARCH_ONLY |
| DYNAMIC_CONTROL | RESEARCH_ONLY |
| Capability registry | BETA |
| Argument binder | BETA |
| Verification | PRODUCT_READY |
| Model capability profiles | EXPERIMENTAL |
| Escalation | RESEARCH_ONLY |

## Reproducibility and limitations

Raw responses, prompt hashes, tool-schema data, latency, tokens, selected capabilities, arguments, executions, verification and failure categories are under `results/capability_decomposition_v01/`. The Qwen run is intentionally smaller than Gemma's run. The fixture is controlled rather than connected to real email/calendar systems. Medians do not include hardware-normalization. Failure-injection results are conditional on forced failures. These constraints prevent universal model-quality or deployment-reliability claims.

