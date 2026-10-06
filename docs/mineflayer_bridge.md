# Mineflayer Bridge Specification & IPC Protocol

## 1. Overview & Ecosystem Pinning

The Mineflayer Bridge provides bidirectional communication between Python ACRE reasoning agents and a Node.js process controlling a Mineflayer bot.

Pinned dependency versions in `mineflayer_bridge/package.json`:
- `minecraft`: 1.20.2
- `mineflayer`: 4.20.1
- `mineflayer-pathfinder`: 2.4.5
- `prismarine-block`: 1.17.1
- `prismarine-item`: 1.13.0
- `prismarine-recipe`: 1.4.0

---

## 2. IPC Wire Protocol (NDJSON over stdio)

Communication uses line-delimited JSON (NDJSON) over standard input/output with request-response ID correlation.

### Message Commands

#### 1. `RESET`
Initializes scenario layout and bot state.
```json
{"id": 1, "type": "RESET", "seed": 42, "scenario": {"scenario_id": "mf_sem_wood_gather", "blocks": [...]}}
```
**Response**:
```json
{"id": 1, "status": "RESET_OK", "state": {"position": {"x": 0.0, "y": 64.0, "z": 0.0}, "health": 20.0, ...}}
```

#### 2. `EXECUTE_ACTION`
Executes high-level action (`MINE`, `CRAFT_ATTEMPT`, `PLACE`, `MOVE_TO`, `OBSERVE_REGION`).
```json
{"id": 2, "type": "EXECUTE_ACTION", "action": "MINE", "params": {"block": "oak_log", "x": 2, "y": 64, "z": 0}}
```
**Response**:
```json
{
  "id": 2,
  "status": "ACTION_COMPLETED",
  "action": "MINE",
  "outcome": {
    "success": true,
    "block": "oak_log",
    "drop": "oak_log",
    "low_level_actions": 27,
    "low_level_breakdown": {
      "movement_nodes": 6,
      "jumps": 0,
      "dig_ticks": 20,
      "pickups": 1
    }
  },
  "state": {...}
}
```

#### 3. `INJECT_WORLD_SHIFT`
Injects runtime mutation into world dynamics.
```json
{
  "id": 3,
  "type": "INJECT_WORLD_SHIFT",
  "shiftType": "DROP_SUBSTITUTION",
  "payload": {"target_block": "oak_log", "new_drop": "acacia_planks"}
}
```

---

## 3. Fallback Deterministic Simulator

When running headless or in testing environments without an external server, `InProcessVoxelSimulator` (`src/acre/benchmarks/domains/mineflayer/bridge_client.py`) provides 100% API parity with identical physics, block hardness calculations, inventory slots, and recipe requirements.
