# ACRE Latent Discovery & Information Gain v0.2 — Results

## Executive verdict

The broad proposition that harder learned structure upstream of ACRE reduces downstream burden is **not supported** in this milestone. The strongest positive result is narrower: goal-relevant value-of-information beats confidence and generic entropy on deliberately anti-greedy tasks. Simple methods remain preferable in several downstream tracks.

| Track | Hypothesis verdict | Disposition |
|---|---|---|
| Hard latent discovery | `NOT_SUPPORTED` | `PARK` |
| Anti-greedy information gain | `SUPPORTED` | `HARDEN` |
| Valid RL Teacher v2 | `PARTIALLY_SUPPORTED` | `EXTERNALIZE` |
| World-model interaction economics | `NOT_SUPPORTED` | `PARK` |
| Discovery → information seeking | `SUPPORTED` | `HARDEN` |
| Discovery → RL teacher | `NOT_SUPPORTED` | `PARK` |
| Discovery → world-model trust | `NOT_SUPPORTED` | `PARK` |
| Three-family transfer | `PARTIALLY_SUPPORTED` / `PARTIAL_TRANSFER` | `HARDEN` |
| CS2 offline | `INCONCLUSIVE` | `CONTINUE` |

No canonical ACRE core change is justified.

## H1 — latent discovery

The original 16.6→8.2 controlled result did not survive the harder benchmark. The best task-successful condition was K-Means over a small autoencoder representation: task success 0.80, but 15 verification investigations versus 8 without discovery. Mean investigation reduction was therefore −3, not a saving. ARI was 0.038, recurrence recognition 0.06, and outlier precision 0.

HDBSCAN returned all noise in raw and PCA representations and reached only 0.20 task success in the learned representation. Agglomerative structure reduced investigation utility by 2.8 relative to flat K-Means. Across all conditions, ARI and investigation reduction correlated at −0.303: better label alignment did not imply better decisions.

The best condition had an 82.2% decision-irrelevant cluster rate, or about 7.4 of nine clusters. Discovery-only made 7.4 false promotions and achieved 0.55 task success. ACRE verification removed false promotions and restored 0.80 success, but required 15 investigations. Verification improved epistemic safety, not efficiency.

Verdict: `NOT_SUPPORTED`; `PARK` until a representation with held-out decision utility exists.

## H2 — information seeking

All policies reached 100% identification, so cost—not accuracy—separated them:

| Condition | Mean cost | Observations | Incorrect early commitments |
|---|---:|---:|---:|
| Random | 4.953 | 2.39 | 46 |
| Greedy confidence | 6.000 | 2.00 | 100 |
| Greedy full-latent entropy | 2.832 | 2.61 | 100 |
| LLM selection | 4.700 | 1.70 | 0 |
| ACRE VOI | 1.832 | 1.61 | 0 |
| Evaluator oracle | 1.832 | 1.61 | 0 |

ACRE matched the oracle because it valued information about the goal and ignored a high-confidence, high-entropy nuisance identity. The result includes multi-step decisions and explicit costs.

Verdict: `SUPPORTED`; `HARDEN` on learned/noisy estimators rather than evaluator-known partitions.

## H3 — experience efficiency

### RL Teacher v2

The initial DQN pilot remained invalid after 30k steps, justifying a mature PPO baseline. A separate five-seed PPO pilot preregistered `T_MODERATE=330` and `T_STRONG=450` under hash `92ed19f…` before fresh seeds 1001–1010 ran.

The comparison was valid: every standard PPO seed reached both targets. Shift AUC was 348.5 for standard RL, 359.8 random curriculum, 372.3 LLM teacher, 367.3 ACRE teacher, and 374.7 combined. Confidence intervals overlapped. ACRE did not beat the LLM teacher; combined did not materially separate from LLM.

Verdict: `PARTIALLY_SUPPORTED`: teacher guidance helps, but `ACRE_SPECIFIC_ADVANTAGE_NOT_SUPPORTED`. `EXTERNALIZE` to a richer standard environment.

### Learned world model

W0 real-only achieved 100% success with 200 real steps. Every model-using condition terminated early (0% success, 38.2 mean real steps). Their lower nominal cost is invalid because the goal was not maintained. The first causal error was delegating closed-loop action selection before demonstrating that finite-data one-step predictions preserve the goal.

Verdict: `NOT_SUPPORTED`; classifications `WORLD_MODEL_TOO_INACCURATE` and `REAL_INTERACTION_NOT_REDUCED`. `PARK` for this task.

## Cross-workstream ablations

- Discovery→information: E3 cost 1.964 versus E0 4.000, E1 2.964, and E2 6.000; `SUPPORTED`.
- Discovery→teacher: F4 shift AUC 359.8, below F3 cluster-only 369.2 and F2 ACRE-without-discovery 367.3; `NOT_SUPPORTED`.
- Discovery→world trust: global threshold had 27 false trusts, manual contexts 0, unsupervised and unsupervised+ACRE 107; `NOT_SUPPORTED`.
- Transfer: one frozen pipeline found useful decision regimes in RL (utility 0.113) and perception errors (0.115), but not hard ACRE traces (0.064); `PARTIAL_TRANSFER`.

## Final questions

1. **Does 16.6→8.2 survive?** No—`NOT_SUPPORTED`. Best successful discovery required 15 investigations versus 8 without discovery.
2. **Does HDBSCAN still outperform?** No. It was mostly all-noise and never the best task-successful method.
3. **Does hierarchy help?** No. Agglomerative structure reduced investigation utility by 2.8 versus flat K-Means.
4. **Are high-quality clusters decision-useful?** Not reliably. ARI/utility correlation was −0.303.
5. **How many statistically real but useless clusters?** About 7.4 of nine in the best task-successful condition (82.2%).
6. **Does ACRE verification add value beyond clustering?** Yes for false-promotion control and success restoration; no for investigation efficiency.
7. **Does ACRE beat greedy confidence?** Yes: cost 1.832 versus 6.000 at equal accuracy.
8. **Does ACRE beat entropy?** Yes: 1.832 versus 2.832.
9. **Does information seeking improve task success?** All methods already had 100% success; it reduced cost and early commitments rather than final accuracy.
10. **Is RL Teacher redesigned valid?** Yes. PPO baseline reachability, preregistration, ten fresh seeds, AUC, IID, shift, and limited-budget results are present.
11. **Does teacher guidance improve standard RL?** `PARTIALLY_SUPPORTED`; guided shift AUC was higher, with overlapping confidence intervals.
12. **Does ACRE beat LLM teacher?** No: 367.3 versus 372.3 shift AUC.
13. **Does latent discovery improve teaching?** No: F4 359.8 versus cluster-only 369.2 and ACRE-without-discovery 367.3.
14. **Does the world model reduce real interactions?** No successful model-using episode existed; nominal early termination is not a saving.
15. **Does contextual trust improve total cost?** No valid success-preserving cost improvement.
16. **Do unsupervised regimes improve model reliability estimation?** No; false trusts rose to 107 versus 27 global and 0 manual-context.
17. **Does one pipeline transfer across all three families?** `PARTIAL_TRANSFER`: useful in RL and perception, not hard ACRE traces.
18. **Strongest evidence for learned structure upstream?** The partial frozen-pipeline utility on RL and perception. It is not strong enough for the broad claim.
19. **Strongest evidence for simple heuristics?** Manual world-model contexts beat discovered contexts, and the LLM curriculum beat ACRE teaching.
20. **Any core change justified?** No. Failures are representation, estimator, task/model fit, and curriculum-selection issues in adapters or benchmarks.

## Final artifact set

- `latent_discovery/20261005-220316`
- `information_gain/20261005-215943`
- `rl_teacher/20261005-220323`
- `world_model/20261005-220343`
- `discovery_teacher/20261005-220330`
- `discovery_world_model/20261005-220013`
- `transfer/20261005-220032`
- `cs2/20261005-220039`

Each contains manifests, metrics, traces, failure and first-causal-error tables, plots, and a summary. CS2 remains `BLOCKED_MISSING_DEMO_DATA`; no score was fabricated.
