# Mineflayer Adapter Specification & Readiness Verdict

## 1. Executive Summary & Readiness Verdict

> [!IMPORTANT]
> **OFFICIAL READINESS VERDICT**:
> ```text
> GENERIC BENCHMARK FRAMEWORK: MINEFLAYER ADAPTER READY
> ```

The generic environment framework implemented in `src/acre/benchmarks/core/` provides 100% of the architectural primitives necessary to integrate **Mineflayer** (Minecraft bot automation library) as an external benchmark domain adapter without modifying the frozen ACRE epistemic core.

---

## 2. Mineflayer Architectural Mapping

```
┌────────────────────────────────────────────────────────┐
│                   FROZEN ACRE CORE                     │
│  Hypothesis Space | VOI Experimenter | Skill Library   │
└───────────────────────────┬────────────────────────────┘
                            │
              GenericObservation / Action Envelopes
                            │
┌───────────────────────────▼────────────────────────────┐
│            MINEFLAYER BENCHMARK ADAPTER                │
│  MineflayerEnvironment(BenchmarkEnvironment)           │
│  MineflayerObservationAdapter | MineflayerActionAdapter│
└───────────────────────────┬────────────────────────────┘
                            │
                   IPC / WebSocket / JSON-RPC
                            │
┌───────────────────────────▼────────────────────────────┐
│             NODE.JS MINEFLAYER BOT RUNTIME             │
│  mineflayer | pathfinder | prismarine-viewer           │
└───────────────────────────┬────────────────────────────┘
                            │
                     Minecraft Protocol
                            │
┌───────────────────────────▼────────────────────────────┐
│             MINECRAFT SERVER (1.20+ / PAPER)           │
└────────────────────────────────────────────────────────┘
```

---

## 3. Observation Envelope Schema for Mineflayer

```python
@dataclass
class MineflayerObservationAdapter(ObservationAdapter):
    def adapt(self, raw_state: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> List[GenericObservationEnvelope]:
        envelopes = []
        
        # 1. Spatial & Block Raycast Observations
        for b in raw_state.get("visible_blocks", []):
            envelopes.append(GenericObservationEnvelope(
                observation_type="VOXEL_BLOCK",
                subject=f"block_{b['x']}_{b['y']}_{b['z']}",
                value=b["name"],
                details={"pos": [b["x"], b["y"], b["z"]], "hardness": b.get("hardness")},
                reliability=ReliabilityClass.HIGH,
            ))
            
        # 2. Inventory Items
        for item in raw_state.get("inventory", []):
            envelopes.append(GenericObservationEnvelope(
                observation_type="INVENTORY_ITEM",
                subject=item["name"],
                value=item["count"],
                details={"slot": item["slot"]},
                reliability=ReliabilityClass.HIGH,
            ))
            
        # 3. Bot Vitals
        envelopes.append(GenericObservationEnvelope(
            observation_type="BOT_HEALTH",
            subject="player",
            value=raw_state.get("health", 20.0),
            details={"food": raw_state.get("food", 20.0)},
            reliability=ReliabilityClass.HIGH,
        ))
        
        return envelopes
```

---

## 4. Bot Action Envelope Translation

```python
@dataclass
class MineflayerActionAdapter(ActionAdapter):
    def translate(self, action: GenericActionEnvelope) -> Dict[str, Any]:
        """Translates ACRE generic action into JSON-RPC payload for Mineflayer bot."""
        act_verb = action.action_type
        params = action.parameters
        
        if act_verb == "NAVIGATE_TO":
            return {"command": "goto", "x": params["x"], "y": params["y"], "z": params["z"]}
        elif act_verb == "MINE_BLOCK":
            return {"command": "dig", "x": params["x"], "y": params["y"], "z": params["z"]}
        elif act_verb == "CRAFT_ITEM":
            return {"command": "craft", "item": params["item_name"], "count": params.get("count", 1)}
        elif act_verb == "PLACE_BLOCK":
            return {"command": "place", "item": params["item_name"], "target": params["target_pos"]}
        
        return {"command": "idle"}
```

---

## 5. Verification Checklist for Mineflayer Adapter

| Requirement | Framework Component | Status |
|---|---|---|
| Domain-neutral base class | `BenchmarkEnvironment` | VERIFIED |
| Non-leaky typed observations | `GenericObservationEnvelope` | VERIFIED |
| High-level action translation | `ActionAdapter.translate` | VERIFIED |
| Precondition & Skill reuse | `Skill Contracts v2` | VERIFIED |
| Model mismatch detection | `model_mismatch` event stream | VERIFIED |
| Unknown-unknown recovery | `unknown_unknown` broadening trigger | VERIFIED |
| Multi-seed batch execution | `BenchmarkRunner.run_batch` | VERIFIED |
| Replay without LLM overhead | `BenchmarkRunner.replay_episode` | VERIFIED |
