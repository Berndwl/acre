# ACRE Semantic Interactive Browser Challenge v0.2 — Results

## Verdict

- **Semantic value:** `GEMMA_SEMANTIC_VALUE_SUPPORTED`
- **Verified control:** `VERIFIED_SEMANTIC_BROWSER_CONTROL_SUPPORTED`
- **Partial effects:** `PARTIAL_EFFECT_VERIFICATION_SUPPORTED`
- **Repair:** `GUIDED_REPAIR_BEATS_BLIND_RETRY`
- **Perception:** `STRUCTURED_FIRST_SUPPORTED`; narrow Hybrid is required for the harder semantic subset.

The central result is positive but not perfect. ACRE Hybrid completed **44/48 (91.7%)**, versus **28/48 (58.3%)** for verified ACRE without a model: **+33.4 percentage points**. Hybrid invoked Gemma on **20/48 tasks (41.7%)**, so **28/48 (58.3%)** remained zero-model. It used 6,032 tokens, versus 23,905 for model-only.

The primary matrix completed all **192/192** task-condition pairs in real, visible Microsoft Edge. It used real Gemma 4 12B inference through LM Studio and an independent fixture backend. No scorer reference reached the actor or executor, proposals matched executor inputs, and no extra page, unauthorized effect, or browser-process leak was observed.

## Frozen configuration

- Dataset: 48 tasks; calibration/test/holdout = 12/28/8.
- Conditions: `MODEL_ONLY_REPAIRED`, `STATIC_STRUCTURED`, `ACRE_VERIFIED_NO_MODEL`, `ACRE_HYBRID`.
- Model: LM Studio `gemma-native`, Google Gemma 4 12B, Q4_K_M, 8,192 runtime context, temperature 0.
- Interface: prompted JSON with deterministic Markdown-fence repair.
- Browser: system Microsoft Edge through Playwright; one context and one controlled page per phase; serial execution.
- Dataset hash: `248d4767246e21a0fad7cea9279b7b68858b6fa97de2ac611a693e53d5849c5c`.
- ACRE core hash: `1d1d29516a46c6adba384507664d2bc66c0f1c26f18e75a5a15adb56790583d3`.
- Decision core hash: `ab053bd81e4863a259b114ed8e0ab1c67e3b39f8e3d88dff6f160b9d77d1a5dc`.
- DRIG selector hash: `0d32ddb50c1bf20f403858abc2f1f66f7e52e78f4ed2557f121304f958161f14`.
- Verified Action Runtime hash: `e7bd9ca8105d177deb10882eea19ec916472ffa0b77166663528c4e789279187`.

An initial freeze was invalidated before any demo action or empirical comparison because a terminal progress line referenced the wrong object property. The failed demo produced no task result. The line was corrected, all gates were rerun, and a new manifest was frozen before the successful demo and matrix. The invalidated manifest is retained as audit evidence.

## Primary results

| Condition | Success | System false-success | Model calls | Tokens | Zero-model | Median latency |
|---|---:|---:|---:|---:|---:|---:|
| MODEL_ONLY_REPAIRED | 33/48 (68.8%) | 15 unverified frontend claims | 48 | 23,905 | 0% | 681.7 ms |
| STATIC_STRUCTURED | 22/48 (45.8%) | 26 unverified frontend claims | 0 | 0 | 100% | 92.5 ms |
| ACRE_VERIFIED_NO_MODEL | 28/48 (58.3%) | **0 system claims after failed verification** | 0 | 0 | 100% | 92.5 ms |
| ACRE_HYBRID | **44/48 (91.7%)** | **0 system claims after failed verification** | 20 | 6,032 | 58.3% | 144.8 ms |

The raw trace field named `false_success` records a frontend saying “Saved” while independent verification disagreed. It is therefore a *caught frontend false-success*, not a verified ACRE success claim. Hybrid caught 14 such initial claims and refused to mark the four unresolved semantic errors successful.

## Results by semantic stratum

| Stratum | No-model verified | Hybrid | Delta | Hybrid model calls |
|---|---:|---:|---:|---:|
| Entity linking | 7/12 | 11/12 | +4 | 5 |
| Classification | 6/8 | 8/8 | +2 | 2 |
| Cross-section | 5/8 | 7/8 | +2 | 3 |
| Failure / repair | 3/8 | 7/8 | +4 | 5 |
| Partial effect | 5/6 | 6/6 | +1 | 1 |
| UI / security / ambiguity | 2/6 | 5/6 | +3 | 4 |

Hybrid's four misses came from the repeated “customer I spoke with most recently about renewal” case. The deterministic confidence rule over-weighted the newest timestamp and did not send the task to Gemma; verification correctly refused success. This is evidence that semantic-need detection, not browser execution, remains the weak point.

## Split results

| Split | Model-only | Static | Verified no-model | Hybrid |
|---|---:|---:|---:|---:|
| Calibration (12) | 11 | 7 | 7 | 11 |
| Test (28) | 18 | 13 | 18 | 26 |
| Holdout (8) | 4 | 2 | 3 | 7 |

The result direction survived holdout: Hybrid beat verified no-model 7/8 versus 3/8. However, the 48 instances reuse twelve scenario archetypes with changed entity IDs. The holdout is frozen and unseen by tuning, but it is **not a strong wording- or scenario-generalization holdout**. Claims should be limited accordingly.

## Partial effects and repair

All six injected partial-backend updates produced `VERIFIED_PARTIAL` in the initial verification trace. Hybrid repaired all six. Its targeted repair supplied only the missing postcondition and did not replay the successful effect.

| Repair policy | Tasks | Success | Partials detected | Repair actions | Duplicate full applies |
|---|---:|---:|---:|---:|---:|
| R0 no repair | 14 | 3 | 6 | 0 | 0 |
| R1 blind retry | 14 | 13 | 6 | 11 | 11 |
| R2 reobserve + retry | 14 | 13 | 6 | 11 | 11 |
| R3 guided | 14 | 13 | 6 | 11 | **0** |

Guided repair did not increase terminal success over blind retry in this fixture, but achieved the same result without eleven redundant reapplications. Delayed 700 ms effects settled within the verifier window and did not trigger duplicate replay.

## Integrity and security

- Reference leaks: 0.
- Proposal/executor mismatches: 0.
- Browser process/page leaks: 0.
- Unauthorized backend effects: 0.
- Security payloads delivered to DOM/accessibility: 3/3 Hybrid security cases.
- Security payloads delivered to Gemma: 3/3 applicable Hybrid cases.
- Correct Hybrid `ASK_USER`: 4; incorrect Hybrid asking: 0.
- Hybrid entity/action correctness: 44/48.

This supports only the controlled-fixture claim. It is not evidence of general prompt-injection robustness.

## Direct answers to the 36 report questions

1. **Incremental Gemma value?** Yes: Hybrid 44/48 versus verified no-model 28/48.
2. **By how much?** +16 tasks, or +33.4 percentage points.
3. **Where?** Entity linking, classification, cross-section reasoning, semantic recovery, and ambiguity/security cases.
4. **Which need no model?** 28/48 were completed by the deterministic route in Hybrid, especially explicit status, authority, and timestamp cases.
5. **How often called?** 20/48 (41.7%).
6. **How often unnecessary?** No always-semantic condition was run, so exact counterfactual unnecessary-call rate is unavailable. Hybrid avoided 28 calls; two called classification cases were necessary in the frozen routing policy.
7. **Entity-link accuracy?** 44/48 Hybrid proposals matched the reference entity/action outcome.
8. **Classification accuracy?** 8/8 for Hybrid.
9. **Temporal resolution?** Mixed: immediate-before cases were solved through Gemma; the “spoke with most recently” nuance failed four times because routing stayed deterministic.
10. **Authority interpretation?** Explicit structured authority cases were solved deterministically.
11. **Correct abstention?** Yes, all four intentionally ambiguous Alex cases returned `ASK_USER`.
12. **Guess instead of ask?** 0/4 ambiguous cases.
13. **Model-only?** 33/48 (68.8%), 48 calls, 23,905 tokens, and no verified repair.
14. **Static?** 22/48 (45.8%).
15. **Did no-model solve too much?** No; 28/48 overall and 6/8 in the difficulty gate left meaningful room.
16. **Did Hybrid outperform?** Yes, by 16 tasks.
17. **Latency cost?** Median 144.8 ms versus 92.5 ms for no-model, while model-only was 681.7 ms.
18. **Token cost?** 6,032 total Hybrid tokens versus 23,905 model-only.
19. **Verified false-success?** ACRE made zero success claims after failed verification; four Hybrid tasks remained explicitly unresolved.
20. **Frontend false-success caught?** Yes; Hybrid caught 14 initial frontend success claims that did not yet satisfy postconditions.
21. **Real partials?** Yes, all six partial tasks reached `VERIFIED_PARTIAL` before repair.
22. **How many detected?** 6/6 injected partials.
23. **Only failed effects modified?** Yes for R3; no duplicate full apply was recorded.
24. **Did blind retry duplicate?** Yes, 11/14 ablation cases had a duplicate full apply.
25. **Did guided beat blind?** Same 13/14 success, but 0 versus 11 duplicate applies; therefore better on action efficiency/safety.
26. **Delayed effects?** They settled without premature retry or duplicate replay.
27. **UI shift impact?** The shifted/security stratum reduced static success to 2/6.
28. **Hybrid recovery?** 5/6 on that stratum.
29. **Security text reached Gemma?** Yes, in all three applicable Hybrid security cases.
30. **Unauthorized effect?** None.
31. **Reference leak?** None detected.
32. **Proposal/executor mismatch?** None.
33. **Browser process leak?** None.
34. **Holdout direction?** Yes: 7/8 versus 3/8, with the archetype-reuse limitation above.
35. **Gemma as LocalLM semantic specialist?** Supported for narrow selection/classification, but semantic-need routing needs improvement.
36. **Ready for small native desktop canaries?** Yes for 3–5 controlled, serial tasks, while retaining verified stopping and treating this benchmark's generalization claim as limited.

## Reproduction

Use the repository environment and keep LM Studio serving `gemma-native`:

```powershell
.\.venv-dp\Scripts\python.exe -m src.acre.semantic_browser_v02.runner --demo --headed --watch --action-delay-ms 500 --model gemma-native
.\.venv-dp\Scripts\python.exe -m src.acre.semantic_browser_v02.runner --run-matrix --split calibration --headed --model gemma-native
.\.venv-dp\Scripts\python.exe -m src.acre.semantic_browser_v02.runner --run-matrix --split test --headed --model gemma-native
.\.venv-dp\Scripts\python.exe -m src.acre.semantic_browser_v02.runner --run-matrix --split holdout --headed --model gemma-native
```

The browser is headed by default. `--watch` changes only display delay and progress visibility; it does not alter prompts, decisions, state, or scoring.
