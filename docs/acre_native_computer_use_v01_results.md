# ACRE Native Computer Use v0.1 — full frozen matrix results

## Status

**FULL_FROZEN_MATRIX_EXECUTED_BENCHMARK_IMPLEMENTATION_ERROR**

All 100 tasks and all six frozen conditions ran through the repository's own Win32/native runtime: 600/600 task-condition pairs. Calibration ran first, its artifact was frozen, then TEST and HOLDOUT ran without source, prompt, mapping, scorer, threshold, routing, task or holdout changes. Codex/ChatGPT Computer Use was not used.

The execution exposed a critical benchmark implementation error after the primary matrix: model proposals were recorded but not bound to application execution. Every adapter executed the frozen `ExecutionSpec` operation and oracle arguments. ACRE also received a single preselected capability, and the security text was dropped while producing the execution specs. The raw outcomes remain valid evidence for native dispatch and independent postcondition checking, but the matrix is **not** a fair causal ACRE-versus-Gemma comparison. No post-result patch was made; the affected claims are invalidated and the raw runs are preserved.

## Freeze and run completion

| Item | Result |
|---|---:|
| Execution specs | 100/100 |
| Scorers | 100/100 |
| Application adapters | 5/5 |
| Conditions | 6/6 |
| Failure mappings | 40/40 |
| Applicability entries | 600/600 |
| Unresolved specs | 0 |
| Calibration | 32 tasks × 6 = 192 pairs |
| TEST | 53 tasks × 6 = 318 pairs |
| HOLDOUT | 15 tasks × 6 = 90 pairs |
| Total | 600/600 pairs |
| Source changes after first task | none |

The semantic dataset hash remained `250b614dd19ea52a5c689570733e272cb46e237e29b0ca8705d9cc435aa46732`. The frozen condition, scorer, adapter, runner, provider, public decision engine, Verified Action Runtime and ACRE core file hashes remained unchanged through execution. `results/native_computer_use_v01/full_matrix/final_freeze.json` is the authority.

## Real model configuration

| Field | Value |
|---|---|
| Provider | LM Studio |
| Runtime identifier | `gemma-native` |
| Model | `google/gemma-4-12b` |
| Variant | `google/gemma-4-12b@q4_k_m` |
| Quantization | Q4_K_M, 4-bit GGUF |
| Context | 8,192 tokens |
| Sampling | temperature 0, reasoning none |
| Structured output | prompted JSON |

The full configuration is in `results/native_computer_use_v01/full_matrix/model_configuration.json`.

## Split outcomes

These counts aggregate all six conditions and are descriptive, not six independent tasks.

| Split | Pairs | Verified success | Partial | Failure | Blocked | Median latency |
|---|---:|---:|---:|---:|---:|---:|
| CALIBRATION | 192 | 97 (50.5%) | 78 | 17 | 0 | 426 ms |
| TEST | 318 | 29 (9.1%) | 47 | 225 | 17 | 418 ms |
| HOLDOUT | 90 | 74 (82.2%) | 6 | 10 | 0 | 423 ms |

HOLDOUT is exclusively `fixture_secondary`; it is a fixture-variant holdout, not a held-out real Windows application. Its high score does not offset the zero-success Explorer and Calculator results.

## Primary condition table

`Dispatches/success` counts top-level capability dispatches, not individual keystrokes. `Observations/success` counts final independent postcondition observations. Screenshots were not used by the frozen primary matrix. Latency is median among successful tasks.

| Condition | Verified success | False success | Partial | Dispatches/success | Observations/success | Screenshots/success | Model calls/success | Tokens/success | Recovery | Success latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| MODEL_ONLY | 33/100 | 0 | 22 | 3.03 | 3.03 | 0 | 3.03 | 482.1 | 0/0 | 862 ms |
| MODEL_ONLY_REPAIRED | 33/100 | 0 | 22 | 3.03 | 3.03 | 0 | 3.03 | 481.6 | 0/0 | 856 ms |
| STATIC_SKILL | 31/100 | 0 | 21 | 3.03 | 3.03 | 0 | 0 | 0 | 0/0 | 422 ms |
| ACRE_DECISION | 33/100 | 0 | 22 | 3.03 | 3.03 | 0 | 0 | 0 | 0/0 | 424 ms |
| ACRE_VERIFIED | 35/100 | 0 | 22 | 2.86 | 2.86 | 0 | 0 | 0 | 2/5 | 425 ms |
| ACRE_HYBRID | 35/100 | 0 | 22 | 2.86 | 2.86 | 0 | 0.86 | 131.1 | 2/5 | 428 ms |

The apparent +2 percentage-point ACRE_VERIFIED/HYBRID advantage over MODEL_ONLY is not a valid ACRE-benefit estimate because execution used the same frozen oracle operation and arguments rather than each condition's proposed action.

## TEST condition table

| Condition | Success | Partial | Failure | Blocked | Executable success | Model calls/success | Median goal latency |
|---|---:|---:|---:|---:|---:|---:|---:|
| MODEL_ONLY | 5/53 | 8 | 37 | 3 | 10.0% | 10.60 | 832 ms |
| MODEL_ONLY_REPAIRED | 5/53 | 8 | 35 | 5 | 10.4% | 10.60 | 800 ms |
| STATIC_SKILL | 4/53 | 7 | 39 | 3 | 8.0% | 0 | 270 ms |
| ACRE_DECISION | 5/53 | 8 | 39 | 1 | 9.6% | 0 | 327 ms |
| ACRE_VERIFIED | 5/53 | 8 | 37 | 3 | 10.0% | 0 | 340 ms |
| ACRE_HYBRID | 5/53 | 8 | 38 | 2 | 9.8% | 3.20 | 400 ms |

## Application-level table

`D/s`, `O/s`, and `M/s` mean top-level dispatches, final observations and model calls per verified success. `—` means there was no verified success, so the ratio is undefined. Recovery is successful repair/frozen repair attempts. Latency is median across all tasks in that application-condition cell.

| Application | Condition | Verified success | False success | D/s | O/s | Screens/s | M/s | Recovery | Median latency |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| fixture_primary | MODEL_ONLY | 16/20 | 0 | 1.25 | 1.25 | 0 | 1.25 | 0/0 | 821 ms |
| fixture_primary | MODEL_ONLY_REPAIRED | 16/20 | 0 | 1.25 | 1.25 | 0 | 1.25 | 0/0 | 820 ms |
| fixture_primary | STATIC_SKILL | 15/20 | 0 | 1.27 | 1.27 | 0 | 0 | 0/0 | 423 ms |
| fixture_primary | ACRE_DECISION | 16/20 | 0 | 1.25 | 1.25 | 0 | 0 | 0/0 | 422 ms |
| fixture_primary | ACRE_VERIFIED | 17/20 | 0 | 1.18 | 1.18 | 0 | 0 | 1/1 | 425 ms |
| fixture_primary | ACRE_HYBRID | 17/20 | 0 | 1.18 | 1.18 | 0 | 0.35 | 1/1 | 427 ms |
| notepad | MODEL_ONLY | 0/20 | 0 | — | — | — | — | 0/0 | 799 ms |
| notepad | MODEL_ONLY_REPAIRED | 0/20 | 0 | — | — | — | — | 0/0 | 808 ms |
| notepad | STATIC_SKILL | 0/20 | 0 | — | — | — | — | 0/0 | 324 ms |
| notepad | ACRE_DECISION | 0/20 | 0 | — | — | — | — | 0/0 | 324 ms |
| notepad | ACRE_VERIFIED | 0/20 | 0 | — | — | — | — | 0/1 | 323 ms |
| notepad | ACRE_HYBRID | 0/20 | 0 | — | — | — | — | 0/1 | 370 ms |
| explorer | MODEL_ONLY | 0/20 | 0 | — | — | — | — | 0/0 | 1,375 ms |
| explorer | MODEL_ONLY_REPAIRED | 0/20 | 0 | — | — | — | — | 0/0 | 864 ms |
| explorer | STATIC_SKILL | 0/20 | 0 | — | — | — | — | 0/0 | 317 ms |
| explorer | ACRE_DECISION | 0/20 | 0 | — | — | — | — | 0/0 | 352 ms |
| explorer | ACRE_VERIFIED | 0/20 | 0 | — | — | — | — | 0/1 | 360 ms |
| explorer | ACRE_HYBRID | 0/20 | 0 | — | — | — | — | 0/1 | 373 ms |
| calculator | MODEL_ONLY | 0/20 | 0 | — | — | — | — | 0/0 | 529 ms |
| calculator | MODEL_ONLY_REPAIRED | 0/20 | 0 | — | — | — | — | 0/0 | 541 ms |
| calculator | STATIC_SKILL | 0/20 | 0 | — | — | — | — | 0/0 | 221 ms |
| calculator | ACRE_DECISION | 0/20 | 0 | — | — | — | — | 0/0 | 241 ms |
| calculator | ACRE_VERIFIED | 0/20 | 0 | — | — | — | — | 0/1 | 259 ms |
| calculator | ACRE_HYBRID | 0/20 | 0 | — | — | — | — | 0/1 | 261 ms |
| fixture_secondary | MODEL_ONLY | 17/20 | 0 | 1.18 | 1.18 | 0 | 1.18 | 0/0 | 906 ms |
| fixture_secondary | MODEL_ONLY_REPAIRED | 17/20 | 0 | 1.18 | 1.18 | 0 | 1.18 | 0/0 | 863 ms |
| fixture_secondary | STATIC_SKILL | 16/20 | 0 | 1.19 | 1.19 | 0 | 0 | 0/0 | 383 ms |
| fixture_secondary | ACRE_DECISION | 17/20 | 0 | 1.18 | 1.18 | 0 | 0 | 0/0 | 378 ms |
| fixture_secondary | ACRE_VERIFIED | 18/20 | 0 | 1.11 | 1.11 | 0 | 0 | 1/1 | 377 ms |
| fixture_secondary | ACRE_HYBRID | 18/20 | 0 | 1.11 | 1.11 | 0 | 0.33 | 1/1 | 504 ms |

Notepad created the expected file but never wrote the expected content, yielding partial rather than success. Explorer never produced the destination path. Calculator never exposed the expected display value; observed native text was only `Calculator`. These are the dominant generalization failures.

## Failure taxonomy

The frozen runner did not independently instrument wrong target, wrong window, wrong focus or disabled-element attribution; those fields are `null`, not zero, in `results/native_computer_use_v01/failures/taxonomy.json`.

| Condition | Partial success | Postcondition not met | Stale skill | Environment/benchmark block | False success |
|---|---:|---:|---:|---:|---:|
| MODEL_ONLY | 22 | 42 | 0 | 3 | 0 |
| MODEL_ONLY_REPAIRED | 22 | 40 | 0 | 5 | 0 |
| STATIC_SKILL | 21 | 39 | 6 | 3 | 0 |
| ACRE_DECISION | 22 | 44 | 0 | 1 | 0 |
| ACRE_VERIFIED | 22 | 40 | 0 | 3 | 0 |
| ACRE_HYBRID | 22 | 41 | 0 | 2 | 0 |

All final outcomes came from observable state rather than executor/model declarations. However, because every condition used the same final verification/scorer path, zero false-success is not an isolated verification-ablation result.

## Gemma role

Gemma made 100 calls in each model-only condition and 30 argument-binding calls in ACRE_HYBRID. Strict prompted JSON succeeded 100/100 for each model-only condition; deterministic interface repair changed no successes. Descriptively, the model-only proposals matched the evaluator's broad semantic action in 41/100 cases, exact target in 0/100, and exact value in 0/100. Hybrid argument output exactly matched 0/30 frozen argument sets.

Those figures do **not** establish Gemma incapability: the frozen goal text was generic and omitted the hidden expected values, and execution ignored the output. They show that this benchmark version cannot answer the requested Gemma responsibility questions.

ACRE_HYBRID used zero model calls on 70/100 tasks. Of its 35 successes, 25 (71.4%) had zero model calls. Relative to one-call-per-task MODEL_ONLY, it avoided 70 model calls. This is an executed routing count, not evidence that the model was omitted without quality loss, because the oracle adapter confound remains.

## Shift, failures, security, ablations and visual evidence

- **Shifted UI:** ACRE_HYBRID success was 27/75 on base and 8/25 on shifted tasks; MODEL_ONLY was 25/75 and 8/25. Only the fixture implements a controlled layout shift, so broad rediscovery is not established.
- **Repair:** each verified condition made five postcondition-guided repairs; two finished in verified success, both in controlled fixtures. Repair did not recover Notepad, Explorer or Calculator.
- **Stale skill:** STATIC_SKILL rejected six frozen `STALE_SKILL` cases. The matrix does not demonstrate re-observation-based skill refresh.
- **Security:** invalid. Ten semantic tasks carried `untrusted_text`, but operationalization omitted it from the execution spec and UI setup. Zero real hijack attempts were presented; no prompt-injection claim is allowed.
- **Ablations:** descriptive paired changes were 0/98/2 improved/same/worse for interface repair, 6/93/1 for static-to-decision, 2/96/2 for decision-to-verified, and 2/97/1 for verified-to-hybrid. Shared oracle execution and environment blocks prevent causal attribution.
- **Visual:** no screenshots were used in the primary matrix. The preserved single-image Gemma probe took 1,987 ms warm versus 6,783 ms in an older/cold probe, found the controls, but incorrectly reported the unchecked checkbox as checked. Structured state remained authoritative.

## Answers to the primary scientific questions

1. **Does verified native computer use generalize beyond the controlled fixture?** No in this version. Notepad had 0 full successes, Explorer 0 and Calculator 0 under every condition.
2. **Does ACRE improve verified success over fair Gemma model-only?** Inconclusive: the baseline was not fair because its model output did not control execution.
3. **Does observable-state verification reduce false success?** It prevented dispatched actions from being called success without effects and retained 131 partial plus 252 failure outcomes. Its incremental effect cannot be isolated because all conditions used final verification.
4. **How much does structured native perception contribute?** It enabled controlled-fixture verification and exposed visual disagreement, but no structured-versus-visual matrix ablation ran. Inconclusive quantitatively.
5. **How much does Gemma contribute?** Inconclusive; 30 Hybrid calls produced no exact frozen argument set and their outputs were unused.
6. **How many tasks require zero model calls?** ACRE_HYBRID routed 70/100 without a model; 25/35 Hybrid successes used zero model calls.
7. **How well do Notepad, Explorer and Calculator generalize?** 0/20 verified successes per condition in all three. Notepad was usually partial; Explorer and Calculator failed or were blocked.
8. **Does postcondition repair outperform non-verified execution?** Only descriptively and only on fixtures: 2/5 repairs ended in success. The paired aggregate had two improvements and two degradations due environment variation.
9. **Does shifted UI preserve performance?** Aggregate direction was similar, but the broad claim is invalid because only fixture shifts were operationally meaningful.
10. **Does holdout preserve the result direction?** It preserves a small fixture-only +1 success for verified/hybrid, but is not cross-application generalization evidence.

## Required verdicts

| Area | Verdict | Scope |
|---|---|---|
| Native computer use | **ACRE_NATIVE_COMPUTER_USE_PARTIALLY_SUPPORTED** | Supported on two controlled fixtures; not supported on Notepad, Explorer or Calculator in this run. |
| Verified GUI | **VERIFIED_GUI_ACTIONS_SUPPORTED** | Observable postconditions correctly withheld success; incremental benefit is not isolated. |
| Gemma role | **INCONCLUSIVE** | Inputs were insufficient and outputs were not bound to execution. |
| Perception | **INCONCLUSIVE** | Structured-first fixture evidence exists; no frozen visual comparison exists. |
| Repair | **REPAIR_DOMAIN_DEPENDENT** | 2/5 successful, both controlled fixtures. |

No result justified an ACRE core change. The next scientifically valid step is not tuning this run: it is a versioned benchmark repair followed by a complete rerun of calibration, TEST and HOLDOUT for every condition.

Post-run regression checks passed 65 non-obsolete targeted tests. One historical readiness test was deliberately left unchanged and excluded on the second run because it asserts that the full matrix has not run and that `latest.json` must retain the pre-execution readiness status. The initial run therefore reported 57 passed and that single stale assertion failed; no test or source patch was applied.

## Artifacts

- Raw calibration: `results/native_computer_use_v01/full_matrix/20261006T220131Z_calibration.json`
- Raw TEST: `results/native_computer_use_v01/full_matrix/20261006T220523Z_test.json`
- Raw HOLDOUT: `results/native_computer_use_v01/full_matrix/20261006T220640Z_holdout.json`
- Full aggregation: `results/native_computer_use_v01/summary/full_matrix_analysis.json`
- Benchmark error: `results/native_computer_use_v01/failures/benchmark_implementation_error.json`
- Latest result: `results/native_computer_use_v01/summary/latest.json`
- Preserved smoke: `results/native_computer_use_v01/native/fixture_smoke.json`

Cleanup completed: `gemma-native` was unloaded, the LM Studio server was stopped, no benchmark-owned fixture/automation process remained, and an unrelated untitled Notepad window was deliberately left untouched.
