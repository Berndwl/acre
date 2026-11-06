# Affordance model benchmarks

Phase 0 of the affordance model (design: "Affordancemodel — ontwerpdocument"): can exploration
plus schema induction recover an application's capabilities, with effects and verification,
from its screens alone?

| Runner | What it measures | Needs |
|---|---|---|
| `run_phase0.py` | Synthetic multi-screen CRUD apps with a known schema: capability recall/precision, argument schemas, effects, verification pairing, preconditions, reversibility, risk, verified replay and false successes. `--perception pixel` explores from screenshots only | Playwright Chromium; `--vision` also needs EmbeddingGemma 2 in the local HF cache; `--perception pixel` needs Windows (built-in OCR) and a trained role model |
| `train_perception.py` | Pixel role classifier with the DOM as teacher; `--holdout-theme` and `--random-themes` measure generalisation to unseen styles. Writes `.cache/affordance/role_model.joblib` | Windows, Playwright Chromium |

```powershell
$env:HF_HUB_OFFLINE = "1"
.venv\Scripts\python.exe benchmarks/affordance/run_phase0.py --split dev --n 20
.venv\Scripts\python.exe benchmarks/affordance/run_phase0.py --split test --n 50 --vision
```

Results go to `results/affordance_phase0/`.

## How to read the numbers

- **Perception is a DOM oracle.** Labels, input names and values come from the page's DOM, not
  from pixels. Phase 0 numbers are an upper bound for perception; phase 1 replaces the oracle.
- **Generator and inducer share an author.** The heuristics were built against the dev split
  (seeds 0+). The test split (seeds 10000+) uses unseen seeds of the same generator, so it guards
  against overfitting to specific apps, not against overfitting to the generator's conventions.
- **Scoring by route.** An induced capability matches the ground-truth capability with the same
  HTTP method and path template. That is evaluator information; names are not scored.
- **Replay is judged twice.** The capability's own verification says whether it succeeded; the
  hidden sandbox state (`/__state`) says whether that was true. Reported-but-false is a false success.
