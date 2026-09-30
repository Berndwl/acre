# Epistemic NPC World: Multi-Agent Beliefs, Provenance, and Curiosity

## Individual Mental Models, Rumour Diffusion, and Epistemic Conflict Without Global Truth

**Environment:** Epistemic NPC World (`src/acre/environments/npc_world/`)  
**Domain:** Multi-Agent Epistemics, Social Investigation, and Rumour Diffusion  
**Core Question:** Can individual autonomous agents maintain genuinely separate, imperfect world models and investigate rationally driven by curiosity?  

---

## 1. Core Principle: No Global Omniscient State

In standard game engines and multi-agent simulations, NPCs typically share a single global state (e.g. an omniscient blackboard or world state object). If a player steals an item or triggers an alarm, NPCs either receive instant psychic knowledge or query a global event bus.

**Epistemic NPC World completely rejects the global truth assumption.**

```text
                           TRUE WORLD SIMULATOR
                       (Hidden, Inaccessible to Agents)
                                     │
                 ┌───────────────────┼───────────────────┐
                 │                   │                   │
                 ▼                   ▼                   ▼
            ALICE MODEL          BOB MODEL         CHARLIE MODEL
         (Private Lattice)   (Private Lattice)   (Private Lattice)
         - Saw open door     - Saw Charlie       - Heard delivery
         - Suspects Charlie  - Suspects nobody   - Suspects Bob
         - Conflicts: 0      - Conflicts: 0      - Conflicts: 1
```

Each NPC maintains its own independent `NPCWorldModel` (`src/acre/environments/npc_world/model.py`):
1. **Private Observations:** An event witnessed by Alice is completely unknown to Bob unless Alice explicitly communicates it to him.
2. **Provenance-Aware Evidence:** Alice seeing an open door is not epistemically equivalent to Bob telling Alice that the door was open.
3. **Subjective Epistemic Conflicts:** Contradictions exist only in the mind of the agent that received conflicting testimony or sensor readings.
4. **Epistemic Curiosity:** ACRE VOI determines what an NPC investigates next based on which test will resolve the most ambiguity in its own private ledger.

---

## 2. Provenance Chains & Rumour Diffusion

Information propagates through physical speech and message passing. When a proposition spreads from character to character, ACRE tracks its complete provenance lineage:

```text
Diana
  │  Direct Observation (Saw keycard swipe at 20:55, Hop = 0, Trust = VERY_HIGH)
  ▼
Alice
  │  Testimony (Diana told Alice at 21:05, Hop = 1, Trust = HIGH)
  ▼
Charlie
  │  Rumour (Alice relayed to Charlie at 21:10, Hop = 2, Trust = MEDIUM)
  ▼
Bob
     Rumour (Charlie whispered to Bob at 21:15, Hop = 3, Trust = LOW)
```

If Bob later queries the digital access terminal directly, the resulting direct observation overrides the hearsay chain, demonstrating sound belief revision.

---

## 3. Resolving Epistemic Contradictions via Belnap $\top$ (`CONFLICT`)

When two reputable sources provide directly contradictory information, classical reasoning collapses into absurdity (principle of explosion, *ex falso quodlibet*).
ACRE's 4-valued Belnap reasoner absorbs contradictions gracefully:

```text
Testimony 1: Bob says Charlie was at home (Charlie_Present = FALSE)
Testimony 2: Security Camera shows Charlie in warehouse (Charlie_Present = TRUE)

                                ↓
                     BELNAP LATTICE JOIN
                                ↓

                Belief(Charlie_Present) = CONFLICT
```

The NPC does not arbitrarily choose one testimony or average them into a probability. It tags the proposition as `CONFLICT` and uses VOI to recommend a decisive disambiguation action (e.g., checking timestamped digital logs).

---

## 4. Built-In Scenario: The Missing Package

### 4.1. Characters & Roles
- **Alice:** Security Officer stationed in the Office.
- **Bob:** Logistics Specialist wandering the Hallway.
- **Charlie:** Warehouse Clerk working in the Warehouse.
- **Diana:** Systems Administrator stationed near the Parking Lot.

### 4.2. Ground Truth Event Timeline (Hidden from NPCs)
- `20:55`: Bob swiped keycard to enter the Warehouse.
- `20:58`: Charlie walked through the Hallway carrying delivery paperwork.
- `21:00`: Warehouse door found unlocked and open.
- `21:02`: Bob carried the quantum processor package to the trunk of a car in the Parking Lot.

### 4.3. Emergent Investigation
- **Initial State:**
  - Alice saw the open door; knows nothing about who entered.
  - Bob saw Charlie in the hallway; deflects suspicion onto Charlie.
  - Charlie heard delivery trucks arriving; suspects logistics staff.
  - Diana holds the electronic access log but doesn't know the package is missing.
- **Investigation Flow:**
  - Alice asks Bob $\to$ learns Charlie was nearby. Alice suspects Charlie.
  - Alice's VOI planner evaluates actions: asking Charlie vs checking digital logs.
  - Inspecting the digital log has higher VOI because it provides non-repudiable proof.
  - Alice inspects the log $\to$ discovers Bob's keycard entry at 20:55.
  - Alice immediately revises her hypothesis ledger, demoting Charlie and suspecting Bob.

---

## 5. Built-In Presets

1. **Missing Package:** Standard multi-agent investigation with competing suspects and access logs.
2. **Conflicting Witnesses:** Camera feed disagrees with witness testimony, triggering Belnap `CONFLICT`.
3. **Rumour Chain:** Multi-hop diffusion of server room alarm status across all four characters.
4. **False Accusation:** Strong circumstantial evidence initially implicating Charlie until physical evidence clears him.
5. **Hidden Witness:** Diana silently witnessed Bob hiding the package; NPCs must interview Diana to solve the mystery.

---

## 6. Developer Inspect Mode: "Show True World"

In the UI, developers can toggle `SHOW TRUE WORLD` to display actual ground truth side-by-side with an NPC's private beliefs. This makes epistemic divergence immediately inspectable without leaking truth to the agents.
