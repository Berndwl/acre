# ACRE Decision-Relevant Information Gain v0.3 — results

## Executive verdict

Central H-DRIG verdict: **SUPPORTED within the controlled synthetic benchmark**.

At identical 100% task success, frozen `LLM_PLUS_ACRE` averaged information cost `2.23`, versus `6.40` for maximum entropy, `7.52` for greedy confidence and `7.84` for cost-normalized generic information gain. It used `0.20` model calls and `84` proxy tokens per successful goal, versus approximately `1.07` calls and `450` tokens for `LLM_ONLY`.

This is not an unconditional ACRE victory. `LLM_ONLY` used lower observation cost (`1.61–1.94` by domain) than `LLM_PLUS_ACRE` (`2.23`). The strong semantic proxy therefore remained sufficient in every domain, while DRIG's measurable advantage was selective model invocation and robustness against irrelevant uncertainty—not the absolute lowest observation cost.

Domain classifications:

| Domain | Classification | Reason |
|---|---|---|
| Vision | `LLM_SUFFICIENT` | Direct semantic selection matched success at lower information cost, but required about 5.4× more model calls. |
| Causal | `LLM_SUFFICIENT` | Same outcome; DRIG avoided full-model recovery but did not beat LLM-only observation cost. |
| Debugging | `LLM_SUFFICIENT` | Targeted selection transferred, while direct LLM selection remained cheaper in observations. |
| Troubleshooting | `LLM_SUFFICIENT` | Frozen DRIG beat generic uncertainty baselines; LLM-only retained the lowest deployable observation cost. |
| LifeOps | `LLM_SUFFICIENT` | DRIG avoided unnecessary interruption and most model calls; LLM-only still acquired slightly cheaper evidence. |

Zero-tuning transfer verdict: **PARTIAL_TRANSFER**. The mechanism preserved success and its cost advantage over entropy/greedy in all held-out domains, but did not become the best overall deployable policy.

## Aggregate comparison

Across the five domains (1,000 episodes per condition):

| Condition | Success | Mean information cost | LLM calls/success |
|---|---:|---:|---:|
| Random | 1.000 | 5.425 | 0.000 |
| Greedy confidence | 1.000 | 7.520 | 0.000 |
| Maximum entropy | 1.000 | 6.400 | 0.000 |
| Cost-normalized generic IG | 1.000 | 7.840 | 0.000 |
| LLM only | 1.000 | 1.764 | 1.074 |
| ACRE without LLM | 1.000 | 3.630 | 0.000 |
| LLM + ACRE | 1.000 | 2.230 | 0.200 |
| Oracle | 1.000 | 1.030 | 0.000 |
| ACRE always investigates | 1.000 | 12.880 | 0.000 |

The stop-gathering ablation is decisive: normal DRIG had zero measured over-investigation, while `ACRE_ALWAYS_INVESTIGATE` over-investigated every episode and raised cost from `2.23` to `12.88` without improving success.

## Mandatory final questions

1. **Does DRIG outperform generic entropy reduction?** Yes. Success was equal and cost fell from `6.40` to `2.23`.
2. **Does it outperform greedy confidence?** Yes. Success was equal and cost fell from `7.52` to `2.23`; greedy frequently chose misleading high-confidence checks.
3. **Does it outperform an LLM selecting checks directly?** No on observation cost. `LLM_ONLY` cost `1.764` aggregate versus `2.23` for `LLM_PLUS_ACRE`.
4. **Does adding ACRE improve an LLM's information selection?** Partially. It did not lower observation cost, but cut model calls from `1.074` to `0.20` per success and proxy tokens from roughly `451` to `84`.
5. **Can ACRE perform useful information selection without an LLM?** Yes. `ACRE_NO_LLM` maintained 100% success at cost `3.63`, materially below all generic uncertainty heuristics.
6. **Where is the LLM actually necessary?** It was not necessary for task success because a global fallback test remained available. It was useful in the semantically ambiguous 20% of cases to avoid that expensive fallback.
7. **Can ACRE reduce LLM calls while preserving success?** Yes: approximately 81% fewer calls than `LLM_ONLY`, at identical success.
8. **Does ACRE ignore high-uncertainty irrelevant variables?** Yes. Their counterfactual branches produced the same decision, so decision impact was zero.
9. **Does it prefer cheap decision-sufficient observations over globally informative ones?** Yes. DRIG chose targeted checks; entropy selected the expensive global observation.
10. **Can it stop when the decision is already determined?** Yes. No-information-needed cases produced zero observations. The always-investigate ablation demonstrated the value of stopping.
11. **Does multi-step information seeking work?** Yes. All preregistered multi-step episodes completed the prerequisite/unlocked-check sequence successfully.
12. **Does TemporalApplicability matter?** Yes. Random and LLM-only policies selected stale evidence in sampled traces; DRIG assigned it zero resolution power and selected current evidence instead.
13. **Does the frozen selector transfer?** Partially. It retained success and beat generic uncertainty costs without tuning on all three held-out domains, but LLM-only remained cheaper in observations.
14. **Which domain broke the generic selector first?** None broke task success. Debugging exposed the largest LLM-only cost advantage over DRIG (`1.89` versus `2.23` in the representative final matrix).
15. **What was the first causal error?** For generic baselines it was usually selecting a high-information or high-confidence observation whose outcomes could not change the repair/action decision. For LLM-only temporal cases it was accepting stale evidence as current.
16. **Does a stronger LLM eliminate ACRE's advantage?** It eliminates the observation-cost advantage, but not DRIG's model-call advantage. This result concerns deterministic semantic proxies, not hosted frontier models.
17. **Can small-model + ACRE approach strong-model performance?** In this benchmark, yes: both preserved success and the same aggregate information cost. The scale task was too coarse to establish general model substitution, so the scale verdict remains `INCONCLUSIVE`.
18. **Is ACRE Pareto-optimal on success versus information cost?** No. Oracle dominates by design, and LLM-only achieves equal success at lower observation cost.
19. **Is ACRE Pareto-optimal on success versus model cost?** `LLM_PLUS_ACRE` is not: `ACRE_NO_LLM` and simple zero-model policies have zero model cost at equal success. DRIG is useful on the joint trade-off, not either single axis alone.
20. **Is a core architecture change justified?** No. All observed behavior is explained at the adapter/research-selector level; the eight core files remain byte-identical.

## Failure analysis and limits

The stored first causal errors identify selection decisions, not final symptoms. The dominant errors were `HIGH_INFO_LOW_DECISION_VALUE_SELECTED`, `IRRELEVANT_UNCERTAINTY_SELECTED`, and `TEMPORALLY_STALE_OBSERVATION_USED`.

The evidence is deliberately bounded. The five domains have distinct actions, sources, costs and semantics, but share a controlled binary decision-sufficiency grammar to enable matched comparisons. The LLM profiles are deterministic policy proxies. Consequently, the result supports the mechanism under controlled partial observability; it does not yet establish external validity for live cameras, repositories, devices, calendars or hosted language models.

## Final artifacts

- `vision/20261005-224031`
- `causal/20261005-224034`
- `debugging/20261005-224036`
- `troubleshooting/20261005-224039`
- `lifeops/20261005-224041`
- `transfer/20261005-224043`
- `llm_ablation/20261005-224044`
- `scale_ablation/20261005-224045`

Each run includes configuration, seeds, environment/model/selector manifests, metrics, failures, first causal errors, per-episode traces, plots and a summary.
