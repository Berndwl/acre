# ACRE Interactive Prototype Specification

## System Blueprint, REST API Contract, State Schemas, UI Architecture, and Epistemic Provenance

**Target System:** ACRE (*Autonomous Causal-Relational Epistemic System*)  
**Status:** Architecture Frozen for Prototype Development  
**Companion Documents:**
- [docs/acre_frozen_architecture.md](file:///c:/Users/Gebruiker/Documents/playground/docs/acre_frozen_architecture.md)
- [docs/acre_validation_report.md](file:///c:/Users/Gebruiker/Documents/playground/docs/acre_validation_report.md)
- [docs/acre_failure_modes.md](file:///c:/Users/Gebruiker/Documents/playground/docs/acre_failure_modes.md)

---

## 1. Executive Prototype Scope & System Principles

The objective of the next implementation phase is to build a serious, interactive research testbed for human-in-the-loop causal discovery and epistemic troubleshooting.

### Core Principles
1. **Inspectability Over Spectacle:** The interface must expose raw internal representations—hypotheses, 4-valued Belnap states, CMI statistics, and VOI branch calculations—rather than obfuscated natural language summaries.
2. **Strict Operational Boundaries:** The prototype enforces a hard boundary of $N \le 25$ variables to guarantee sub-second ($<200$ ms) interactive response times, as established in the validation report.
3. **Epistemic Integrity & Lexicographic Gating:** No hypothesis may transition to `CAUSALLY_SUPPORTED` on observational correlation alone; active interventional refutation dominates observational weight.
4. **Decoupled Confidence:** Neural scores are displayed as heuristic exploration priorities (Low/Medium/High), strictly separated from 4-valued Belnap truth.

---

## 2. System Architecture & Component Integration

```text
┌────────────────────────────────────────────────────────────────────────────┐
│                              ACRE PROTOTYPE CORE                           │
│                                                                            │
│    Sensory Telemetry ───► Incremental Belnap Reasoner                      │
│                                │             │                             │
│                                ▼             ▼                             │
│                      Belief State (4-Val)   Conflict Detector              │
│                                │                                           │
│                                ▼                                           │
│                      Recurrent GNN Proposer (System E, T=4)                │
│                                │                                           │
│                                ▼                                           │
│                      Hypothesis Ledger (6-State Lifecycle)                 │
│                                │                                           │
│                                ▼                                           │
│                      Causal Gate (System G, CMI + Intervention)            │
│                                │                                           │
│                                ▼                                           │
│                      Value-of-Information Planner                          │
│                                │                                           │
│                                ▼                                           │
│    UI / API ◄─────── Recommended Experiment / Action Selection             │
└────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Structured State Schemas & Data Models

### 3.1. Belnap 4-Valued Belief Representation
```python
class BelnapValue(str, Enum):
    UNKNOWN = "UNKNOWN"    # Lattice Bottom: No evidence
    TRUE = "TRUE"          # Lattice True: Only positive evidence
    FALSE = "FALSE"        # Lattice False: Only negative evidence
    CONFLICT = "CONFLICT"  # Lattice Top: Contradictory evidence
```

### 3.2. Hypothesis Lifecycle States
```python
class HypothesisStatus(str, Enum):
    PROPOSED = "PROPOSED"                       # Surfaced by System E
    TESTING = "TESTING"                         # Currently acquiring data
    CORRELATED_UNVERIFIED = "CORRELATED"        # Statistical correlation passes CMI gate
    CAUSALLY_SUPPORTED = "CAUSALLY_SUPPORTED"   # Interventional validation confirmed
    REJECTED = "REJECTED"                       # Falsified by intervention
    ABSTAINED = "ABSTAINED"                     # Markov equivalence / unidentifiable
```

### 3.3. Core Machine-Readable State Schema
```json
{
  "world_id": "world_it_incident_001",
  "step": 4,
  "budget_total": 20,
  "budget_spent": 7,
  "nodes": [
    {
      "id": "api_latency",
      "name": "API Response Latency",
      "domain": "IT_Infrastructure",
      "belief": "TRUE",
      "provenance": ["obs(api_latency=1, step=0)"]
    },
    {
      "id": "db_pool_saturated",
      "name": "Database Connection Pool Saturation",
      "domain": "IT_Infrastructure",
      "belief": "UNKNOWN",
      "provenance": []
    }
  ],
  "hypotheses": [
    {
      "id": "H101",
      "source": "db_pool_saturated",
      "target": "api_latency",
      "relation_type": "causes",
      "status": "TESTING",
      "exploration_priority": "HIGH",
      "raw_neural_score": 0.72,
      "obs_sample_count": 4,
      "cmi_value": 0.124,
      "interventions_count": 0,
      "provenance": ["proposer_step_1", "cmi_screen_step_3"]
    }
  ],
  "accepted_rules": [],
  "conflicts": [],
  "recommended_action": {
    "action_type": "intervene",
    "target": "db_pool_saturated",
    "value": 1,
    "cost": 5,
    "expected_voi": 1.48,
    "expected_entropy_reduction": 0.85,
    "justification": "Disambiguates H101 from competing hypothesis H102"
  }
}
```

---

## 4. Prototype REST API Contract

The interactive prototype will be served by a high-performance FastAPI service.

### 4.1. Endpoint Summary

| HTTP Method | Route Path | Description |
| :--- | :--- | :--- |
| `POST` | `/worlds` | Create a new active world session (Enforces $N \le 25$) |
| `POST` | `/worlds/{id}/observations` | Feed batch external sensor telemetry into the world |
| `GET` | `/worlds/{id}/graph` | Get discovered causal DAG, confirmed edges, and candidate links |
| `GET` | `/worlds/{id}/beliefs` | Get current 4-valued Belnap epistemic state for all variables |
| `GET` | `/worlds/{id}/hypotheses` | Get full ranked hypothesis ledger with CMI stats and state |
| `GET` | `/worlds/{id}/experiments` | Get ranked candidate actions with expected VOI and costs |
| `POST` | `/worlds/{id}/step` | Execute one full autonomous ACRE cycle (observe $\to$ reason $\to$ plan) |
| `POST` | `/worlds/{id}/experiment` | Execute a user-specified or recommended experiment |
| `GET` | `/worlds/{id}/history` | Get complete chronological provenance and explainability logs |
| `POST` | `/worlds/{id}/reset` | Reset world to initial state with fresh random seed |

---

### 4.2. Detailed Request/Response Payloads

#### `POST /worlds`
- **Request:**
  ```json
  {
    "world_template": "it_infrastructure_incident",
    "custom_variables": ["api_latency", "db_pool", "cache_hit_rate"],
    "max_steps": 25,
    "seed": 42
  }
  ```
- **Validation Guardrail:** Returns `400 Bad Request` if `len(custom_variables) > 25` (Enforces FM-4 scalability boundary).
- **Response:**
  ```json
  {
    "world_id": "world_8f9c1b",
    "status": "INITIALIZED",
    "node_count": 3,
    "interactive_ready": true
  }
  ```

#### `GET /worlds/{id}/experiments`
- **Response:**
  ```json
  {
    "world_id": "world_8f9c1b",
    "available_actions": [
      {
        "action_id": "act_01",
        "action_type": "intervene",
        "target": "db_pool",
        "value": 0,
        "cost": 5,
        "expected_voi": 1.72,
        "entropy_gain": 0.94,
        "target_hypotheses": ["H101", "H104"]
      },
      {
        "action_id": "act_02",
        "action_type": "observe",
        "target": "cache_hit_rate",
        "cost": 1,
        "expected_voi": 0.45,
        "entropy_gain": 0.12,
        "target_hypotheses": ["H105"]
      }
    ],
    "top_recommendation": "act_01"
  }
  ```

#### `POST /worlds/{id}/step`
- **Request:** Empty payload.
- **Response:** Returns updated world state, newly promoted or rejected hypotheses, and the 8-part structured explainability narrative.

---

## 5. User Interface Blueprint

The interface will be implemented as a responsive web dashboard (React / Vite + TailwindCSS + Cytoscape.js for graph rendering).

```text
┌────────────────────────────────────────────────────────────────────────────┐
│ ACRE RESEARCH WORKBENCH | World: it_incident_001 | Budget: 7/20 | T=192ms  │
├────────────────────────────────────────────────────────────────────────────┤
│ WORLD GRAPH (CYTOSCAPE.JS)                                                │
│                                                                            │
│       [cpu_load] ──────(0.12)──────► [db_latency]                          │
│           │                               │                                │
│        (0.02)                          (0.85)                              │
│           ▼                               ▼                                │
│     [cache_miss] ──?──► [db_pool] ──────► [api_latency: TRUE]              │
│                                                                            │
│  Legend: ──► Confirmed Rule (Intervened)  ──?──► Testing  [Node: Belnap]   │
├──────────────────────────┬─────────────────────────────────────────────────┤
│ HYPOTHESIS LEDGER        │ NEXT BEST EXPERIMENT (VOI)                      │
│                          │                                                 │
│ H12 db_pool → api_lat    │ Recommended Action:                             │
│   Status: TESTING        │   intervene(db_pool = 0)                        │
│   Priority: HIGH (0.85)  │ Cost: 5 units | Exp. Info Gain: 1.72            │
│   Obs: 8 | Intv: 0       │ Disambiguates: H12 vs H15                       │
│                          │ Downstream Impacts: 4 unresolved beliefs        │
│ H15 cache → api_lat      │ ┌─────────────────────────────────────────────┐ │
│   Status: CORRELATED     │ │ [ EXECUTE RECOMMENDED ]   [ CHOOSE OTHER ]  │ │
│   Priority: MED (0.54)   │ └─────────────────────────────────────────────┘ │
├──────────────────────────┴─────────────────────────────────────────────────┤
│ STRUCTURED EXPLAINABILITY AUDIT (SECTION 49 PROTOCOL)                      │
│                                                                            │
│ WHAT I OBSERVED: api_latency rose to 1. cpu_load remained at 0.             │
│ WHAT I CURRENTLY KNOW: 1 operational causal rule. 3 confirmed beliefs.     │
│ WHAT I SUSPECT: db_pool is driving api_latency (Hypothesis H12).           │
│ WHY I SUSPECT IT: Recurrent proposer contextual match; correlation r=0.88. │
│ WHAT I CANNOT YET DETERMINE: Whether db_pool is cause or common effect.    │
│ WHAT TEST WOULD BE MOST USEFUL NEXT: intervene(db_pool = 0).               │
│ WHY THAT TEST HAS HIGH VALUE: High entropy reduction; breaks confounder.   │
│ WHAT CHANGED AFTER THE TEST: Pending user execution.                       │
└────────────────────────────────────────────────────────────────────────────┘
```

---

## 6. Structured Explainability Protocol (Section 49 Implementation)

Every autonomous discovery step generates an immutable explainability record conforming to the 8-part narrative. This narrative is generated directly from machine-readable state variables:

```python
@dataclass
class StructuredExplanation:
    what_i_observed: str
    what_i_currently_know: str
    what_i_suspect: str
    why_i_suspect_it: str
    what_i_cannot_yet_determine: str
    what_test_would_be_most_useful_next: str
    why_that_test_has_high_information_value: str
    what_changed_after_the_test: str

    def to_markdown(self) -> str:
        return f"""
### Epistemic Cycle Summary
- **WHAT I OBSERVED:** {self.what_i_observed}
- **WHAT I CURRENTLY KNOW:** {self.what_i_currently_know}
- **WHAT I SUSPECT:** {self.what_i_suspect}
- **WHY I SUSPECT IT:** {self.why_i_suspect_it}
- **WHAT I CANNOT YET DETERMINE:** {self.what_i_cannot_yet_determine}
- **WHAT TEST WOULD BE MOST USEFUL NEXT:** {self.what_test_would_be_most_useful_next}
- **WHY THAT TEST HAS HIGH INFORMATION VALUE:** {self.why_that_test_has_high_information_value}
- **WHAT CHANGED AFTER THE TEST:** {self.what_changed_after_the_test}
        """.strip()
```

---

## 7. Provenance & Epistemic Audit Trail

To satisfy Section 50 of the validation mandate, every piece of knowledge displayed in the prototype must maintain bidirectional provenance pointers:

```text
Belief State: api_latency = TRUE
 └── Derived By: Incremental Belnap Reasoner (Rule: db_pool_saturated -> api_latency)
      ├── Rule ID: R104
      │    ├── Promoted At: Step 5
      │    ├── Causal Gate: CMI = 0.182 (P < 0.01)
      │    ├── Interventional Validation: do(db_pool=1) => delta = 0.88 (N=3)
      │    └── Original Hypothesis: H12 (System E Proposer, Step 1)
      └── Premise Belief: db_pool_saturated = TRUE
           └── Direct Telemetry: Sensor Reading at Step 4 (obs_id: telemetry_0921)
```

If any premise is retracted or falsified, the Belnap closure automatically prunes all child beliefs and logs the retraction in the history audit.

---

## 8. Prototype Deployment Boundaries & Guardrails

The interactive prototype must strictly enforce the following constraints in its API middleware:

1. **Node Limit Ceiling:** Maximum 25 variables per active world session ($N \le 25$).
2. **Action Cost Budget:** Every session enforces an action budget (default: 20 actions) to force the VOI planner to optimize diagnostic value.
3. **Intervention Requirement:** No edge is rendered as a solid confirmed arrow without at least one interventional confirmation.
4. **Decoupled Confidence Presentation:** Confidence percentages are restricted to tooltips labeled *"Neural Proposer Priority Score"*; the primary ledger displays categorical priority tags (`LOW`, `MEDIUM`, `HIGH`).
5. **Conflict Highlighting:** Variables with Belnap state `CONFLICT` are rendered in flashing warning borders with an explicit *"Contradiction Detected"* badge.
