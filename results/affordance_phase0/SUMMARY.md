# Affordance model, phase 0 (3 November 2026)

Harness: `benchmarks/affordance/run_phase0.py` (see its README). Raw results: `phase0_test.json`
(50 held-out apps, seeds 10000-10049) and `phase0_dev.json` (20 dev apps, seeds 0-19). One laptop,
Playwright Chromium, RTX 2000 Ada for the vision step. Wall time for the test run: 17 minutes.

## Results (50 test apps, 811 ground-truth capabilities, 505 of them writes)

| Metric | Result | 95% CI | Gate 0 |
|---|---|---|---|
| Capability recall | 811/811 | 99.5-100% | >= 70% |
| Capability precision | 811/811 | 99.5-100% | - |
| Argument-schema F1 | 1.00 | - | - |
| Side effect (read vs write) | 811/811 | 99.5-100% | - |
| Expected effects exactly right | 505/505 | 99.3-100% | - |
| Verification pairing (write -> read that confirms it) | 505/505 | 99.3-100% | - |
| Preconditions | 505/505 | 99.3-100% | - |
| Reversibility kind | 505/505 | 99.3-100% | - |
| Risk exact / underestimated | 811/811 / 0 | - | 0 underestimated |
| Verified executable rate (replay with fresh arguments) | 505/505 | 99.3-100% | >= 80% |
| False successes | 0 | - | 0 |
| Screen identity from EmbeddingGemma 2 screenshots (1-NN, same app) | 485/1358 = 35.7% | 33.2-38.3% | - |
| Same, random-neighbour baseline | 8.3% | - | - |

Exploration takes a median of 177 page loads and 10 s per app; 186 high-risk submissions were
counted as approval requests (all deletes, approved by the sandbox owner).

## What this does and does not show

- **It shows the pipeline closes:** crawl, sandbox experiments, induction, replay and the hidden-state
  check work end to end, and the verification signal never reported a success that did not happen.
- **It does not show the model handles real software.** Perception is a DOM oracle, and the generator
  and the inducer were written by the same author. The test split only rules out overfitting to
  specific apps. A 100% score on a self-made generator is a pipeline check, not a capability claim.
- **Vision is the open question.** Whole-page screenshot embeddings separate screen types 4x better than
  chance but are far from usable as a state identity: pages of one type differ in record values,
  pages of different types share a theme. Phase 1 needs layout-aware perception, not page embeddings.

## Fixed on the dev split before the test run

1. Preconditions picked a unique field (a name) when a button appeared on one record only. Now the
   predicting field with the fewest distinct values wins, and identifiers are excluded.
2. Preconditions could pick a field that coincided with the real one in the seed data (priority vs
   status). The explorer now also records which buttons appear after each experiment, which breaks
   such ties with evidence instead of a guess.
3. Risk was judged from the whole page, so a Delete link made every action on a detail page HIGH.
   Now it is judged from the action's own words and the text right before its form.
4. An all-digit URL slug was read as a record id. The generator now starts slugs with a letter;
   real apps with numeric path segments remain an open case for phase 1.

## Not done in phase 0

- No VLM baseline (no local VLM in this environment).
- Reversibility is inferred from induced effects and preconditions, not tested by executing the undo.
- No harder generator variants yet (multi-step wizards, role-dependent buttons, async saves, effects
  visible only on another screen).
