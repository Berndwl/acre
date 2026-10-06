# ACRE Benchmark Lab: Cross-Domain Evaluation Portal & Generic Environment Framework

## 1. Executive Summary & Purpose

The **ACRE Benchmark Lab** (`/acre/benchmarks`) is a unified, domain-neutral evaluation infrastructure and interactive browser portal built on top of the frozen ACRE epistemic core. Continuing from the completed **ACRE-RW v0.3 Adaptive Routing**, the Benchmark Lab solves a critical scientific challenge:

> Can the identical, frozen ACRE architecture maintain competing hypotheses, predict action outcomes, actively select high-VOI experiments, recover from unknown-unknowns, and transfer procedural skills across fundamentally different classes of partially observed environments without domain-specific tuning?

The Benchmark Lab is explicitly not another toy synthetic milestone or game demo. It is a **cross-domain falsification framework** that decouples the epistemic reasoning engine from specific simulation environments, repositories, or game engines.

---

## 2. Portal Route & Navigation Architecture

The portal is served directly at:

```text
http://localhost:8000/acre/benchmarks
```

Bidirectional navigation links are integrated across all existing research views:

- [ACRE Epistemic Core](file:///c:/Users/Gebruiker/Documents/playground/src/acre/ui/dashboard.py) (`/acre`)
- [Live Benchmark Arena](file:///c:/Users/Gebruiker/Documents/playground/src/acre/ui/arena_dashboard.py) (`/acre/arena`)
- [External Validation Dashboard](file:///c:/Users/Gebruiker/Documents/playground/src/acre/ui/validation_dashboard.py) (`/acre/validation`)
- [Software Investigator](file:///c:/Users/Gebruiker/Documents/playground/src/acre/ui/investigator_dashboard.py) (`/acre/investigator`)
- [Adaptive Routing & Pareto Dashboard](file:///c:/Users/Gebruiker/Documents/playground/src/acre/ui/adaptive_dashboard.py) (`/acre/adaptive`)

---

## 3. Visual Identity & Design Language

The Benchmark Lab UI adheres strictly to a **clean, light-theme research laboratory aesthetic**:
- **Background**: `#f8fafc` with crisp `#ffffff` cards and subtle `#e2e8f0` structural borders.
- **Typography**: Inter for scientific UI text, JetBrains Mono for metrics, code symbols, state envelopes, and action parameters.
- **Inspectability**: High-density scientific metric boxes, color-coded badges for all 11 timeline event types, and a centralized **Epistemic State Inspector**.
- **No Game Gimmicks**: Clean tabular data, dynamic capability matrices, and statistical confidence intervals (mean, median, std, 95% Wilson/Student CI).

---

## 4. Evaluated Environments Catalog (11 Domains)

| ID | Environment | Category | Tested Capabilities | Ground Truth Type |
|---|---|---|---|---|
| `unknown_machine` | Unknown Machine | DISCOVERY, SKILLS, MEMORY | VOI, Memory, Skills, Mismatch, Routing | Causal DAG |
| `api_discovery` | Black-Box API Discovery | DISCOVERY, WORLD_MODEL, MEMORY | VOI, Memory, Skills, Mismatch, Unknown-Unknown, Routing | Stateful REST Transitions |
| `regression_hunt` | Regression Hunt | DIAGNOSIS, ROBUSTNESS | VOI, Memory, Mismatch, Routing | Version Bisect Diff |
| `incident_lab` | Incident Diagnosis Lab | DIAGNOSIS, INFORMATION_GAIN | VOI, Memory, Mismatch, Routing | Distributed Trace Root Cause |
| `unknown_unknown` | Unknown-Unknown Challenge | ROBUSTNESS, DISCOVERY | VOI, Memory, Mismatch, Unknown-Unknown, Routing | Latent Variable Space |
| `skill_transfer` | Skill Transfer | SKILLS, GENERALIZATION | VOI, Memory, Skills | Procedural Pipeline Contract |
| `world_shift` | World Shift / Concept Drift | ROBUSTNESS, WORLD_MODEL, SKILLS | VOI, Memory, Skills, Mismatch, Routing | Piecewise Dynamic Rules |
| `mastermind` | Mastermind Code Breaker | INFORMATION_GAIN, DISCOVERY | VOI, Memory | Exact Discrete Code |
| `minesweeper` | Minesweeper Risk World | INFORMATION_GAIN, ROBUSTNESS | VOI, Memory | Binary Grid Hazard |
| `hidden_constraint` | Hidden Constraint Grid | INFORMATION_GAIN, DISCOVERY | VOI, Memory | Constraint Satisfaction Grid |
| `battleship` | Battleship Spatial World | INFORMATION_GAIN, MEMORY | VOI, Memory | Spatial Cluster Coordinates |

---

## 5. Supported Agents

The Benchmark Lab evaluates the following agent architectures side-by-side:

1. **Random**: Uniform random exploration baseline.
2. **Qwen Only**: Pure autoregressive LLM without structured epistemic state or persistent memory.
3. **Qwen + Raw Memory**: LLM supplied with unstructured conversation history / raw observation log.
4. **ACRE Fresh**: Full ACRE epistemic core initialized with empty prior beliefs and zero learned skills.
5. **ACRE Persistent**: ACRE with persistent cross-episode world memory.
6. **ACRE + Skills**: ACRE equipped with persistent Skill Contracts v2 procedural library.
7. **Adaptive ACRE**: ACRE-RW v0.3 tri-route controller (`FAST`, `MEDIUM`, `SLOW`) balancing epistemic depth against token cost.
8. **Oracle**: Theoretical upper bound with complete privileged state access.
