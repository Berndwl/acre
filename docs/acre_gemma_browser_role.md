# Gemma 4 12B browser role

Gemma 4 12B Instruct ran through LM Studio as `google/gemma-4-12b@q4_k_m`, Q4_K_M, 8,192-token context, temperature 0.

Strict model-only produced Markdown-wrapped JSON on all 40 tasks and therefore scored 0/40 under the frozen strict interface. Deterministic fence repair raised full-control completion to 27/40. In the ten Hybrid semantic tasks, Gemma selected the correct action 10/10 and bound the exact value 8/10; the two Boolean type mismatches were corrected by verified repair. Hybrid therefore reached 40/40 while using Gemma on only 10/40 tasks.

The benchmark has no independent target-id binding dimension; it measures semantic field/value binding instead. No claim is made that Gemma is a general browser controller.

Verdict: **GEMMA_BROWSER_SEMANTIC_SPECIALIST_SUPPORTED**.
