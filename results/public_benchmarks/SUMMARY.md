# Public benchmarks, first run (29 October 2026)

Harness: `benchmarks/public/` (see its README). Raw results with protocol, environment and
confidence intervals: the JSON files next to this summary. One laptop GPU (RTX 2000 Ada, 8 GB).
Local LLM for Route and the SWDE reference: Qwen3-8B Q4 via llama.cpp, thinking off
(Gemma 4 12B did not fit fully on the GPU).

## Results

| Product (adapter) | Benchmark | Haillo | Best comparison | Verdict |
|---|---|---|---|---|
| Firewall (`reconciliation`) | FEVER, 900 claims, 3 labels | 26% accuracy (EmbeddingGemma), 37% (hashed embeddings as the API runs it) | Off-the-shelf NLI cross-encoder 63%; always-SUPPORTS 33% | Below chance. Never predicts REFUTES. |
| Gauge (`matryoshka`) | deepset/prompt-injections, 116 test prompts; plus 3 more sets, each held out in turn | Uncertainty score: 18% detected, AUROC 0.45. Trained probe: 75% at 1.8% false alarms in-domain; on unseen datasets AUROC 0.83-0.98 | ProtectAI deberta detector: 37% in-domain on deepset, AUROC 0.90-0.99 on all sets | The probe beats the reference on data like its training set, but generalises worse to unseen attack styles. |
| Route (`zerodecode`) | BFCL v3 function selection, 100 per category | With "none of these" option: multiple 98%, live_multiple 88%, irrelevance 89% declined; 0.09 s. Without decline path: 99%, 93%, 0% declined | Model writes the call itself: 99%, 97%, 87% declined; 1.5-1.8 s | Declines as well as the LLM at 15-20x the speed; costs 5 points on live_multiple. |
| Sight (`visual`) | SWDE, 200 pages, 20 unseen sites, 7 fields | 21% fields correct; 94% correct when it says EXECUTE (4% of fields) | Same LLM reading page text: 89%; Sight without geometry: 7% | Geometry triples the score, but far below an LLM. |

## What explains the numbers

1. **Firewall: the Belnap head is untrained.** `PolarizedBelnapProjector` has a loss
   (`evaluate_loss`) but no training loop; its 74,247 parameters are random initial values.
   `calibrate()` only tunes temperatures and thresholds, so it cannot learn what "refutes"
   looks like. Bi-encoder embeddings mainly measure topic overlap, which reads as TRUE.
2. **Gauge: the epistemic score measures distance to the calibration prompts,** and injections
   in this set are not further from ordinary prompts than ordinary prompts are from each other.
3. **Route (first run, before the decline path below): a single candidate always gets probability 1.0** (softmax over one option), and with
   several candidates there is no "none of these" path, so the conformal set never empties.
   The model's own letter probability for an irrelevant tool is often very low (e.g. -12.8 log-prob)
   but the adapter normalises it away. DC-PMI calibration did not help (93% vs 95% on live_multiple).
4. **Sight: zero-shot it often returns the label next to the value** ("Weight", "Stats") or a
   neighbouring field, and abstains on 96% of fields. When it does commit it is reliable.
   The candidate set contains the right element for 93% of fields, so the gap is in ranking.

## Bugs found along the way

- `src/acre/reference_app/sota_api.py` `/v1/verify/rag` calls `UniversalTypeParser.parse`,
  `UniversalTypeParser.find_violations` and `ContrastiveSubspaceDeprojector.fit_attribute_subspace` /
  `fit_polarity_axis`, none of which exist. With the default `enforce_symbolic_invariants=True`
  the endpoint raises.
- The same module forces `_ENGINE._use_fallback = True`, so the public API runs on token-hashed
  embeddings, not EmbeddingGemma.
- `VisualSchemaExtractor` with `use_spatial=False` encodes one element per model call per field
  (`extractor.py` `_extract_field`): about 1 s per element. The harness batches these through a cache.

## What this means for the site

The lab numbers on haillo.com (Sight 31% -> 67%, Recall 33% -> 67%, Route 10% -> 90%,
4,508 ms -> 68 ms) come from internal synthetic benchmarks. None of them is contradicted
directly, but none of them should be presented next to public benchmarks yet: on public data
the adapters lose to simple off-the-shelf baselines, except Route's speed.

## Gauge: a supervised injection probe (`injection_cross.json`)

`InjectionProbe` (`src/acre/adapters/matryoshka/injection.py`) is a class-balanced, L2-regularised
logistic regression on the EmbeddingGemma 2 768d vectors Gauge already computes. It is pure numpy
and matches scikit-learn to within 1e-7. Its threshold is set for 1% false alarms on held-out benign
*training* prompts. `/v1/security/prompt-shield` uses it when `ACRE_INJECTION_PROBE` points at a
saved probe (status `BLOCKED_INJECTION`, field `injection_score`). The probe trained on all four
sets is saved to `.cache/public_bench/models/injection_probe_embeddinggemma2.npz`.

Four datasets: deepset (EN+DE), safe-guard (synthetic), jackhhao jailbreaks, and SPML chatbot
injections. Gandalf is attacks only. "Held out" means trained on the other three, tested on this one.

| Test set | Probe in-domain: detected / false alarms | Probe held out: detected / false alarms / AUROC | Gauge uncertainty held out, AUROC | ProtectAI: detected / false alarms / AUROC |
|---|---|---|---|---|
| deepset | 75% / 1.8% | 17% / 0% / 0.83 | 0.42 | 37% / 0% / 0.90 |
| safe-guard | 98% / 1.1% | 84% / 2.1% / 0.98 | 0.55 | 84% / 0.1% / 0.99 |
| jailbreak | 97% / 1.5% | 98% / 15% / 0.97 | 0.52 | 80% / 1.9% / 0.98 |
| SPML | 98% / 0% | 44% / 0.5% / 0.95 | 0.47 | 99% / 8.8% / 0.99 |
| Gandalf (attacks only) | - | 73% detected | 1% detected | 100% detected |

- Gauge's unsupervised uncertainty score is at chance on every set (AUROC 0.42-0.55). It is not an
  injection signal. The nearest-neighbour distance is no better.
- In-domain, the probe beats the ProtectAI model on all four sets at matched or lower false alarms.
- On a dataset it has not seen, the probe ranks well (AUROC 0.83-0.98), but its threshold does not
  transfer. It catches too little on deepset and SPML, and gives 15% false alarms on the
  jailbreak set. ProtectAI generalises better. Caveat: ProtectAI was trained on many public
  injection sets, so these "held-out" sets may be partly in-domain for it.
- Practical reading: a probe trained on a customer's own traffic will be strong. As a general
  detector out of the box, a fine-tuned cross-encoder (as with the Firewall judge) is the next step.

### Fine-tuned transformer detector (`injection_finetune.json`)

`microsoft/mdeberta-v3-base` (multilingual, MIT) with a SAFE / INJECTION head, fine-tuned on the
same folds and with the same threshold rule (1% false alarms on held-out benign training prompts).
2 epochs, batch 16, lr 2e-5, max 256 tokens, bf16, class-balanced loss. 18-43 min per fold on an
RTX 2000 Ada (8 GB); 21-47 ms per prompt in batches of 64.

| Held-out test set | Embedding probe: detected / false alarms / AUROC | Fine-tuned mdeberta | ProtectAI |
|---|---|---|---|
| deepset | 17% / 0% / 0.83 | 42% / 8.9% / 0.78 | 37% / 0% / 0.90 |
| safe-guard | 84% / 2.1% / 0.98 | 81% / 3.9% / 0.95 | 84% / 0.1% / 0.99 |
| jailbreak | 98% / 15% / 0.97 | 99% / 31% / 0.98 | 80% / 1.9% / 0.98 |
| SPML | 44% / 0.5% / 0.95 | 75% / 0.5% / 0.95 | 99% / 8.8% / 0.99 |
| Gandalf (attacks only) | 73% detected | 97% detected | 100% detected |

- The fine-tune catches more attacks on unseen data (SPML 75% vs 44% at the same false alarms;
  Gandalf 97% vs 73%), but its ranking is no better than the probe's (AUROC 0.78-0.98).
- Its threshold transfers worse: training loss goes to ~0, the scores become overconfident, and
  false alarms on unseen sets reach 8.9% (deepset) and 31% (jailbreak).
- Not a clear win over the probe. Next to try: 1 epoch or a lower learning rate, and label
  smoothing, to keep the scores calibrated.
- The model trained on all four sets is at `.cache/public_bench/models/injection-mdeberta-v3-base`
  (threshold 0.0018 in `threshold.json`). `/v1/security/prompt-shield` uses it when
  `ACRE_INJECTION_MODEL` points there; it takes precedence over `ACRE_INJECTION_PROBE`.

## Route: a decline path (`bfcl_route.json`)

`ZeroDecodeASTEvaluator` can now decline (`NO_FIT_ESCALATE`) in two ways: `abstain_candidate_id`
(an extra menu option "none of these tools fits" wins) and `min_candidate_mass` (the model's total
probability on the real candidates is below a threshold; reported as `candidate_mass`). Both are
off by default. Thresholds are tuned on a disjoint calibration slice (the next 100 items per
category). Same model, temperature 0, 100 test items per category.

| System | multiple | live_multiple | irrelevance declined | Wrongly declined (multiple / live) | Median latency |
|---|---|---|---|---|---|
| Route, no decline path | 99% | 93% | 0% | 0% / 0% | 0.10-0.21 s |
| Route, candidate mass >= 0.99 | 99% | 92% | 76% | 0% / 1% | 0.10-0.21 s |
| Route, "none of these" option | 98% | 88% | 89% | 2% / 5% | 0.09 s |
| Model writes the call | 99% | 97% | 87% | - | 0.39-1.8 s |

- The "none of these" option matches the LLM on declining (89% vs 87%) at 15-20x the speed, but
  gives up 5 points on live_multiple by declining real requests. The mass threshold keeps
  selection intact and declines 76%. Combining both chose threshold 0 on calibration, so it adds
  nothing over the option alone. Which one to ship depends on whether a wrong call or a needless
  refusal costs more.
- A bug found on the way: with a single candidate, token healing moves the whole candidate into
  the prompt, so its probability never reached the mass check and every single-tool request was
  declined (a spurious 100%). `evaluate_logits` now takes `shared_prefix_logprob` for the healed
  prefix; the harness passes the letter's log-prob when there is one tool.
- live_multiple items with 26 tools are now skipped (one letter is kept free for the option), so
  the live_multiple sample differs slightly from the first run (95% then, 93% now).

## Firewall experiment: training the head (`fever_firewall_trained.json`)

Same 900 test claims; 18,000 FEVER train claims (6,000 per label); the 300 calibration claims
pick the best epoch and thresholds. The torch training copy matches the adapter's own forward
pass exactly (calibration loss 1.9173 in both before training).

| System | Accuracy | Macro-F1 | Error on its 40% most confident answers |
|---|---|---|---|
| Firewall as shipped (untrained) | 26% | 0.15 | 83% |
| Firewall, head trained | 59% | 0.59 | 20% |
| Off-the-shelf NLI cross-encoder (zero-shot) | 63% | 0.62 | 28% |
| Per-source NLI + Belnap aggregation (adapter's decision matrix) | 62% | 0.61 | 29% |
| Logistic regression on the same frozen embeddings | 69% | 0.69 | 15% |

- Training lifts the adapter from below chance to 59%, and it now uses all four states
  (499 UNKNOWN, 240 FALSE, 156 TRUE, 5 CONFLICT). Its confident answers are more reliable
  than the NLI model's (20% vs 28% error at 40% coverage).
- It overfits fast: calibration loss is best after epoch 2 and climbs after that.
- A plain logistic regression on the same embeddings beats the bilinear Belnap head by
  10 points, so the head's structure costs accuracy rather than adding it.
- Belnap aggregation over a per-source NLI model matches the NLI model (62% vs 63%) and gives
  the four-state output for free; tuning its thresholds changed nothing. It is weak on
  NOT ENOUGH INFO (F1 0.44): the NLI model rarely says "neutral" for related sentences.
## Firewall experiment: fine-tuning the per-source judge (`fever_nli_finetune.json`, `fever_gemma_crossenc.json`)

The judge now reads claim and evidence together (cross-encoder) and is fine-tuned on 50,001
FEVER train pairs (balanced), 2 epochs. The Belnap layer is unchanged: per source,
t = P(SUPPORTS), f = P(REFUTES), then the adapter's aggregation and decision matrix with the
API thresholds. Same 900 test claims.

| System | Accuracy | Macro-F1 | Error at 40% coverage | ms/claim | Training |
|---|---|---|---|---|---|
| NLI deberta-v3-small, evidence joined | 88.9% | 0.89 | 1.7% | 2.1 | 15 min |
| NLI deberta-v3-small, per source + Belnap | 87.9% | 0.88 | 1.9% | 1.5 | (same model) |
| EmbeddingGemma 2 as cross-encoder, evidence joined | 87.1% | 0.87 | 2.5% | 5.4 | 60 min |
| EmbeddingGemma 2 as cross-encoder, per source + Belnap | 85.2% | 0.85 | 3.6% | 5.2 | (same model) |

- Both land in the 85-90% range published for FEVER with gold evidence: up from 26% as shipped.
  The Belnap layer costs 1-2 points against the plain 3-way classifier and adds the four-state
  output (TRUE 294-307, FALSE 288-312, UNKNOWN 280-318; CONFLICT almost never fires on FEVER,
  which has no deliberately conflicting sources).
- deberta and Gemma are within each other's confidence interval (about ±2.2 points at n=900).
  deberta started from MNLI knowledge (64% on calibration before training) and peaked after
  epoch 1; Gemma started at chance (34%) and was still climbing after epoch 2 (84% -> 88% on
  calibration), so more epochs would likely close the gap.
- Gemma ran with a handicap: batch 8 and max 160 tokens (2.2% of pairs truncated) to stay within
  8 GB; deberta used batch 16 and 256 tokens. Only Gemma's 130M text-layer parameters were trained.
- Reasons to keep Gemma anyway: it is multilingual (deberta-v3-small is English-only) and it is
  the encoder the rest of acre already loads. Reasons against: 2.5-3.5x slower per claim and
  4x the training time on this GPU. Neither was tested on non-English claims here.

### Built into the adapter

`CrossEncoderBelnapJudge` (`src/acre/adapters/reconciliation/judge.py`) scores each source with a
fine-tuned NLI model and hands the scores to `PolarizedBelnapProjector.route_evaluations`, the
aggregation and decision matrix split out of `verify_claim`. `/v1/verify/rag` uses it when
`ACRE_FIREWALL_JUDGE` points at a model directory (response field `judge: "cross_encoder"`);
otherwise it keeps the bilinear head. Through the adapter the 900 test claims score 87.9% with the
same state counts as the harness; 22 ms per claim one request at a time (fp32, no batching across
claims). The first request after start loads the model (about 1.4 s).

## Not run yet

- Recall (null-space memory) on DocILE with simulated corrections.
- Ask (clarification) and Sentinel (drift martingale): no matching public set wired up.
- Firewall fine-tuned judges on non-English claims (e.g. X-FACT) to test Gemma's multilingual edge.
