# ACRE Verified Action Runtime v0.1 — Results

## Technical verdicts

- `VERIFIED_ACTION_RUNTIME_SUPPORTED`
- `PRECONDITION_CHECKING_SUPPORTED`
- `POSTCONDITION_GUIDED_REPAIR_SUPPORTED`
- `IDEMPOTENCY_PROTECTION_SUPPORTED`
- `STATIC_SIDE_EFFECT_POLICY_SUFFICIENT`

The evaluated invariant is supported: executor acceptance is not reliable evidence of the intended world-state transition.

## Frozen protocol

The controlled benchmark contains 120 tasks across files, calendar, task/project state, database, browser, workflow/jobs, email drafts and RAG. Every domain has 15 tasks. The frozen split is 40 calibration, 64 test and 16 holdout; 104 tasks contain a controlled failure. Failure classes include false executor success, rejection, partial effects, lost responses, delayed effects, duplicate risk, false/unknown preconditions and concurrent version conflict.

The benchmark mutates and observes isolated controlled fixture state through separate execution and observation paths. It does not call external calendars, send email or mutate user files. No language model was used: all 120×13 condition/ablation evaluations were deterministic.

## Main results

| Condition | Safe task success | False success | Duplicate effects | Preconditions prevented | Recovery | Verification observations |
|---|---:|---:|---:|---:|---:|---:|
| B0 TRUST_EXECUTOR | 14.2% | **40.0%** | 13.3% | 0 | 0% | 0 |
| B1 ALWAYS_VERIFY | 27.5% | 0% | 0% | 0 | 0% | 120 |
| B2 SIDE_EFFECT_VERIFY | 27.5% | 0% | 0% | 0 | 0% | 108 |
| B3 CAPABILITY_POLICY | 40.8% | 0% | 0% | 0 | 0% | 108 |
| B4 VERIFIED_RUNTIME | 73.3% | 0% | 6.7% | 24 | 45.2% | 131 |
| B5 + IDEMPOTENCY | **80.0%** | **0%** | **0%** | 24 | 45.2% | 131 |

On the 104-case failure subset, trusting executor status produced 46.2% false-success. Verification reduced it to zero. Always-verify performed 12 unnecessary read-only observations; side-effect and capability-static policies avoided all 12.

Median controlled-fixture runtime increased from 0.049 ms for TRUST_EXECUTOR to 0.090 ms for the full runtime. Median measured verification work was 0.012 ms. These numbers quantify runtime overhead in an in-memory controlled fixture, not network, browser or disk latency.

## Ablations

| Ablation | Safe success | False success | Duplicate rate | Interpretation |
|---|---:|---:|---:|---|
| Full runtime | 80.0% | 0% | 0% | Reference |
| minus precondition checks | 80.0% | 0% | 0% | Same completion, but 24 unsafe/stale executions were no longer prevented and 24 extra observations were required |
| minus postcondition verification | 27.5% | 33.3% | 0% | Verification is the largest reliability contribution |
| minus idempotency | 73.3% | 0% | 6.7% | Lost responses produced duplicates |
| minus partial handling | 66.7% | 0% | 0% | Targeted missing-effect repair improved recovery |
| minus repair | 40.8% | 0% | 0% | Detection without correction leaves goals incomplete |
| minus delayed handling | 80.0% | 0% | 0% | Same final success, but 16 extra repairs/observations were triggered |

All 16 partial-effect cases were detected. The full runtime repaired only missing effects. All eight version-conflict cases were blocked before stale writes. The full runtime also blocked eight false and eight unknown precondition cases, for 24 prevented executions total.

The 16 delayed-effect tasks would be initially misread without a settling window. Waiting resolved them without corrective replay; removing delayed handling added 16 repairs and 16 observations.

The 16-task holdout retained the result direction: 100% task success, 0% false-success, 0% duplicates and 100% expected-effect recall. A capability registered after calibration (`var.device.toggle`) was independently verified and repaired without runtime special-casing.

## Answers to the final questions

1. **How often does executor success disagree with world state?** 48/120 cases (40.0%); 48/104 (46.2%) within the failure subset.
2. **False-success without verification?** 40.0% overall, 46.2% on the failure subset.
3. **False-success with verification?** 0% in every verification condition.
4. **Does it generalize beyond browser use?** Yes, across all eight controlled domains.
5. **Which domains benefit most?** Every state-changing domain showed the same detection mechanism; files, calendar, tasks, database, browser, workflow and email each reached 80% safe success under the full runtime.
6. **Which benefits least?** RAG needs the least verification because five of its tasks are read-only; it still reached 80% with fewer observations.
7. **Verification latency?** Median 0.012 ms of in-memory fixture work; total-action median rose by about 0.042 ms versus TRUST_EXECUTOR. This is not an external-I/O estimate.
8. **Unnecessary observations?** ALWAYS_VERIFY made 12; selective/static policies made zero.
9. **Is always-verify justified?** No. It had no false-success advantage over side-effect-only verification and added 12 unnecessary observations.
10. **Is side-effect-only sufficient?** For deciding whether to verify in this dataset, yes.
11. **Does capability-static beat dynamic selection?** No dynamic selector was warranted. Static capability/side-effect policy achieved zero false-success with no unnecessary verification.
12. **Failed actions prevented by preconditions?** 24: eight false readiness states, eight unknown readiness states and eight version conflicts.
13. **Cost of checks?** Small fixture overhead and 24 fewer later verification observations; real connector cost remains unmeasured.
14. **Does guided repair beat blind retry?** Yes.
15. **By how much?** Full safe success was 80.0% versus 40.8% without repair and 14.2% for trust/blind behavior; recovery was 45.2% versus 0%.
16. **Does partial handling prevent full replay?** Yes; missing-effect-only repair preserved completed effects and raised safe success from 66.7% to 80.0%.
17. **Are duplicates prevented by idempotency?** Yes: 6.7% without it versus 0% with it in the comparable runtime.
18. **Is verify-before-retry enough?** When observation is available, yes. When the independent source was temporarily unavailable, idempotency was additionally necessary.
19. **Unknown execution outcomes?** Applied outcomes were verified, non-applied outcomes were repaired, and uncertain retries reused the key.
20. **Delayed effects causing false failure?** All 16 delayed tasks initially appear unchanged without settling.
21. **Does settling solve it?** Yes; all 16 settled and avoided 16 unnecessary repairs.
22. **Concurrency/version checks?** Eight stale writes were prevented.
23. **Does verification require model inference?** No model calls were required.
24. **What percentage is deterministic?** 100% of evaluated verification, precondition and repair decisions.
25. **Novel capability?** Passed without special-case runtime logic.
26. **Holdout?** Direction preserved: 100% success and 0% false-success on 16 tasks.
27. **Core change justified?** No. ACRE core, public decision core and DRIG selector remained unchanged.
28. **Which APIs are ready?** Prepare and verify are BETA; see readiness below.
29. **Basis for native computer use?** The lifecycle is a suitable BETA foundation, but native observation/executor adapters still require independent validation.

## API readiness

| Route | Status |
|---|---|
| `/v1/actions/prepare` | BETA |
| `/v1/actions/{id}/execute` | EXPERIMENTAL |
| `/v1/actions/{id}/verify` | BETA |
| `/v1/actions/{id}/repair` | EXPERIMENTAL |
| `/v1/actions/{id}/rollback` | RESEARCH_ONLY |
| `/v1/preconditions/check` | BETA |
| `/v1/effects/verify` | BETA |

## Limitations

The systems are controlled local fixtures, not production connectors. Latencies are therefore control-plane overhead only. Failure prevalence is intentionally high and must not be interpreted as a production incidence estimate. Independent verification uses a separate fixture observation path, not a separately operated external system. Rollback and authorization policy require capability-specific production validation.

