# Core Genericity Audit

Core reasoning modifications during the frozen transfer gate: **0**. Every Python module under `src/acre/core/` is recorded as unmodified in `results/benchmarks/acre_cross_domain_v01/core_genericity_audit.csv`. Domain-specific code is isolated under the supply-chain adapter and runner. The leak table is empty; no Minecraft-specific condition was needed to execute the transfer scenarios.
