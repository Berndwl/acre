# ACRE-DRIG v0.4 — final results

## Verdicts

- H-REAL-DRIG: **SUPPORTED within this controlled real-model benchmark**.
- Model scale: **ACRE_HELPS_ALL_TIERS**.
- 12B + ACRE versus 27B-only: **SMALL_PLUS_ACRE_COMPETITIVE**.
- Routing: **EPISTEMIC_ROUTING_SUPPORTED**.
- Held-out transfer: **SUPPORTED**, without selector or prompt retuning.
- Core change: **not justified**.

These verdicts use actual local neural inference. Deterministic semantic proxies are retained only as v0.3 regression evidence.

## Central result

ACRE reduced real model calls by `89.8%` for the 12B tier (`1.96 → 0.20`) and `87.0%` for the 27B tier (`1.54 → 0.20`). Token use fell `92.6%` and `89.8%`, respectively. End-to-end latency fell `59.7%` for 12B and `68.2%` for 27B. Success increased from `90% → 100%` for 12B and `58% → 100%` for 27B.

The cost mechanism differs by tier. With 12B, ACRE also lowered mean observation cost (`2.616 → 2.254`). With 27B it increased observation cost (`0.696 → 2.510`) because malformed or premature model decisions were replaced by verified external checks. Thus the large-tier result is explicitly a reasoning-versus-reality trade-off.

Prompt A versus rephrased Prompt B retained the main result: 12B model-only success changed from `0.90` to `0.86`, while 12B+ACRE remained `1.00`, with calls unchanged at `0.20`. A temperature-0.4 subset also preserved the direction. This is a modest robustness check, not exhaustive prompt optimization.

No benchmark-contradicted factual environment claim was emitted in the structured `environment_claim` field. Therefore hallucination incidence was measured as zero, but the experiment cannot claim an empirical reduction in hallucination promotion. The non-promotion boundary was exercised structurally; no model assertion was granted `VERIFIED_CURRENT_RESULT` provenance.

## Mandatory final questions

1. **Does the v0.3 DRIG advantage survive with real LLMs?** Yes, and it is stronger on success, calls, tokens and latency in this controlled matrix.
2. **Does ACRE reduce real model calls?** Yes, for both evaluated tiers.
3. **By what percentage?** `89.8%` for 12B and `87.0%` for 27B.
4. **Does it reduce real token usage?** Yes: `92.6%` for 12B and `89.8%` for 27B.
5. **Does it reduce latency?** Yes: end-to-end mean latency fell `59.7%` and `68.2%` respectively. ACRE's own measured controller overhead was retained separately and was small relative to inference/tool latency.
6. **Does ACRE increase external observation cost?** Not for 12B overall (`2.616 → 2.254`); yes for 27B (`0.696 → 2.510`).
7. **What is the actual trade-off?** ACRE replaces repeated or unreliable semantic selection with verified tool observations. For the large tier this costs more external observation but materially improves success and reduces inference.
8. **Does 12B + ACRE outperform 12B alone?** Yes: 100% versus 90% success, with fewer calls, tokens, observations and lower latency.
9. **Can 12B + ACRE match 27B alone?** It exceeds it here: 100% versus 58% success and substantially lower latency. This is benchmark-specific, not a general intelligence claim.
10. **Can medium + ACRE match large alone?** `INCONCLUSIVE`; no distinct medium model was configured, and no run was fabricated.
11. **Does 27B + ACRE still improve efficiency?** Yes on success, calls, tokens and latency; it spends more on external observations.
12. **At what scale does ACRE stop adding value?** No stopping point was observed across 12B and 27B. A third tier is required to estimate one.
13. **Can ACRE avoid a model when the world already contains enough information?** Yes. Its stopping accuracy was 1.00 and no-model cases caused no model call.
14. **Can it detect when reasoning cannot replace a missing observation?** Yes in the controlled external-state cases; it chose tool/observation paths rather than escalation.
15. **Can it detect when semantic reasoning is necessary?** Yes. It invoked a model on the semantically ambiguous 20% subset and otherwise remained on structured paths.
16. **Does it block real hallucinations from verified state?** No contradicted factual claims occurred, so reduction cannot be established. Zero claims were promoted; the architectural boundary held.
17. **How often did it unnecessarily escalate to a larger model?** The ACRE router never selected the 27B tier in this benchmark; measured large-model over-escalation was 0/50. This may reflect benchmark simplicity.
18. **How often did it fail to escalate?** 0/50 ACRE-routed goals failed. The self-router produced eight routing failures.
19. **Does epistemic routing outperform static routing?** Yes: 100% versus 82% success, with `0.20` versus `1.84` calls.
20. **Does it outperform LLM self-routing?** Yes: 100% versus 84%, with fewer calls, tokens and latency.
21. **Which system is Pareto-optimal for success versus tokens?** Among real-model systems, 27B+ACRE has 100% success with the fewest tokens (`52.5`). Zero-model baselines use no tokens and remain important separate Pareto points.
22. **Which is Pareto-optimal for success versus latency?** 12B+ACRE among real-model controllers (`2.49 s`, 100%). Evaluator oracle/non-model cases are separate lower bounds.
23. **Which is Pareto-optimal for success versus normalized cost?** At common nonnegative call weights, 12B+ACRE is the strongest deployable real-model point overall; exact membership changes with observation/model weights and is preserved in the sensitivity curves.
24. **At what relative call cost does ACRE become cheaper?** For 12B, thresholds range from non-positive to `0.353`. For 27B they range from `0.432` to `2.408`.
25. **Does break-even differ by domain?** Yes. Vision breaks even earliest for 27B (`0.432`); causal latest (`2.408`).
26. **Does the frozen selector transfer to held-out domains?** Yes. Debugging, troubleshooting and LifeOps all reached 100% with both +ACRE tiers without selector changes.
27. **Which domain depends most on real semantic capability?** None requires a model for eventual success because a verified global fallback exists. Debugging exposed the strongest real-model compatibility dependence: 12B-only reached 70% and 27B-only 30%.
28. **Which domain requires almost no LLM?** All domains have 80% structured/no-model cases by construction; LifeOps passive checks exemplify this. No domain-specific selector exception was used.
29. **Does a strong LLM eliminate the architectural need for ACRE?** No in this experiment. The 27B-only tier was less reliable and far slower; +ACRE restored success. Interface compatibility contributes to this result.
30. **Is a core modification justified?** No. Failures are attributable to model output, routing or adapters; the eight core files remain byte-identical.

## Claim boundary

This milestone validates two real local quantized models, not all LLMs. The larger model's poor structured-output compatibility materially affects its result. No medium or remote tier was available. The five domains preserve the v0.3 controlled decision grammar. External validity for live repositories, cameras, devices and user preferences remains future work.

## Final artifacts

- `small/20261005-234040` — primary Gemma 12B
- `large/20261006-003229` — primary Qwen 27B
- `routing/20261006-003859`
- `cost_sensitivity/20261006-003913`
- `prompt_robustness/20261006-004412`
- `held_out_transfer/20261006-004414`
- `model_readiness/20261006-004412`
- `medium/20261006-004412` — blocked, no distinct model
- `remote_optional/20261006-004412` — blocked, no configured provider

