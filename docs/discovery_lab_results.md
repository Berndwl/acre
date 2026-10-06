# ACRE Discovery & Perception Lab v0.1 — Results

## Run set

The final controlled run set was executed on 5 October 2026. Candidate regimes remained unlabeled and `UNKNOWN`; evaluator labels were used only after clustering. The ACRE core was not changed by this track.

| Playground | Evidence | Hypothesis verdict | Disposition |
|---|---|---|---|
| Unsupervised | 5 seeds × 3 methods × 2 representations | `SUPPORTED` in the controlled trace task | `HARDEN` |
| Vision reliability | pretrained MobileNet V3 Small, 6 contexts | `NOT_SUPPORTED` | `HARDEN` |
| CS2 offline | parser ready, no local demo | `INCONCLUSIVE` | `CONTINUE` |
| Active perception | 5 seeds × 4 policies | `PARTIALLY_SUPPORTED` | `HARDEN` |
| RL Teacher v2 | 10 seeds × R0–R4, 10k steps/seed | `INVALID_EXPERIMENT` | `HARDEN` |
| Learned world model | 4,000 real transitions, W0–W3 | `PARTIALLY_SUPPORTED` | `HARDEN` |
| Frozen transfer | controlled ACRE-style + real CartPole traces; CS2 missing | `INCONCLUSIVE` / `PARTIAL_TRANSFER` | `CONTINUE` |

## Findings

Structured discovery reduced environment-authoritative investigations from 16.6 without discovery to 10.0 for K-Means, 8.6 for agglomerative clustering, and 8.2 for HDBSCAN. HDBSCAN was most decision-useful and had outlier F1 0.978; K-Means had the strongest evaluator alignment (ARI 0.817). The frozen projection was a severe representation failure: its best condition required 81.4 investigations.

The pretrained classifier did not recognize the generated mug-like drawing even when clean. Fixed thresholding and ACRE contextual trust both prevented false promotions, but ACRE requested all six re-observations while thresholding requested none. This is `NOT_SUPPORTED`, and corruption-specific failure cannot be inferred because the clean case already failed.

ACRE VOI reduced active-perception observations from 2.6 random to 2.0, but merely tied greedy confidence at 2.0 observations, 2.1 cost, and 100% accuracy. The benchmark is too easy to distinguish them.

No RL condition reached the fixed IID/OOD target in any of ten seeds. The sample-efficiency hypothesis is therefore `INVALID_EXPERIMENT`, not a negative ranking of teachers. Baseline viability must be established before another teacher comparison.

The learned MLP's MSE rose from 0.00155 normally to 0.02213 after shift. Contextual trust detected the shift and prevented invalid imagined plans, while always-trust produced 446. However, W3 used 4,150 real interactions versus W0's 4,000, so reduced real interaction is not supported.

## Mandatory final questions

1. **Meaningful hidden regimes?** `SUPPORTED` only in the controlled structured traces. Strong alignment and decision utility were observed; external trace evidence is pending.
2. **Most useful method?** HDBSCAN on structured features for decision cost (8.2 investigations). K-Means had better semantic alignment (ARI 0.817).
3. **Causal or correlational?** Correlational candidates only. Causal status came only from follow-up environment checks.
4. **Fewer experiments/failures?** Yes in the controlled structured task: 16.6 to 8.2 investigations. The learned projection made performance much worse.
5. **Contextual vision trust beat thresholding?** `NOT_SUPPORTED`. Both had zero false promotions; ACRE requested six extra observations.
6. **Visual failure conditions?** Every generated context, including clean. Consequently no corruption-specific conclusion is valid.
7. **Selective additional perception?** No. ACRE requested re-observation in all six contexts.
8. **Fewer active observations?** Against random, yes (2.0 vs 2.6); against greedy confidence, no (tie at 2.0).
9. **ACRE teacher beat standard RL?** `INVALID_EXPERIMENT`; neither reached the fixed target.
10. **ACRE teacher beat LLM teacher?** `INVALID_EXPERIMENT`.
11. **Combined teacher beat both?** `INVALID_EXPERIMENT`.
12. **Learned model reduced real interactions?** No: contextual trust used 4,150 versus 4,000 for W0.
13. **Detected model unreliability after shift?** `PARTIALLY_SUPPORTED`; MSE increased about 14× and W3 flagged the shift.
14. **Generic discovery transfer?** `PARTIAL_TRANSFER`: K-Means reached ARI 0.212 on real CartPole traces, but CS2 is missing and the ACRE source is controlled rather than raw historical step traces.
15. **Detectable CS2 regime change?** `INCONCLUSIVE`; no real demo was supplied and no score was fabricated.
16. **Architecture change justified?** None. Failures concern representation, benchmark difficulty, calibration, and baseline viability.
17. **Already solved by standard methods?** The active-perception scene was solved equally by greedy confidence; vision thresholding matched contextual trust with fewer observations.

## Artifact pointers

- Unsupervised: `results/discovery_lab/unsupervised/20261005-193633/`
- Perception: `results/discovery_lab/perception/20261005-193636/`
- Active perception: `results/discovery_lab/active_perception/20261005-193636/`
- World model: `results/discovery_lab/world_model/20261005-193638/`
- RL teacher: `results/discovery_lab/rl_teacher/20261005-193937/`
- Transfer: `results/discovery_lab/transfer/20261005-194013/`

CS2 remains `BLOCKED_MISSING_DEMO_DATA`. Its parser records source path, hash, map/date/match placeholders, and round range without redistributing the input.
