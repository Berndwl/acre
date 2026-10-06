# ACRE-MF Phase C: Memory Definition & Persistence Architecture
## Formal Memory Representation & Provenance Specification

**Date:** 2026-10-02  
**Status:** FROZEN  
**Benchmark:** `MF-PERSIST v0.1`  

---

## 1. Architectural Scope

ACRE's persistent memory consists of three cleanly decoupled layers, adhering strictly to the frozen ACRE architecture without introducing ad-hoc benchmark hacks.

```
┌────────────────────────────────────────────────────────┐
│                   ACRE Episodic Agent                  │
└───────────┬────────────────────────────────┬───────────┘
            │                                │
            ▼                                ▼
   ┌─────────────────┐             ┌──────────────────┐
   │   WORLD MODEL   │             │   SKILL STORE    │
   │  (Mechanics DB) │             │ (SkillContracts) │
   └────────┬────────┘             └────────┬─────────┘
            │                                │
            └───────────────┬────────────────┘
                            ▼
               ┌────────────────────────┐
               │    EPISODIC EVENTS     │
               │  (Provenance / Traces) │
               └────────────────────────┘
```

---

## 2. Layer Definitions

### 2.1 Layer 1: Persistent World Model (`WORLD MODEL`)
Represents verified causal relationships between agent actions and environmental transitions:
- **`mechanic_id`**: Canonical identifier of the causal rule (e.g., `rule:station_01:transform_01`).
- **`when`**: Anonymous preconditions and action trigger (e.g., `{"action": "USE_STATION", "target": "station_01", "operation": "transform_01"}`).
- **`effect`**: Expected state mutation (e.g., `{"input": {"item_01": 2}, "output": {"item_03": 1}}`).
- **`belnap_status`**: Epistemic truth value:
  - `TRUE`: Experimentally confirmed by server outcome.
  - `CONTRADICTION`: Observed server mismatch against prior belief.
  - `UNKNOWN`: Unverified hypothesis.
- **`provenance`**: Source episode ID, validation timestamp, observation count.

### 2.2 Layer 2: Persistent Skill Store (`SKILLS`)
Represents compiled procedural execution contracts (`Skill Contracts v2`):
- **`skill_id`**: Identifier bound to specific operation candidate (e.g., `skill:USE_STATION:station_01:transform_01`).
- **`preconditions`**: Necessary items / requirements for FAST route execution.
- **`expected_outcome`**: Postconditions used for fast-route verification.
- **`confidence`**: Floating point $[0.0, 1.0]$. Only skills with $\ge 0.8$ confidence are eligible for autonomous FAST execution.
- **`lifecycle_status`**: `CANDIDATE` $\rightarrow$ `REPEATED_SUCCESS` $\rightarrow$ `VALIDATED` $\rightarrow$ `REUSABLE` (or `INVALIDATED`).

### 2.3 Layer 3: Epistemic Failure & Provenance History (`EVENTS`)
- State fingerprints of failed uninformative retries (`candidate_id@region|inventory`).
- Tracks recent mismatch history to trigger immediate escalation from FAST to MEDIUM/SLOW upon world shifts.

---

## 3. Strict Non-Persistence Invariants (Anti-Leakage)

To guarantee that warm-start transfer reflects genuine causal reasoning and not trivial spatial replay:

1. **NO Absolute Coordinates:**
   Coordinates $(x, y, z)$ of blocks and stations are wiped at episode termination. In warm episodes, the agent must visually perceive physical locations via `OBSERVE` or navigation.
2. **NO Scenario Metadata:**
   Seed IDs, level names, and ground-truth scenario hashes are strictly inaccessible to the agent.
3. **NO Unobserved Causal Rules:**
   Evaluator-side hidden recipes that were never triggered or validated during prior episodes are NEVER transferred.
4. **NO Trajectory Replay:**
   The agent does not record or execute open-loop action sequences; action selection remains dynamically mediated by candidate generation and VOI.

---

## 4. Transfer & Invalidation Mechanics

1. **Spatial Transfer:**
   Because skills and mechanics are keyed by anonymous operational signatures (`USE_STATION:station_01:transform_01`) rather than coordinate triples, skills transfer seamlessly to permuted layouts ($X \rightarrow Y$).
2. **Selective Invalidation on World Shift:**
   When a world shift alters a recipe (e.g. input requirement changes from 2 to 3):
   - The specific skill contract fails upon execution.
   - Its confidence is dropped to $0.0$ (`INVALIDATED`).
   - Its Belnap status flips to `CONTRADICTION`.
   - All other unaffected mechanics (e.g. mining rules, subsequent station fusions) remain at status `TRUE` and are preserved.
