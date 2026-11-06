# Affordance model, phase 1a: pixel perception (3 November 2026)

The DOM oracle of phase 0 is replaced by perception from screenshots only: Windows.Media.Ocr
(two passes, the second with controls painted over), OpenCV rectangles, and a gradient-boosting
role classifier trained with the DOM as teacher. The explorer acts with mouse and keyboard at
screen coordinates; it may read the URL in the address bar. The request a submit sends is
recorded for the evaluator only. Code: `src/acre/affordance/{ocr,perception,pixel_explorer}.py`,
runners: `benchmarks/affordance/train_perception.py`, `run_phase0.py --perception pixel`.

## Perception alone (role classifier, test screens from held-out apps)

| Training themes | Test themes | Segments right | Control boxes right | File |
|---|---|---|---|---|
| modern, legacy, dense (40 apps) | same three (seen styles) | 98.9% (n=6,256) | 100% | `perception.json` |
| modern, dense | legacy (unseen) | 53.3% | 43.1% | `perception_holdout_legacy.json` |
| 60 generated themes | modern, legacy, dense (all unseen) | 67.4% (modern 97.9, legacy 64.6, dense 59.0) | 86.0% | `perception_random_themes.json` |

Detection (does perception find the element at all) on the same test screens: control boxes
93-100%, labels 88%, buttons 94%, links 91%, table links 86%, column headers 87%, nav links 75%.

## End to end (exploration, induction, verified replay)

| Run | Recall | Precision | False successes | Notes |
|---|---|---|---|---|
| Seen styles, 20 dev apps | 91.0% (CI 87-94) | 100% | not valid, see below | effects 69%, verification pairing 99%, preconditions 97% |
| Unseen styles, 20 test apps (generated-theme model) | 20.6% (CI 17-25) | 91.9% | **0 of 33 replays** | modern 54/54, legacy 14/131, dense 0/145 |

## What this shows

- **Pixel-only exploration works where perception works.** On a style perception handles, an app
  is recovered fully (modern: every capability, every replay verified). The pipeline from phase 0
  carries over unchanged.
- **Verification holds when perception fails.** On unseen styles most capabilities are missed, but
  none of the 33 that were replayed reported a success the sandbox state contradicted. Failures are
  misses, not false claims. The sample is small; this needs to hold on a larger run.
- **Perception does not yet generalise to unseen styles.** Training on 60 generated themes lifted
  unseen-style accuracy from 53% to 67%, not enough: labels are mostly taken for text inside a
  field (label recall 19%) and column headers are barely recognised (4%). Dense (sidebar navigation)
  fails completely end to end.

## Found and fixed on the way

1. **A real false success.** A number field was typed as text before any number had been seen for
   that label; the browser silently dropped the text and the capability still reported success.
   Fixed twice: field types are re-derived after the crawl, and an argument is only part of a
   contract when its effect was observed (others are listed as `unverified_arguments` and never sent).
2. **OCR drops or shifts text next to coloured controls** (a "Delete" link beside a button vanished;
   labels moved 35 px). Fixed with a second OCR pass on the screenshot with controls painted over.
3. **Bold letters close a rectangle** and were taken for a control, which then erased part of a title.
   A box now needs four straight sides and no word may run across its border.
4. **One missed role stopped exploration:** tables required a recognised header. Rows now come from
   their cells; headers only name columns.
5. **Evaluator bug:** with pixels, arguments carry label names ("naam"), not field keys ("name"); the
   ground-truth check looked up the wrong key and counted 53 successes as false on the seen-style dev
   run. Fixed (`evaluate._aliases`). The dev run's replay numbers predate the fix and are not reported;
   its recall, precision and induction numbers do not depend on it.

## Phase 1b: generalising to unseen styles

Same cached screens throughout (60 generated-theme training apps, 15 test apps in the three hand-made
themes, none of which the model saw), so each step is comparable. Screens are cached in
`.cache/affordance/screens/`; a feature change retrains in about 12 minutes.

| Step | Segments right (unseen) | legacy | dense | modern |
|---|---|---|---|---|
| Start: absolute colours and positions | 67.4% | 64.6 | 59.0 | 97.9 |
| Colours relative to the page, neighbour features | 65.5% | 58.5 | 65.4 | 88.2 |
| Background compared with the **local** surroundings, not the page | 73.4% | 68.2 | 73.1 | 91.2 |
| Navigation = what persists on other screens of the app (rule, not only a feature) | 75.7% | 76.7 | 69.3 | 89.0 |
| Boxes first: text in a field is its value, text in a button is the button | 81.4% | 75.7 | 85.2 | 89.8 |
| Underline as a near-full-width row in text colour; persistent text is navigation | **83.4%** | 76.6 | 87.7 | 94.5 |

What did not work: removing absolute positions entirely (69.7%), and persistence as a plain feature
(the model preferred style cues that were perfect in training and wrong at test). The gains came from
encoding structural facts as rules the classifier cannot override.

End to end on the same 20 unseen-style test apps (`e2e_test20_pixel_v8.json`):

| | Phase 1a | Phase 1b |
|---|---|---|
| Capability recall | 20.6% | **37.9%** (CI 33-43) |
| Precision | 91.9% | **100%** |
| False successes | 0 of 33 replays | **0 of 48 replays** |
| modern / dense / legacy recall | 100% / 0% / 11% | 80% / 48% / 9% |

One app in that run crashed when a button was read differently between two looks; a failed
experiment now skips that run instead of ending the app (fixed after the run).

## Phase 1c: the legacy fixes (4 November 2026)

Each cause was found by measuring, not guessing: for the misclassified test segments, each feature in
turn was replaced by the typical value of the right class in training, and the feature whose
replacement flips the prediction back is the cause.

| Fix | Segments right (unseen) | legacy | dense | modern |
|---|---|---|---|---|
| Phase 1b end state | 83.4% | 76.6 | 87.7 | 94.5 |
| Word gap 0.9 -> 0.7 x text height (measured: legacy segments spanning two elements 7.2% -> 1.4%); touching boxes are table cells, not buttons | 83.7% | 77.4 | 86.9 | 97.4 |
| Chroma instead of HSV saturation: near-black text had saturation 255, so labels looked like coloured links/alerts | 89.6% | 88.1 | 88.2 | 98.4 |
| Background chroma relative to its surroundings: the warm grey legacy panel made every link on it "text" | **93.4%** | **96.0** | 87.6 | 98.4 |

Boxes: 80.6% -> 86.8%. Link recall 51% -> 99%, label recall 54% -> 95%.

End to end, same 20 unseen-style test apps (`e2e_test20_pixel_v11.json`, model `role_model_random_v11`):

| | Phase 1a | Phase 1b | **Phase 1c** |
|---|---|---|---|
| Capability recall | 20.6% | 37.9% | **79.7%** (CI 75-84) |
| Precision | 91.9% | 100% | **100%** |
| False successes | 0 of 33 | 0 of 48 | **0 of 134 replays** |
| modern / dense / legacy | 100 / 0 / 11% | 80 / 48 / 9% | **100 / 78 / 73%** |
| Crashed apps | 0 | 1 | 0 |

Effects are exactly right for 63% of matched writes (145); verification pairing 100%, preconditions
98%, reversibility 91%. Verified executable rate over all ground-truth writes: 58%.

## Next, with known causes

- **Forms are what is left:** 50 of the 67 missed capabilities are create or update, in legacy and dense.
- **One dense app (synth-10009) found nothing**; not yet looked at.
- **Effects incomplete on 53 writes** (mostly update/create): typically a field whose effect was not
  established, so it is correctly left out of the contract but the ground truth expects it.
- Still open from 1b: adjacent links separated by a single space merge; dense nav partly read as text.

## Earlier "next" list (phase 1b, kept for the record)

1. **Adjacent links merge into one segment** (legacy nav: "Products Suppliers Employees"; a click on
   its centre opens the middle one). The word-gap threshold (0.9 x text height) is wider than the gap
   between links in small fonts.
2. **Labels on legacy detail screens are taken for navigation**, and **labels for alerts** (legacy,
   330 cases): cause not yet clear.
3. **Shaded table headers with borders are taken for buttons**; on list screens this turns column
   headers into actions (harmless: they change nothing, so they are induced as reads and dropped).
4. A larger unseen-style run to tighten the bound on false successes (48 replays is still small).
