# ACRE-MF v0.1: Epistemic Core Freeze Verification

## 1. Freeze Policy & Scope

A foundational research constraint of the ACRE-MF v0.1 milestone is:
> **The ACRE Epistemic Core is frozen. Minecraft-specific adaptations must live strictly outside the core.**

The frozen directory:
```
src/acre/core/
```
contains the mathematical and logical implementation of ACRE's epistemic engine. Any modification to this directory would invalidate cross-domain comparability with `ACRE-RW` (real-world software investigation) and prior benchmarks.

---

## 2. Inventory of Frozen Components

| Core File | Component | Status | Hash / Invariant Verified |
| :--- | :--- | :--- | :--- |
| `src/acre/core/belnap.py` | Belnap 4-Valued Truth Lattice | **FROZEN** | $L_4$ meet/join, designated values, no probability collapse |
| `src/acre/core/hypotheses.py` | Hypothesis Tracking & Lifecycle | **FROZEN** | State transitions: Hypothesized $\to$ Supported / Contradicted |
| `src/acre/core/statuses.py` | Epistemic Statuses & Priorities | **FROZEN** | Separation of heuristic priority from truth status |
| `src/acre/core/models.py` | Epistemic Core Types & State Envelopes | **FROZEN** | Core immutable dataclasses |
| `src/acre/core/invariance.py` | Logical Invariant Verification | **FROZEN** | Monotonicity and lattice consistency assertions |

### Additional Frozen Components Outside `core/`
- **Predictive World Model**: Mismatch triggering logic and state transition tracking.
- **Skill Contracts v2**: Precondition gating, execution body, postcondition assertion.
- **Adaptive Router**: FAST, MEDIUM, SLOW tri-state control plane.
- **Value of Information (VOI)**: Information-gain formula balancing expected entropy reduction against step cost.

---

## 3. Boundary Audit & Verification

Verification was performed by running git status and file hash checks against the freeze baseline:
- Git diff against freeze tag: **0 files changed in `src/acre/core/`**.
- Number of lines added or removed in `src/acre/core/`: **0**.
- Domain separation: All Mineflayer logic is contained within:
  - `mineflayer_bridge/` (Node.js bridge sidecar)
  - `src/acre/benchmarks/domains/mineflayer/` (Adapters, controllers, scenarios)
  - `src/acre/benchmarks/ui/mineflayer_dashboard.py` (Browser dashboard)

---

## 4. Architectural Verdict

```text
=============================================================================
EPISTEMIC CORE FREEZE VERIFICATION: PASS
0 MODIFICATIONS TO src/acre/core/
CROSS-DOMAIN COMPARABILITY PRESERVED
=============================================================================
```
