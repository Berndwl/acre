# ACRE Live Benchmark Arena

## 1. System Overview & Purpose

The **ACRE Live Benchmark Arena** (`/acre/arena`) is an interactive, browser-based research and debugging instrument built on top of the frozen ACRE architecture and the Pre-Minecraft benchmark suite. 

Unlike static benchmark CSV exporters or summary dashboards, the Arena allows researchers to watch the complete active epistemic loop execute live:
$$\text{Observe} \to \text{What do I know?} \to \text{What don't I know?} \to \text{What do I suspect?} \to \text{What should I test?} \to \text{Action} \to \text{Result} \to \text{Update Knowledge} \to \text{Learn Mechanic} \to \text{Create/Reuse Skill} \to \text{Avoid Qwen}$$

### Key Architectural Invariants
1. **Zero Fake Demos**: The Arena consumes the exact canonical environments (`MastermindEnvironment`, `BattleshipEnvironment`, `MinesweeperEnvironment`, `HiddenConstraintEnvironment`, `ProceduralWorldEnvironment`) and agents (`Systems A through H`).
2. **Canonical State Fidelity**: Decisions, Value of Information (VOI), hypothesis pruning, and skill compilations are computed by the underlying Python engines, not simulated in frontend Javascript.
3. **Strict Epistemic Isolation**: Ground-truth simulators encapsulate secret targets; the agent context receives only `public_state()`. Oracle information is accessible in Developer Mode only behind an explicit confirmation toggle.
4. **Independent Arena Storage**: Live experimentation in the Arena operates in dedicated session containers and never corrupts or overwrites canonical benchmark results in `results/pre_minecraft/`.

---

## 2. Routes & API Endpoints

### 2.1 User-Facing Browser Routes
- `/acre/arena`: Primary single-page application research interface.
- `/acre`: ACRE Lab (includes navigation link: *Live Arena*).
- `/acre/learning`: Pre-Minecraft Learning Hub (includes navigation link: *Live Arena*).

### 2.2 REST API Specification (`/api/arena`)

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/arena/sessions` | Creates an Arena session with specified environment, agent, seed, mode, and optional compare agent. |
| `GET` | `/api/arena/sessions/{id}` | Fetches complete current state JSON (`developer_mode` and `reveal_oracle` query params). |
| `POST` | `/api/arena/sessions/{id}/step` | Advances the simulation by exactly one agent decision-action-observation cycle. |
| `POST` | `/api/arena/sessions/{id}/reset` | Resets the environment; preserves `PersistentWorldModel` & `SkillStore` if `keep_knowledge=True`. |
| `POST` | `/api/arena/sessions/{id}/replay` | Resets to start and preps deterministic playback of the recorded action trace. |
| `POST` | `/api/arena/sessions/{id}/human_action` | Executes an explicit human intervention and compares it with ACRE's policy. |
| `GET` | `/api/arena/presets` | Lists available curated demonstration presets. |

---

## 3. State Model & Serialization

Every step returns a unified, structured JSON payload:

```json
{
  "session_id": "arena_a1b2c3d4",
  "env_type": "procedural",
  "agent_type": "qwen_acre_skills",
  "compare_agent_type": null,
  "episode": {
    "number": 1,
    "seed": 42,
    "is_goal_achieved": false,
    "steps": 5,
    "max_steps": 30,
    "persistent_memory": false
  },
  "game_state": {
    "current_location": "loc_2",
    "inventory": {"item_0": 2, "item_1": 1}
  },
  "agent_state": {
    "name": "Qwen+ACRE+Skills (Full)",
    "steps_taken": 5,
    "total_cost": 5.0,
    "is_solved": false
  },
  "acre_state": {
    "goal": "Acquire item_4 (Smelted Ingot)",
    "what_i_know": ["gather(loc_0) -> +1 item_0", "gather(loc_1) -> +1 item_1"],
    "what_i_suspect": ["mech_craft: craft_tool at loc_2 -> item_2"],
    "what_i_dont_know": ["Recipe details for item_2", "Mining tools for loc_3"],
    "conflicts": [],
    "next_action": {"action_type": "craft_tool", "target": "loc_2"},
    "why_this_action": "Progressive backward goal induction toward item_4"
  },
  "knowledge": {
    "verified_mechanics": [...],
    "hypothesized_mechanics": [...],
    "contradicted_mechanics": [...],
    "graph_nodes": [...],
    "graph_edges": [...]
  },
  "skills": {
    "candidates": [...],
    "repeated_success": [...],
    "validated": [...],
    "reusable": [...],
    "invalidated": [...]
  },
  "decision": {
    "action": {"action_type": "craft_tool", "target": "loc_2"},
    "source": "VOI",
    "rationale": "High expected information gain",
    "skill_id": null
  },
  "qwen": {
    "status": "AVOIDED",
    "reason": "",
    "avoided_reason": "Existing world knowledge sufficient; no novelty detected",
    "total_calls": 2,
    "total_tokens": 360,
    "context_n": 12
  },
  "metrics": {
    "step": 5,
    "max_steps": 30,
    "goal_progress": 0.17,
    "qwen_calls": 2,
    "known_mechanics": 2,
    "active_hypotheses": 1,
    "reusable_skills": 0,
    "total_cost": 5.0
  },
  "events": [...]
}
```

---

## 4. Key Interactive Modes

### 4.1 Single-Step Execution & Deterministic Replay
- **`STEP`**: Advances exactly one decision-action-observation cycle.
- **`PLAY / PAUSE`**: Autonomous execution with configurable playback speed ($0.25\times, 0.5\times, 1\times, 2\times, 4\times, \text{Instant}$).
- **`Replay Exact Run`**: The session preserves the precise `action_history` trace. Stepping backward or reloading resets the simulator to the identical initial seed and steps through the recorded trace.

### 4.2 Fresh vs. Persistent Reset
- **Fresh Reset (`keep_knowledge=False`)**: Resets the environment and completely wipes learned mechanics, skills, and event memories.
- **Reset World — Keep Learned Knowledge (`keep_knowledge=True`)**: Resets the environment to start a new episode, but retains the `PersistentWorldModel` and `SkillStore`. In Episode 2+, the agent immediately recognizes previously verified locations and executes compiled skills with zero LLM calls.

### 4.3 Side-by-Side Compare Mode
Allows pitting two distinct agents against each other on identical environment seeds:
- Example: **System F (Qwen + ACRE + Skills)** vs. **System B (Qwen-Only)**.
- Both agents receive identical initial states.
- **Decision Divergence Alert**: Highlights the exact step where agent policies diverge (e.g. System F selects a compiled procedural skill while System B queries Qwen).

### 4.4 World Shift & Self-Healing Demo
Simulates an abrupt environmental shift at Episode 31:
1. Tool crafting recipe changes from $1\times\text{wood}$ to $2\times\text{wood}$.
2. Executing `skill_craft_tool_v1` fails.
3. `PersistentWorldModel.record_feedback` detects `MODEL_MISMATCH`.
4. `skill_craft_tool_v1` is visually crossed out and marked `INVALIDATED`.
5. The `NoveltyDetector` triggers a `RECOVERY` call to Qwen.
6. Qwen proposes the updated recipe ($2\times\text{wood}$).
7. ACRE tests the new recipe, verifies it, compiles `skill_craft_tool_v2`, and restores autonomous execution.

### 4.5 Developer Mode & Epistemic Explanations
- **Explain Drawer**: Displays structured decision rationale (What I observed, What I know, What I suspect, Action selected, Expected information value, What could change my belief).
- **Qwen Prompt Inspector**: Displays the exact compact JSON payload ($N \le 25$), token counts, and generation latency.
- **Ground Truth Reveal**: Kept behind an explicit confirmation toggle so standard testing remains untainted by oracle leaks.
