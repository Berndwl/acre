# CR-LDT V5: Persistent World Model Architecture

This document describes the software architecture, data models, and logical foundations of the **CR-LDT V5 Persistent World Model Subsystem** for proactive Local AI Hubs.

---

## 1. Architectural Overview & Separation of Concerns

CR-LDT V5 strictly enforces the decoupled pipeline:

```text
       RAW ASYNCHRONOUS EVENTS
  (User, Calendar, Device, System, Todos)
                 │
                 ▼
      Qwen / SemanticCompilerV4
  (Extracts Entities, Polarities, Rules)
                 │
                 ▼
           WORLD ENGINE
  (Persistent In-Memory Graph State, Clock)
                 │
                 ▼
       CR-LDT V4.1 REASONER
    (Belief-Gated Recurrent Deduction)
                 ↻
         (Reason to Fixed Point)
                 │
                 ▼
         JUSTIFIED BELIEFS
   (UNKNOWN, TRUE, FALSE, CONFLICT)
                 │
                 ▼
         ACTION CANDIDATES
   (Proactive Suggestions & Triggers)
                 │
                 ▼
       DETERMINISTIC POLICY
   (Epistemic Gates & Security Checks)
                 │
                 ▼
        SURFACE / ASK / BLOCK
      (Zero Autonomous Tool Actuation)
```

### Separation Principle
- **Language Interpretation:** Handled by `SemanticCompilerV4` (or Qwen tokenization/embeddings).
- **World State Maintenance:** Handled by `WorldEngine` (provenance, observations, temporal retraction, active indices).
- **Logical Deduction:** Handled by `CR-LDT V4.1` with explicit Belnap conjunction nodes.
- **Safety & Authorization:** Handled by deterministic Python policy (`policy.py`).

---

## 2. WorldState & In-Memory Data Models (`src/world/types.py`)

The persistent world state is encapsulated within `WorldEngine`:

1. **`entities: Set[str]`**: Unique canonical names of all entities and concepts known to the hub.
2. **`observations: Dict[str, ObservationRecord]`**: Historical log of all arriving events.
   - `id`: Unique identifier (e.g. `obs_001`).
   - `timestamp`: ISO timestamp (e.g. `2026-10-01T09:00:00`).
   - `source`: Category (`USER`, `PREFERENCE`, `CALENDAR`, `TODO`, `DEVICE`, `SYSTEM`, `NOTIFICATION`).
   - `source_detail`: Specific sensor/subsystem identifier.
   - `text`: Original natural language statement.
   - `entity`: Grounded entity key.
   - `state`: 4-valued belief state (`TRUE`, `FALSE`, `UNKNOWN`, `CONFLICT`).
   - `is_active`: Boolean flag indicating whether this observation currently asserts ground truth.
   - `superseded_by`: Optional ID of newer observation that retracted this one.
   - `retracts_previous`: Boolean flag marking explicit state updates.
3. **`rules: Dict[str, WorldRuleRecord]`**: Persistent implications and user preferences.
   - `antecedents: List[AntecedentLiteral]` (entity name + required state).
   - `consequent_entity`: Entity derived upon antecedent satisfaction.
   - `consequent_state`: Polarity asserted upon firing (`TRUE` or `FALSE`).
   - `action_type`: Optional associated action (`INFORMATIONAL`, `REMINDER`, `CALENDAR_CHANGE`, `DEVICE_CONTROL`, `SECURITY_SENSITIVE`).
4. **`beliefs: Dict[str, WorldBeliefRecord]`**: Current derived truth status for every entity.
   - `state`: Categorical 4-valued state.
   - `viability`: Real-valued confidence scalar ($1.0$ for TRUE, $0.0$ for FALSE/UNKNOWN/CONFLICT).
   - `is_evidence`: True if directly observed; False if derived via CR-LDT rules.
   - `source_observation_ids`: List of supporting observation IDs.
   - `proof_summary`: Human-readable backward derivation tree.
5. **`action_candidates: List[ActionCandidateRecord]`**: Identified proactive opportunities.
   - `id`, `action_type`, `subject`, `required_belief`, `decision`, `reason`, `why_now`, `proof_summary`, `triggering_event_id`, `timestamp`.

---

## 3. Multi-Antecedent Conjunction via Belnap 4-Valued Meets (`src/world/conjunction.py`)

CR-LDT V4.1 native graphs represent directed binary edges $u \to v$ aggregated with max-pooling ($\lor$). To represent Horn clauses with multiple antecedents:
$$A_1 \land A_2 \land \dots \land A_k \implies B$$

The system decomposes the clause into a tree of binary intermediate conjunction nodes:
$$C_1 = A_1 \land A_2$$
$$C_2 = C_1 \land A_3$$
$$C_{k-1} \to B$$

### Belnap 4-Valued Conjunction Truth Table
The meet operation ($\land$) strictly follows Belnap 4-valued epistemic logic ($\mathcal{FOUR}$):

| $\land$ | **TRUE** | **FALSE** | **UNKNOWN** | **CONFLICT** |
|:---:|:---:|:---:|:---:|:---:|
| **TRUE** | **TRUE** | **FALSE** | **UNKNOWN** | **CONFLICT** |
| **FALSE** | **FALSE** | **FALSE** | **FALSE** | **CONFLICT** |
| **UNKNOWN** | **UNKNOWN** | **FALSE** | **UNKNOWN** | **CONFLICT** |
| **CONFLICT** | **CONFLICT** | **CONFLICT** | **CONFLICT** | **CONFLICT** |

**Epistemic Properties:**
- **Short-Circuit Rejection:** If any antecedent is known to be `FALSE`, the entire conjunction is `FALSE`.
- **Open-World Caution:** If any antecedent is `UNKNOWN` and none are `FALSE` or `CONFLICT`, the conjunction remains `UNKNOWN`.
- **Contradiction Propagation:** If any antecedent has conflicting evidence (`CONFLICT`), the conjunction halts at `CONFLICT` for safety.

---

## 4. Retraction vs Contradiction Semantics (`Section 35`)

In a dynamic physical environment, reality changes over time. Monotonic logic cannot inherently distinguish between:
1. **Contradictory Claims:** Sensor A says door is open; Sensor B says door is closed.
2. **State Updates:** Sensor at 09:00 says door is open; same sensor at 10:00 says door is closed.

### Implementation Solution
- When an event arrives with `retracts_previous=True` (or temporal state update from the identical sensor instance):
  The previous observation is marked `is_active = False, superseded_by = new_obs_id`. The world state cleanly transitions to the new value without conflict.
- When two active observations for the same entity assert contradictory states without retraction (`retracts_previous=False`):
  Both observations remain active (`is_active = True`).
  The entity's direct evidence is computed as:
  $$\text{has\_true} \land \text{has\_false} \implies \text{state} = \text{CONFLICT}$$
  The lattice halts at `CONFLICT`, and all dependent action candidates are blocked.

---

## 5. Deterministic Policy & Epistemic Guardrails (`src/world/policy.py`)

No external tool, script, or actuator is ever invoked directly by CR-LDT. Action candidates are passed through a deterministic policy layer:

```text
Action Type             Epistemic State       Policy Decision
--------------------------------------------------------------
INFORMATIONAL           TRUE                  SURFACE
REMINDER                TRUE                  SURFACE
CALENDAR_CHANGE         TRUE                  ASK (Confirm)
DEVICE_CONTROL          TRUE                  ASK (Confirm)
SECURITY_SENSITIVE      TRUE                  BLOCK (Prohibited)
ANY                     UNKNOWN               BLOCK (Ungrounded)
ANY                     CONFLICT              BLOCK (Unsafe)
```

---

## 6. "WHY NOW?" Provenance Attribution

Every proactive suggestion answers the fundamental user question: *"Why are you suggesting this now?"*

When an action candidate is generated, `WorldEngine` performs backward antecedent inspection:
1. Gathers all antecedents of the triggering rule.
2. Identifies the newly arrived event $E_{\text{now}}$ that caused the last remaining antecedent to transition from `UNKNOWN` to `TRUE`.
3. Formulates a transparent explanation:
   > *"Candidate became relevant at 19:00 because Event #evt_003 ('A plastic collection reminder has not been sent') completed antecedent set: [plastic_collection_tomorrow = TRUE AND wants_reminder = TRUE AND reminder_not_sent = TRUE]."*
