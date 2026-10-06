# ACRE Pre-Minecraft System Architecture

## 1. Architectural Overview & Design Philosophy

The ACRE Pre-Minecraft benchmark layer establishes a scalable, hybrid neuro-symbolic substrate designed to answer a foundational research question:
> *Can an epistemic agent enter unfamiliar environments, discover non-linear mechanics through active interaction, persist what was learned, compile repeated successful procedures into reusable skills, and progressively require fewer LLM calls without suffering context explosion?*

To prevent the classic failure modes of autonomous agents—context window degradation, hallucinated belief retention, catastrophic forgetting, and unbounded inference latency—ACRE strictly decouples **heuristic proposal**, **causal/logical verification**, **persistent semantic memory**, and **procedural execution**.

```mermaid
flowchart TD
    subgraph EnvLayer["Environment Layer (Ground Truth Encapsulated)"]
        Env["Environment (Mastermind / Battleship / Minesweeper / Constraints / Procedural World)"]
    end

    subgraph Perception["Perception & State Extraction"]
        Obs["Structured Observation Ledger"]
        State["Public State Extractor"]
    end

    subgraph MemoryLayer["Persistent Memory Subsystem (SQLite)"]
        WM["Persistent World Model (Mechanics: HYPOTHESIZED -> VERIFIED)"]
        SS["Procedural Skill Store (CANDIDATE -> REUSABLE)"]
        ES["Append-Only Event Store"]
    end

    subgraph Gatekeeper["Deterministic Gatekeeper & Context Engine"]
        NovDet{"Novelty & Mismatch Detector"}
        Retriever["Context Retriever (N <= 25 Items)"]
    end

    subgraph NeuralLayer["Untrusted Neural Proposer"]
        Qwen["Qwen LLM (Hypothesis / Planning / Recovery)"]
        Acct["LLM Call Accountant (Token / Latency Tracking)"]
    end

    subgraph EpistemicCore["ACRE Epistemic Reasoning Core"]
        Reasoner["Incremental Belnap Reasoner (4-Valued Lattice)"]
        VOIEngine["Value of Information (VOI) Engine"]
    end

    Env -->|Execute Action| Obs
    Obs --> ES
    Obs --> State
    State --> NovDet
    WM --> NovDet
    SS --> NovDet

    NovDet -->|Skill Hit: Zero LLM Call| SS
    SS -->|Dispatch Action| Env

    NovDet -->|Novelty / Mismatch / Depletion| Retriever
    Retriever -->|Compact Prompt N <= 25| Qwen
    Qwen --> Acct
    Qwen -->|Untrusted Hypotheses| EpistemicCore

    EpistemicCore -->|Empirical Verification| WM
    WM -->|Successful Trajectories| SS
    EpistemicCore -->|VOI Selected Intervention| Env
```

---

## 2. Core Architectural Subsystems

### 2.1 The Frozen Epistemic Reasoning Core (ACRE Core)
Inherited unchanged from the V4.1–V9 research milestones:
- **4-Valued Belnap-Dunn Lattice**: Truth values $\mathcal{B}_4 = \{\mathbf{U}, \mathbf{T}, \mathbf{F}, \mathbf{C}\}$ ordered along the truth axis $\le_t$ and knowledge axis $\le_k$.
- **Explicit Distinctions**:
  - `UNKNOWN` ($\mathbf{U}$): Epistemic deficit, missing information, candidate for exploration.
  - `TRUE` ($\mathbf{T}$): Monotonically proven or empirically confirmed with zero active contradictions.
  - `FALSE` ($\mathbf{F}$): Negation established by empirical counterexample or logical refutation.
  - `CONFLICT` ($\mathbf{C}$): Contradictory evidence detected (e.g. sensor conflict or world state modification), triggering active epistemic triage.
- **Value of Information (VOI)**: Explicit calculation of Shannon entropy reduction per unit cost $H(S) - \mathbb{E}[H(S|a)] / \text{Cost}(a)$.

### 2.2 Persistent Memory Subsystem
Backed by SQLite databases (`:memory:` or persistent disk files), ensuring that knowledge survives episode boundaries:
1. **Append-Only Event Store** (`src/acre/memory/event_store.py`):
   Records every intervention tuple $(s_t, a_t, s_{t+1}, o_{t+1})$ with timestamp, provenance, and episode metadata.
2. **Persistent World Model** (`src/acre/memory/world_model.py`):
   Indexes learned causal rules, transition schemas, and entity preconditions. Tracks prediction successes, consecutive prediction mismatches, and rule revisions.
3. **Procedural Skill Store** (`src/acre/memory/skill_store.py`):
   Caches validated multi-step action routines. Governs the procedural lifecycle:
   $$\text{CANDIDATE} \xrightarrow{\ge 2\text{ successes}} \text{REPEATED\_SUCCESS} \xrightarrow{\ge 3\text{ successes}, \ge 80\%} \text{VALIDATED} \xrightarrow{\ge 5\text{ successes}, \ge 85\%} \text{REUSABLE}$$

### 2.3 Deterministic Novelty Detector & Gatekeeper
Located at `src/acre/novelty/detector.py`, this component prevents indiscriminate LLM querying. Qwen is **never** invoked if a valid procedural skill exists for the active state and goal. LLM calls are gated by 5 deterministic conditions:
1. `NOVEL_OBJECT`: The environment state contains an entity never before indexed in the World Model.
2. `MODEL_MISMATCH`: An action execution yielded an outcome contradicting an existing verified mechanic.
3. `SKILL_FAILURE`: An executing procedural skill failed to achieve its expected postcondition.
4. `EPISTEMIC_CONFLICT`: Belnap lattice state contains contradictory propositions ($\mathbf{C}$) requiring resolution.
5. `HYPOTHESIS_DEPLETION`: Active candidate hypothesis pool is exhausted without reaching the goal.

### 2.4 Small-Context Constraint Engine ($N \le 25$)
Located at `src/acre/memory/retrieval.py`, the `ContextRetriever` guarantees that LLM prompt size does not grow with environment history. Regardless of whether the agent has executed 50 or 50,000 steps:
- A maximal bound of $N = 25$ items is retrieved:
  - Top 3–5 nearest spatial/structural entities.
  - Top 5–8 active verified mechanics relating to focal entities.
  - Top 2 compatible skills.
  - Last 3–5 interaction event outcomes.
- Prevents attention dispersion, context degradation, and latency ballooning.

### 2.5 Untrusted Neural Proposer (Qwen)
Qwen is strictly treated as an **untrusted generator of candidate structures**:
- All generated relations, causal links, or plans enter ACRE with `EpistemicStatus.HYPOTHESIZED`.
- No LLM generation is ever accepted into the `PersistentWorldModel` as `VERIFIED` without empirical or deductive validation by the symbolic core.
- Local token consumption and latency are recorded per-call via `LLMCallAccountant`.

---

## 3. Strict Epistemic Boundaries & Encapsulation

To maintain complete scientific validity and prevent subtle data leakage:
1. **No Oracle Leaks**: Ground-truth simulators encapsulate secret codes (Mastermind), hidden coordinates (Battleship), mine positions (Minesweeper), solution matrices (Hidden Constraint), and crafting tech trees (Procedural World).
2. **Public State Separation**:
   - `env.public_state()` exposes only what the agent's simulated sensors detect.
   - `env.evaluation_state()` is strictly quarantined for benchmark scoring and oracle regret computation.
3. **Anonymous Mode Compatibility**:
   - All environments support fully anonymous variables (`var_0`, `item_3`, `act_2`, `loc_4`), ensuring the agent succeeds by causal structure recovery rather than English linguistic priors.

---

## 4. Architectural Summary Table

| Subsystem | Component | Implementation | Invariant Guarantee |
| :--- | :--- | :--- | :--- |
| **Epistemic Core** | `IncrementalBelnapReasoner` | `src/acre/core/belnap.py` | Sound 4-valued lattice deduction; zero unsupported deductions |
| **Event Memory** | `EventStore` | `src/acre/memory/event_store.py` | Append-only SQLite ledger; full provenance tracking |
| **World Memory** | `PersistentWorldModel` | `src/acre/memory/world_model.py` | Retains verified mechanics across episode boundaries; detects mismatches |
| **Procedural Store**| `SkillStore` | `src/acre/memory/skill_store.py` | Multi-stage lifecycle compilation; instant 0.02ms dispatch; invalidation |
| **Context Filter** | `ContextRetriever` | `src/acre/memory/retrieval.py` | Strict $N \le 25$ small-context guarantee |
| **Gatekeeper** | `NoveltyDetector` | `src/acre/novelty/detector.py` | 0 LLM calls during routine execution; activates only on anomaly |
| **Neural Proposer**| `QwenProvider` | `src/acre/providers/qwen_provider.py` | Outputs enter strictly as `HYPOTHESIZED`; fallback protection |
