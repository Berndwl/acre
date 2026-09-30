# ACRE Playground v1: Architecture Specification

## One Shared Epistemic Discovery Core Powering Three Radically Different Environments

**Target System:** ACRE (*Autonomous Causal-Relational Epistemic System*)  
**Milestone:** ACRE Playground v1  
**Status:** Validated, Frozen Core Deployed to Interactive Research Testbed  
**Date:** September 2026  

---

## 1. Executive Summary & Core Principle

Between V1 and V9, the CR-LDT research arc evolved from a neural-symbolic deduction experiment into an autonomous epistemic engine. The ACRE Validation milestone established that while ACRE is not a universal causal discoverer (exhibiting 8.33% causal precision under unobserved confounding and scaling bottlenecks above $N=25$), its true strength lies in a broader, more practical capability:

> **ACRE is an active epistemic system for maintaining uncertain world models and deciding which observation, test, interaction, or experiment would be most useful next.**

The core principle animating the playground is:

```text
================================================================================
KNOW WHAT YOU KNOW.
REPRESENT WHAT YOU DON'T.
TEST WHAT MATTERS MOST.
================================================================================
```

ACRE Playground v1 demonstrates that the exact same epistemic primitive powers three radically distinct problem domains without modifying the core discovery loop:

1. **Unknown Machine:** Autonomous black-box discovery of completely unknown non-linear electronic/mechanical circuits with zero semantic cues.
2. **Software Explorer:** Autonomous exploratory testing of unknown state machines, hidden API business rules, and differential regression hunting.
3. **Epistemic NPC World:** Multi-agent simulated environments where NPCs maintain isolated private beliefs, track rumour provenance, resolve contradictions, and investigate driven by curiosity.

---

## 2. System Architecture

```text
┌────────────────────────────────────────────────────────────────────────────┐
│                              ACRE PLAYGROUND                               │
│                                                                            │
│                            GENERIC ACRE CORE                               │
│        (Incremental Belnap Reasoner + VOI Planner + Explainer)             │
│                                   │                                        │
│          ┌────────────────────────┼────────────────────────┐               │
│          │                        │                        │               │
│          ▼                        ▼                        ▼               │
│  UnknownMachineAdapter   SoftwareExplorerAdapter    NPCWorldAdapter        │
│          │                        │                        │               │
│          ▼                        ▼                        ▼               │
│  HiddenMachineSimulator   Simulated State Machines  NPC Multi-Agent World   │
│  (X1..X5 -> Y1..Y3)       (Auth, Cart, Flags)       (Alice, Bob, Charlie)  │
└────────────────────────────────────────────────────────────────────────────┘
```

### 2.1. The Universal Epistemic Discovery Loop
Every environment connected to ACRE executes the exact same closed loop:

```text
OBSERVE
   ↓
UPDATE WORLD MODEL (Belnap Lattice Join)
   ↓
WHAT IS KNOWN? (Confirmed Belnap Truths)
   ↓
WHAT IS UNKNOWN? (Variables at Lattice Bottom)
   ↓
WHAT MIGHT BE TRUE? (Contextual Proposer Hypotheses)
   ↓
WHAT EXPLANATIONS COMPETE?
   ↓
WHAT ACTION WOULD DISTINGUISH THEM? (Counterfactual Branch Simulation)
   ↓
SELECT ACTION USING VOI (Information Gain / Action Cost)
   ↓
ACT / OBSERVE (Execute Intervention in Environment)
   ↓
UPDATE BELIEFS & REVISE
   ↓
REPEAT
```

---

## 3. Generic Epistemic Primitives

All three environments communicate through unified data structures defined in `src/acre/core/types.py`:

| Primitive | Class | Semantic Role |
| :--- | :--- | :--- |
| **Observation** | `Observation` | Concrete data point observed from the environment with cost and sensor source. |
| **Hypothesis** | `Hypothesis` | Candidate explanation or relational rule explaining observed dynamics. |
| **Belief** | `Belief` | Working epistemic status in 4-valued Belnap logic (`UNKNOWN`, `TRUE`, `FALSE`, `CONFLICT`). |
| **Action** | `Action` | Permissible exploratory experiment, diagnostic query, or intervention with resource cost. |
| **Evidence** | `ProvenanceRecord` | Trace linking a belief to physical sensors, interventions, deductions, or testimony. |
| **Expected VOI** | `float` | Estimated reduction in hypothesis entropy per unit action cost. |

---

## 4. Generic Epistemic Statuses

ACRE enforces strict separation between **proposal priority** (heuristic search order) and **epistemic status** (logical/empirical validity):

```python
class EpistemicStatus(str, Enum):
    OBSERVED = "OBSERVED"                           # Directly witnessed
    HYPOTHESIZED = "HYPOTHESIZED"                   # Candidate generated by proposer
    EMPIRICALLY_SUPPORTED = "EMPIRICALLY_SUPPORTED" # Supported by observational data
    CAUSALLY_SUPPORTED = "CAUSALLY_SUPPORTED"       # Confirmed via active intervention
    LOGICALLY_PROVEN = "LOGICALLY_PROVEN"           # Derived via sound Belnap forward-chain
    CONTRADICTED = "CONTRADICTED"                   # In direct violation of observation
    REJECTED = "REJECTED"                           # Definitively falsified
    UNRESOLVED = "UNRESOLVED"                       # Evidence remains ambiguous
    CONFLICT = "CONFLICT"                           # Contradictory evidence (Belnap Top)
    UNIDENTIFIABLE = "UNIDENTIFIABLE"               # Structurally indistinguishable
```

### Proposal Priority (Categorical)
In compliance with hardening findings, neural proposer confidence is **never** presented as an epistemic probability. It is exposed strictly as a categorical priority:
- `LOW`: Weak contextual association.
- `MEDIUM`: Plausible structural association with active telemetry.
- `HIGH`: Direct co-occurrence with recent state transitions.

---

## 5. Environment Adapter Architecture

Environments implement the abstract base class `AcreEnvironment` (`src/acre/environments/base.py`):

```python
class AcreEnvironment(ABC):
    def reset(self, seed: Optional[int] = None) -> Dict[str, Any]: ...
    def initial_observations(self) -> List[Observation]: ...
    def available_actions(self) -> List[Action]: ...
    def execute(self, action: Action) -> Tuple[List[Observation], Dict[str, Any]]: ...
    def public_state(self) -> Dict[str, Any]: ...
    def evaluation_state(self) -> Dict[str, Any]: ...
```

### Strict Encapsulation Boundary
The method `evaluation_state()` returns ground-truth circuit mechanics, target state machine topologies, or simulator timelines. **ACRE agents and sessions never call `evaluation_state()` during discovery.** It is called exclusively in evaluation code, reveal mode, and developer inspect views.

---

## 6. Section 49 Structured Narrative Expose

Every decision step generates an authoritative, machine-backed 8-part narrative:
1. **WHAT I OBSERVED:** Recent sensor readings and telemetry deltas.
2. **WHAT I CURRENTLY KNOW:** Confirmed active and inactive variables derived via Belnap deduction.
3. **WHAT I SUSPECT:** Top candidate hypotheses in the active ledger.
4. **WHY I SUSPECT IT:** Empirical matches, proposer priority, and contextual rationale.
5. **WHAT I CANNOT YET DETERMINE:** Unobserved variables or active contradictions.
6. **WHAT TEST / ACTION WOULD BE MOST USEFUL NEXT:** Recommended intervention or query with associated cost.
7. **WHY THAT ACTION HAS HIGH INFORMATION VALUE:** Expected VOI and distinguished hypotheses.
8. **WHAT CHANGED AFTER THE ACTION:** Delta feedback from the executed action.

---

## 7. REST API Surface

The ACRE Core is exposed via FastAPI endpoints (`src/acre/api/routes.py`):
- `POST /api/sessions`: Create generic discovery session.
- `GET /api/sessions/{id}`: Retrieve session state.
- `POST /api/sessions/{id}/step`: Run automated discovery cycle.
- `POST /api/sessions/{id}/action`: Execute user-chosen action.
- `GET /api/sessions/{id}/beliefs`: Retrieve 4-valued Belnap states.
- `GET /api/sessions/{id}/hypotheses`: Retrieve hypothesis ledger.
- `GET /api/sessions/{id}/actions`: Retrieve VOI-ranked candidate actions.
- `GET /api/sessions/{id}/history`: Retrieve timeline snapshots for replay.
- `POST /api/sessions/{id}/reset`: Reset session to step 0.
- `GET /api/dashboard/overview`: Retrieve cross-demo metrics across all 3 environments.
