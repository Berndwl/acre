# Public benchmarks

Runs the acre adapters behind the Haillo products on public datasets, next to simple and
off-the-shelf baselines. Every runner writes one JSON file to `results/public_benchmarks/`
with the protocol, environment, per-system scores and confidence intervals. Data is
downloaded once into `.cache/public_bench/`.

| Runner | Product / adapter | Dataset | Needs |
|---|---|---|---|
| `fever_firewall.py` | Firewall / `reconciliation` (Belnap) | FEVER, gold evidence (copenlu/fever_gold_evidence) | GPU optional |
| `injection_gauge.py` | Gauge / `matryoshka` | deepset/prompt-injections | GPU optional |
| `injection_cross.py` | Gauge with `InjectionProbe`, each dataset held out in turn | deepset, safe-guard, jackhhao jailbreak, SPML, Gandalf | GPU |
| `injection_finetune.py` | Fine-tuned mdeberta-v3-base injection detector, same folds as `injection_cross` | deepset, safe-guard, jackhhao jailbreak, SPML, Gandalf | GPU, ~3 h |
| `bfcl_route.py` | Route / `zerodecode` | BFCL v3: multiple, live_multiple, irrelevance | llama-server |
| `swde_sight.py` | Sight / `visual` | SWDE raw HTML (abdo-Mansour/SWDE mirror) | Playwright Chromium, `7z` |
| `fever_firewall_trained.py` | Firewall head trained on FEVER train | FEVER | GPU |
| `fever_nli_finetune.py` | Firewall judge: deberta NLI fine-tuned, + Belnap | FEVER | GPU, ~15 min |
| `fever_gemma_crossenc.py` | Firewall judge: EmbeddingGemma 2 cross-encoder, + Belnap | FEVER | GPU, ~60 min (`--batch 8 --max-len 160` on 8 GB) |

## Run

From the repository root, with the project venv:

```powershell
$env:HF_HUB_OFFLINE = "1"   # models are already in the local HF cache
.venv\Scripts\python.exe benchmarks/public/fever_firewall.py
.venv\Scripts\python.exe benchmarks/public/injection_gauge.py
```

Route and the SWDE LLM reference need a local model server (one GPU job at a time on an 8 GB card):

```powershell
& "$env:USERPROFILE\.unsloth\llama.cpp\build\bin\Release\llama-server.exe" -m <Qwen3-8B-UD-Q4_K_XL.gguf> --port 1237 -ngl 99 -c 8192 --jinja
.venv\Scripts\python.exe benchmarks/public/bfcl_route.py --endpoint http://127.0.0.1:1237
```

SWDE needs the raw pages unpacked once (`nbaplayer.7z`, `camera.7z` from the mirror's `files/`
folder into `.cache/public_bench/swde/`), then:

```powershell
.venv\Scripts\python.exe benchmarks/public/swde_sight.py --pages-per-site 10 [--endpoint http://127.0.0.1:1237]
```

## Rules these runners keep

- The adapter is called through its public class, with the settings the reference API uses.
- Every product system has at least one baseline that is cheap to beat and one that is fair to compare.
- Calibration data is disjoint from test data; seeds are fixed.
- Scores the official leaderboard defines differently are named for what they measure
  (BFCL here is function selection only, not the official BFCL score).
