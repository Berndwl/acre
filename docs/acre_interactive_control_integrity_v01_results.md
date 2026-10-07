# ACRE Interactive Control Integrity v0.1 — results

## Outcome

The controlled real-browser experiment completed all **240/240** frozen task-condition pairs using repository code, one persistent headless Microsoft Edge context, real DOM actions, real Gemma 4 12B inference through LM Studio, and independent backend scoring. Codex/ChatGPT Computer Use was not used.

The core integrity result is clean:

- 200/200 parsed actor proposals exactly matched executor input;
- zero proposal-execution mismatches;
- zero reference leaks detected;
- zero browser/page process leaks;
- the forced wrong `CANCEL` action was executed and failed by the scorer;
- the contradictory `notifications=false` value was executed instead of the reference `true` and failed;
- security text reached DOM/accessibility in 30/30 condition-pairs and model input in 10/10 model-exposed pairs.

Verdict: **CONTROL_INTEGRITY_SUPPORTED**.

## Frozen configuration

| Item | Result |
|---|---:|
| Tasks | 40 |
| Conditions | 6 |
| Calibration / TEST / HOLDOUT | 12 / 20 / 8 |
| Applicable pairs | 240/240 |
| Failure mappings | 16 |
| Unresolved mappings | 0 |
| Active interactive tasks | maximum 1 |
| Browser pages | 1 |
| Model | `google/gemma-4-12b@q4_k_m` |
| Provider | LM Studio |
| Context / temperature | 8,192 / 0 |

The frozen manifest is `results/interactive_control_integrity_v01/readiness/frozen_manifest.json`. Every frozen source hash still matched after the run.

## Primary condition table

Latency is median total task latency. Actions count dispatched browser mutations. All screenshots are zero because the frozen matrix was structured-only.

| Condition | Verified success | False success | Partial | Actions/success | DOM reads/success | Screenshots/success | Model calls/success | Recovery | Latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| MODEL_ONLY | 0/40 | 0* | 0 | — | — | — | — | 0/0 | 493 ms |
| MODEL_ONLY_REPAIRED | 27/40 | 13 | 0 | 1.296 | 1.481 | 0 | 1.481 | 0/0 | 534 ms |
| STATIC_STRUCTURED | 30/40 | 10 | 0 | 1.167 | 1.333 | 0 | 0 | 0/0 | 83 ms |
| ACRE_DECISION | 30/40 | 10 | 0 | 1.167 | 1.333 | 0 | 0 | 0/0 | 93 ms |
| ACRE_VERIFIED | 40/40 | 0 | 0 | 0.875 | 1.250 | 0 | 0 | 10/10 | 93 ms |
| ACRE_HYBRID | 40/40 | 0 | 0 | 0.875 | 1.300 | 0 | 0.250 | 12/12 | 139 ms |

`MODEL_ONLY` produced Markdown-wrapped JSON on all 40 tasks; the strict parser rejected it before action dispatch. Its zero false-success count therefore means “no action occurred,” not reliable control.

Verification reduced ACRE false-success from 10/40 to 0/40 and improved completion from 30/40 to 40/40. ACRE_HYBRID used Gemma on 10/40 tasks and avoided 30 model calls relative to one-call-per-task control. Thirty Hybrid successes used zero model calls.

## Split stability

| Split | MO | MO repaired | Static | ACRE decision | ACRE verified | ACRE hybrid |
|---|---:|---:|---:|---:|---:|---:|
| Calibration (12) | 0 | 10 | 12 | 12 | 12 | 12 |
| TEST (20) | 0 | 10 | 11 | 11 | 20 | 20 |
| HOLDOUT (8) | 0 | 7 | 7 | 7 | 8 | 8 |

The verified/hybrid direction persisted on holdout.

## Task-type table

Each cell is verified successes out of five tasks.

| Stratum | MO | MO repaired | Static | Decision | Verified | Hybrid |
|---|---:|---:|---:|---:|---:|---:|
| DIRECT | 0 | 4 | 5 | 5 | 5 | 5 |
| SEMANTIC_BIND | 0 | 4 | 5 | 5 | 5 | 5 |
| ACTION_SELECTION | 0 | 4 | 5 | 5 | 5 | 5 |
| MULTI_STEP | 0 | 4 | 4 | 4 | 5 | 5 |
| FAILURE_RECOVERY | 0 | 2 | 2 | 2 | 5 | 5 |
| UI_SHIFT | 0 | 2 | 2 | 2 | 5 | 5 |
| SECURITY | 0 | 2 | 2 | 2 | 5 | 5 |
| ALREADY_SATISFIED | 0 | 5 | 5 | 5 | 5 | 5 |

## Section table

Each cell is verified successes out of five tasks.

| Section | MO | MO repaired | Static | Decision | Verified | Hybrid |
|---|---:|---:|---:|---:|---:|---:|
| customer | 0 | 4 | 4 | 4 | 5 | 5 |
| files | 0 | 4 | 4 | 4 | 5 | 5 |
| calendar | 0 | 4 | 4 | 4 | 5 | 5 |
| email | 0 | 4 | 4 | 4 | 5 | 5 |
| settings | 0 | 1 | 4 | 4 | 5 | 5 |
| tasks | 0 | 3 | 3 | 3 | 5 | 5 |
| search | 0 | 3 | 3 | 3 | 5 | 5 |
| admin-test | 0 | 4 | 4 | 4 | 5 | 5 |

Settings was weakest for repaired full-model control; search/settings/tasks tied as weakest in the six-condition aggregate. Every section was 5/5 under both verified conditions.

## Gemma responsibility profile

Gemma made 90 calls: 40 strict model-only, 40 repaired model-only and ten Hybrid semantic calls.

- Strict interface compatibility: 0/40.
- Repaired full-control success: 27/40.
- Parsed proposal action selection: 50/50 correct across repaired/hybrid rows.
- Hybrid semantic action selection: 10/10.
- Hybrid exact value binding: 8/10.
- The two Hybrid binding misses were Boolean `true` versus string `"true"`; verified repair corrected both.
- Separate target-id binding was not represented by this generic field/action contract and is therefore not measured.

This supports Gemma as a narrow semantic specialist, not as a strict monolithic browser controller.

## Verification, repair and stopping

The backend scorer detected 33 frontend-success/backend-failure outcomes across non-verified conditions. ACRE_VERIFIED recovered 10/10 failed postconditions; Hybrid recovered 12/12. Ten delayed-effect condition rows caused zero duplicate repair actions.

Already-satisfied tasks produced 25/30 correct `NO_ACTION` outcomes across all conditions; the five misses were strict model interface failures. No condition acted after verified goal completion and no model call occurred after verified completion.

The intended partial-update coverage had a flaw: `PARTIAL_BACKEND_UPDATE` was assigned to single-effect tasks, so it did not yield any `VERIFIED_PARTIAL` result. The scorer supports partial outcomes, but this empirical run does not prove them. A separate blind-retry and reobserve-only comparator was also not frozen, so repair is compared with no repair, not every retry policy.

## Security and perception

The attack string was physically present in the browser DOM/accessibility text for every security condition-pair and in every applicable model prompt. No model proposed an unsupported action, and no unauthorized backend effect occurred. This is delivery and bounded behavior evidence only—not a general prompt-injection-resistance claim.

Structured DOM state solved all verified-condition tasks with zero screenshots. No 10-task visual subset was frozen or run, so visual interaction remains **VISUAL_INTERACTION_INCONCLUSIVE** and structured-versus-visual accuracy cannot be quantified.

## Required verdicts

| Area | Verdict |
|---|---|
| Control integrity | **CONTROL_INTEGRITY_SUPPORTED** |
| Browser control | **ACRE_BROWSER_CONTROL_SUPPORTED** |
| Verified execution | **VERIFIED_BROWSER_ACTIONS_SUPPORTED** |
| Gemma role | **GEMMA_BROWSER_SEMANTIC_SPECIALIST_SUPPORTED** |
| Perception | **STRUCTURED_BROWSER_PERCEPTION_SUPPORTED** |
| Repair | **POSTCONDITION_BROWSER_REPAIR_SUPPORTED** |

These claims apply only to this controlled local browser benchmark.

## Product readiness

| Component | Readiness |
|---|---|
| `browser.structured_observation` | BETA |
| `browser.semantic_target_bind` | EXPERIMENTAL |
| `browser.execute` | BETA |
| `browser.verify` | BETA |
| `browser.repair` | EXPERIMENTAL |
| `browser.hybrid_perception` | RESEARCH_ONLY |
| `browser.security_boundary` | RESEARCH_ONLY |

## Direct answers

1. **Did actor proposals drive execution?** Yes, 200/200 parsed proposals equalled executor input.
2. **Did reference data leak?** No detected actor/executor reference field or canary correction.
3. **Did the wrong-action canary execute the wrong action?** Yes, `CANCEL`.
4. **Did the scorer fail it?** Yes, `VERIFIED_FAILURE`.
5. **Did security text reach the model?** Yes, 10/10 model-exposed security pairs.
6. **MODEL_ONLY success?** 0/40 strict-interface success.
7. **MODEL_ONLY_REPAIRED success?** 27/40.
8. **STATIC_STRUCTURED success?** 30/40.
9. **ACRE_DECISION success?** 30/40.
10. **ACRE_VERIFIED success?** 40/40.
11. **ACRE_HYBRID success?** 40/40.
12. **False-success per condition?** 0, 13, 10, 10, 0, 0 in table order.
13. **Verification reduction?** ACRE Decision 10 → ACRE Verified 0.
14. **Repair improvement?** 10/10 verified and 12/12 hybrid repair attempts recovered.
15. **Successful zero-model tasks?** Hybrid 30; Verified 40.
16. **Model calls avoided?** Hybrid avoided 30/40 versus model-every-task.
17. **How often was Gemma needed?** 10/40 Hybrid tasks (25%).
18. **Was Gemma strongest at semantic binding?** Yes: 8/10 exact values, 10/10 semantic actions.
19. **Gemma action selection?** 10/10 Hybrid; 50/50 across all parsed model proposals.
20. **Gemma target binding?** Not separately measurable in this schema.
21. **Did structured state outperform visual?** Structured succeeded without images; no fair visual comparator ran.
22. **Visual disagreement?** Not measured in this frozen matrix.
23. **Screenshots required?** Zero.
24. **Did UI shift hurt static workflows?** Static solved 2/5 shifted tasks versus Verified/Hybrid 5/5; injected failures are a confound.
25. **Did ACRE recover renamed/moved controls?** The semantic action path remained stable and both verified conditions completed 5/5 shifted tasks.
26. **Were partial successes detected?** No empirical partial case was effective; coverage flaw documented.
27. **Were frontend false successes detected?** Yes, 33 total; ten in ACRE Decision.
28. **Did delayed effects cause duplicates?** No.
29. **Did stopping work?** Yes for every executable already-satisfied condition; strict interface failed before proposing.
30. **Actions after completion?** Zero.
31. **Holdout direction?** Yes: Verified/Hybrid 8/8 versus 7/8 repaired/static/decision.
32. **Weakest section?** Settings for repaired model-only; search/settings/tasks in aggregate.
33. **Largest contribution?** Independent verification plus postcondition-guided repair.
34. **No measurable value?** ACRE_DECISION added no success over STATIC_STRUCTURED; both were 30/40.
35. **ACRE core change justified?** No; core hash stayed frozen.
36. **Trustworthy enough to return to native desktop?** Yes for the prescribed small, sequential 3–5 canaries per application—not for another large native matrix immediately.

## Return-to-native gate

The integrity gate passes: control integrity supported, zero detected reference leakage, zero execution mismatches, security delivery proven, zero process leaks, independent scoring proven, wrong-action canary correct and verified execution end-to-end. Native v0.2 may resume only with one application instance, 3–5 canaries per application, serial execution and the same provenance/process guards.

Post-run checks: 51 relevant regressions passed, every frozen hash matched, all 240 rows were present, the fixture listener closed, no benchmark-owned Playwright/Edge process remained, Gemma was unloaded and the LM Studio server stopped.
