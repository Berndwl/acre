# Local AI Hub: CR-LDT V5 Deployment & Operations Guide

This guide provides instructions for running, testing, and integrating the **CR-LDT V5 Persistent World Model Subsystem** within a Local AI Hub deployment.

---

## 1. Quick Start

### 1.1 Start the Local AI Hub Service
From the repository root (`c:\Users\Gebruiker\Documents\playground`), run:

```bash
uvicorn src.playground.app:app --host 0.0.0.0 --port 8000 --reload
```

The service will:
1. Detect CUDA GPU (NVIDIA RTX 5070 Ti) or CPU.
2. Load pre-cached Qwen entity embeddings.
3. Load the CR-LDT V4.1 reasoning checkpoint.
4. Mount the interactive HTML dashboard and Swagger API.

### 1.2 Access the Interfaces
- **Interactive Graphical Dashboard:** [http://localhost:8000/](http://localhost:8000/) or [http://localhost:8000/playground](http://localhost:8000/playground)
- **Interactive Swagger REST API:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **Health Check & VRAM Monitor:** [http://localhost:8000/health](http://localhost:8000/health)

---

## 2. Interactive Graphical Dashboard Walk-Through

The dashboard provides a dual-view interface:

### 2.1 View Switcher
- **`V5: Local AI Hub World Timeline`**: Inspect persistent state, advance time, step through scenarios, and observe emergent deductions with "WHY NOW?" provenance.
- **`V4.1: Static Natural Language Deduction`**: Test single-prompt end-to-end deduction from arbitrary raw sentences.

### 2.2 V5 Timeline Controls
1. **Benchmark Scenario Selector:** Choose between Scenarios A through H.
2. **`▶ Run Full Scenario`**: Resets world and executes all events in sequence, displaying the final state.
3. **`⏭ Step Next Event`**: Ingests one event at a time, allowing you to observe how beliefs change as new evidence arrives.
4. **`↺ Reset World`**: Resets the clock to `2026-10-01T09:00:00` and clears all observations, beliefs, and actions.

### 2.3 Three-Column Emergent World View
- **Column 1 (Arriving Event Timeline):** Displays each event with its sequential ID (`#evt_001`), timestamp, provenance badge (`CALENDAR`, `PREFERENCE`, `DEVICE`, etc.), and delta badges (`+1 beliefs`, `+1 ACTION`).
- **Column 2 (Persistent World Beliefs):** Lists all active entities with 4-valued badges (`TRUE`, `FALSE`, `UNKNOWN`, `CONFLICT`) and backward proof trees.
- **Column 3 (Proactive Action Candidates):** Displays candidate actions with policy decisions (`SURFACE`, `ASK`, `BLOCK`) and the highlighted **"WHY NOW?"** callout explaining which specific event completed the preconditions.

---

## 3. REST API Reference

### 3.1 Incremental Event Ingestion: `POST /world/events`
Append a new observation or rule to the world:

```json
POST /world/events
{
  "timestamp": "2026-10-01T09:00:00",
  "source": "CALENDAR",
  "text": "Plastic collection is tomorrow.",
  "is_rule": false
}
```

**Response (`EventDeltaRecord`):**
```json
{
  "event_id": "evt_001",
  "timestamp": "2026-10-01T09:00:00",
  "source": "CALENDAR",
  "text": "Plastic collection is tomorrow.",
  "new_entities": ["plastic_collection_tomorrow"],
  "new_beliefs": [{"entity": "plastic_collection_tomorrow", "state": "TRUE"}],
  "changed_beliefs": [],
  "new_derived_beliefs": [],
  "new_action_candidates": [],
  "reasoning_iterations": 1,
  "fixed_point_reached": true
}
```

### 3.2 Full World Inspection: `GET /world`
Returns a complete snapshot of all active entities, observations, beliefs, rules, action candidates, and the simulated world clock.

### 3.3 Beliefs & Proofs: `GET /world/beliefs`
Returns current belief states and proof summaries:

```json
{
  "plastic_reminder_relevant": {
    "entity": "plastic_reminder_relevant",
    "state": "TRUE",
    "viability": 1.0,
    "is_evidence": false,
    "source_observation_ids": [],
    "last_updated": "2026-10-01T19:00:00",
    "proof_summary": "Derived via Rule: plastic_reminder_relevant from [plastic_collection_tomorrow=TRUE, wants_reminder=TRUE, reminder_not_sent=TRUE]"
  }
}
```

### 3.4 Action Candidates: `GET /world/actions`
Returns all proposed action candidates and their deterministic policy decisions:

```json
[
  {
    "id": "act_001",
    "action_type": "REMINDER",
    "subject": "plastic_reminder_relevant",
    "required_belief": "TRUE",
    "decision": "SURFACE",
    "reason": "Proactive notification authorized for REMINDER on plastic_reminder_relevant.",
    "why_now": "Candidate became relevant at 2026-10-01T19:00:00 because Event #evt_004 ('A plastic collection reminder has not been sent.') completed antecedent set: [plastic_collection_tomorrow = TRUE AND wants_reminder = TRUE AND reminder_not_sent = TRUE].",
    "proof_summary": "Derived via Rule: plastic_reminder_relevant",
    "triggering_event_id": "evt_004",
    "timestamp": "2026-10-01T19:00:00"
  }
]
```

### 3.5 Simulated World Clock: `POST /world/time`
```json
POST /world/time
{
  "time": "2026-10-01T19:00:00"
}
```

### 3.6 Reset World State: `POST /world/reset` or `DELETE /world`
Clears in-memory working memory for clean experimentation.

### 3.7 Benchmark Scenario Execution: `POST /world/scenarios/{name}/run`
Executes an entire scenario (`A` through `H`) and returns evaluation metrics and the timeline.

---

## 4. Safety Guardrails & Zero Autonomous Tool Execution

The Local AI Hub enforces strict safety principles:
1. **No External Tool Calls:** Under no circumstance does CR-LDT or the world engine trigger external APIs, send emails, or actuate smart-home devices.
2. **Deterministic Gating:** Actions are classified as `SURFACE` (informational suggestions), `ASK` (require explicit user confirmation), or `BLOCK` (prohibited actions or ungrounded states).
3. **Epistemic Lockdown:** If any prerequisite belief is `UNKNOWN` or `CONFLICT`, the policy engine deterministically overrides the decision to `BLOCK`.
