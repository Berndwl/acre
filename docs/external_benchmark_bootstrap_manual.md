# External Benchmark Bootstrap Manual

The canonical bootstrapper is Windows-safe Python:

```powershell
python scripts/bootstrap_external_benchmarks.py --benchmark longmemeval
python scripts/bootstrap_external_benchmarks.py --benchmark osworld
python scripts/bootstrap_external_benchmarks.py --benchmark swe_bench
```

For local-only discovery:

```powershell
python scripts/bootstrap_external_benchmarks.py --benchmark longmemeval --no-download
```

The official checkouts are placed under `external/benchmarks/` and their resolved commits are recorded under `results/external_research/bootstrap/`. The dashboard discovers them automatically; no source edit or environment-variable edit is required.

Official sources:

```powershell
git clone https://github.com/xiaowu0162/LongMemEval.git external/benchmarks/longmemeval
git clone https://github.com/xlang-ai/OSWorld.git external/benchmarks/osworld
git clone https://github.com/SWE-bench/SWE-bench.git external/benchmarks/swe_bench
```

LongMemEval also keeps its official cleaned data in the associated Hugging
Face dataset. After cloning, download the files into the checkout's `data`
directory with PowerShell:

```powershell
$lmeData = "external/benchmarks/longmemeval/data"
New-Item -ItemType Directory -Force $lmeData | Out-Null
Invoke-WebRequest "https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned/resolve/main/longmemeval_s_cleaned.json" -OutFile "$lmeData/longmemeval_s_cleaned.json"
Invoke-WebRequest "https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned/resolve/main/longmemeval_m_cleaned.json" -OutFile "$lmeData/longmemeval_m_cleaned.json"
Invoke-WebRequest "https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned/resolve/main/longmemeval_oracle.json" -OutFile "$lmeData/longmemeval_oracle.json"
```

Then verify and freeze the first development subset:

```powershell
python scripts/run_longmemeval_gate.py --subset-size 20
```

If a checkout is stored elsewhere, set the corresponding variable before opening the dashboard:

```powershell
$env:LONGMEMEVAL_ROOT = "C:\path\to\LongMemEval"
$env:OSWORLD_ROOT = "C:\path\to\OSWorld"
$env:SWE_BENCH_ROOT = "C:\path\to\SWE-bench"
```

Synthetic Hospital and HealthAgentBench require their official repository/runtime instructions and are not assigned invented URLs by this project. Their adapters remain `NOT_CONFIGURED` until an official source is supplied.

After LongMemEval assets are present, run the validation runner described in `docs/external_validation_gate_v1.md`. A repository checkout alone never produces an official score.
