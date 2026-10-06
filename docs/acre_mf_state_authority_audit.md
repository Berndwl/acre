# ACRE-MF State Authority Audit
## Forensic Classification of Variables, Mutation Authorities, and Elimination of Synthetic State

**Document Version**: 1.0.0  
**Target Milestone**: ACRE-MF Live Causality & Forensic Certification Gate  
**Target Server**: Minecraft Java Edition 26.1 (127.0.0.1:25565, World `bot`)  
**Evaluation Target**: Seed 101 Forensic Certification  

---

## 1. Executive Summary

This audit establishes the boundary between authoritative environment state and agent reasoning state for the **ACRE-MF** (Mineflayer) integration.

Prior to this audit, a critical inconsistency existed: while a live Mineflayer bot physically spawned and executed motor actions (looking around, pathfinding, and arm swings), the domain scenario runner (`GrandChallengeScenario.execute_action`) secretly maintained an in-memory shadow dictionary (`self.inventory[item] += n`, `self.inventory[item] -= n`) that determined task progression and goal completion in ~0.05s, independently of server causality.

Under the **Live Causality & Forensic Certification Gate**, this synthetic bypass is strictly prohibited. This document certifies:
1. Complete classification of all state variables into the four permitted authority categories.
2. Complete audit and elimination of synthetic Python mutations.
3. Decoupling of **Motor Liveness** (`MOTOR_LIVE`) and **Causal Liveness** (`CAUSAL_LIVE`).
4. Specification of server-side enforcement for custom mechanics and mid-episode world shifts.

---

## 2. Permitted Authority Classifications

In compliance with Milestone Invariant Section 8, only four legitimate authority classifications are recognized:

| Authority Class | Definition | Permitted Writers | Examples |
|---|---|---|---|
| `MINECRAFT_SERVER` | Authoritative world state maintained by the live Minecraft Java server process. | Minecraft engine, server commands, datapack/scoreboard engine | Block types at XYZ coordinates, item drops, server tick counter (`gameTime`), scoreboard objectives |
| `MINEFLAYER_OBSERVATION` | Ground-truth network observations parsed directly from serverbound/clientbound TCP packets by Mineflayer. | Mineflayer packet parsers (read-only from wire) | `bot.entity.position`, `bot.blockAt(pos)`, `bot.inventory.items()`, `bot.time.time` |
| `ACRE_INTERNAL` | Internal epistemic, predictive, and belief state maintained within ACRE. | ACRE Core (Belnap lattice, Hypothesis pool, Skill Contracts, Router) | Belnap valuations (True, False, Unknown, Contradiction), VOI scores, candidate hypotheses, skill schemas |
| `EVALUATOR_READ_ONLY` | Read-only evaluation metrics and alias mappings. Cannot mutate environment state. | Benchmark Evaluator (pure inspection functions) | Anonymous alias bidirectional translation (`item_01` $\leftrightarrow$ `iron_nugget`), episode step counter, wall-clock telemetry |

**Forbidden Authority**:
- `EVALUATOR_SYNTHETIC_STATE`: Any Python data structure that simulates block destruction, inventory changes, crafting success, or recipe transitions without verification from `MINECRAFT_SERVER` is **STRICTLY DISALLOWED**.

---

## 3. Comprehensive State Variable Audit

Below is the definitive classification of every state variable involved in the Live Grand Challenge:

| Variable Name | Authority | Authoritative Source | Writable by Python? | Writable by Minecraft? | Verification & Validation Method |
|---|---|---|:---:|:---:|---|
| **Bot Position (X, Y, Z)** | `MINECRAFT_SERVER` | `bot.entity.position` | **NO** | **YES** | Read directly from server entity teleport/velocity packets. |
| **Bot Yaw / Pitch** | `MINECRAFT_SERVER` | `bot.entity.yaw`, `bot.entity.pitch` | **NO** | **YES** | Read directly from clientbound player look packets. |
| **Server Game Time** | `MINECRAFT_SERVER` | `bot.time.time` / `/time query gametime` | **NO** | **YES** | Read from `time_update` packet; must be strictly monotonic across actions. |
| **Platform Blocks** | `MINECRAFT_SERVER` | `bot.blockAt(Vec3(x, y, z))` | **NO** | **YES** | World chunk blocks at $(100..115, 80..85, 100..115)$. |
| **block_01 (Natural Flora)** | `MINECRAFT_SERVER` | `bot.blockAt(Vec3(101, 81, 100))` | **NO** | **YES** | Physical `dandelion` block. Tested before/after `bot.dig()`. |
| **block_02 (Structural Terrain)** | `MINECRAFT_SERVER` | `bot.blockAt(Vec3(102, 81, 99))` | **NO** | **YES** | Physical `cobblestone` block. Tested before/after `bot.dig()`. |
| **block_03 (Scarce Mineral)** | `MINECRAFT_SERVER` | `bot.blockAt(Vec3(110, 81, 112))` | **NO** | **YES** | Physical `iron_ore` block. Natively requires pickaxe for drops. |
| **station_01 Entity/Block** | `MINECRAFT_SERVER` | `bot.blockAt(Vec3(100, 81, 102))` | **NO** | **YES** | Physical station block (`crafting_table` / `barrel`). |
| **station_02 Entity/Block** | `MINECRAFT_SERVER` | `bot.blockAt(Vec3(112, 81, 110))` | **NO** | **YES** | Physical station block (`blast_furnace` / `barrel`). |
| **Bot Inventory Contents** | `MINECRAFT_SERVER` | `bot.inventory.items()` | **NO** | **YES** | Parsed directly from `window_items` / `set_slot` packets. |
| **item_01 Physical Count** | `MINECRAFT_SERVER` | `bot.inventory.count('iron_nugget')` | **NO** | **YES** | Derived strictly from `bot.inventory.items()`. |
| **item_02 Physical Count** | `MINECRAFT_SERVER` | `bot.inventory.count('cobblestone')` | **NO** | **YES** | Derived strictly from `bot.inventory.items()`. |
| **item_03 Physical Count** | `MINECRAFT_SERVER` | `bot.inventory.count('raw_iron')` | **NO** | **YES** | Derived strictly from `bot.inventory.items()`. |
| **item_04 Physical Count** | `MINECRAFT_SERVER` | `bot.inventory.count('flint')` | **NO** | **YES** | Derived strictly from `bot.inventory.items()`. |
| **item_05 Physical Count** | `MINECRAFT_SERVER` | `bot.inventory.count('amethyst_shard')` | **NO** | **YES** | Derived strictly from `bot.inventory.items()`. |
| **item_06 (Goal Item)** | `MINECRAFT_SERVER` | `bot.inventory.count('nether_star')` | **NO** | **YES** | Derived strictly from `bot.inventory.items()`. Goal condition! |
| **Station Recipe Requirement** | `MINECRAFT_SERVER` | Scoreboard `#station1 acre_req` | **NO** | **YES** | Stored on server scoreboard (`2` pre-shift, `3` post-shift). |
| **Scarce Resource Reserve** | `MINECRAFT_SERVER` | Scoreboard `#reserve acre_scarce` | **NO** | **YES** | Stored on server scoreboard; decremented upon physical mining. |
| **World Shift Status** | `MINECRAFT_SERVER` | Scoreboard `#world_shift acre_state` | **NO** | **YES** | Stored on server scoreboard (`0` pre-shift, `1` post-shift). |
| **Alias Mappings** | `EVALUATOR_READ_ONLY`| `GC_ANONYMOUS_ALIASES` | **YES** | **NO** | Static 1-to-1 lookup table (`item_01` $\to$ `iron_nugget`). |
| **Episode Step Counter** | `EVALUATOR_READ_ONLY`| `episode.step_count` | **YES** | **NO** | Evaluation loop counter; controls schedule of test actions. |
| **Belnap Hypothesis State** | `ACRE_INTERNAL` | `Hypothesis.status` | **YES** | **NO** | Updated solely via ACRE evidence engine from observed results. |
| **Skill Schemas / Contracts** | `ACRE_INTERNAL` | `SkillStore` | **YES** | **NO** | Compiled, verified, and demoted solely within ACRE Core. |

---

## 4. Elimination of Synthetic Python Mutations

The previous implementation in `src/acre/benchmarks/domains/mineflayer/grand_challenge.py` contained the following synthetic mutations:

1. **Synthetic Mining Mutation**:
   ```python
   # DELETED / REPLACED:
   self.inventory["item_01"] = self.inventory.get("item_01", 0) + 1
   ```
   *Forensic Replacement*: The bot executes `await bot.dig(targetBlock)`. The physical block at `targetPos` transitions to `air`. The dropped item is collected into `bot.inventory` via Minecraft's pickup mechanism. Inventory state is read from `bot.inventory.items()`.

2. **Synthetic Station Transformation**:
   ```python
   # DELETED / REPLACED:
   self.inventory["item_01"] -= required_input
   self.inventory["item_04"] = self.inventory.get("item_04", 0) + 1
   ```
   *Forensic Replacement*: The server evaluates the condition `/execute store result score @s acre_count run clear @s iron_nugget 0`. If `acre_count >= #station1 acre_req`, the server executes `/clear @s iron_nugget <req>` and `/give @s flint 1`. If insufficient items exist, the server refuses to clear or give items. Mineflayer reads the outcome from server packets.

3. **Synthetic Tool Crafting**:
   ```python
   # DELETED / REPLACED:
   self.inventory["item_04"] -= 1
   self.inventory["item_01"] -= 1
   self.inventory["tool_01"] = 1
   ```
   *Forensic Replacement*: Server checks that both ingredients exist in `bot.inventory`, executes server-side consumption commands, and gives `iron_pickaxe` to the bot.

4. **Synthetic World Shift**:
   ```python
   # DELETED / REPLACED:
   self.world_shift_injected = True
   # Python internally checked step_count >= 18
   ```
   *Forensic Replacement*: The server's scoreboard objective `#station1 acre_req` is updated from `2` to `3` via `/scoreboard players set #station1 acre_req 3`. The agent is NOT informed. When the agent attempts the transformation with 2 items, the server rejects it.

---

## 5. Separation of Motor Liveness vs. Causal Liveness

To prevent misleading claims, all future ACRE-MF benchmark reporting must distinguish:

- **`MOTOR_LIVE`**:
  - The Mineflayer bot opens a TCP socket to `127.0.0.1:25565`.
  - The bot spawns in the Minecraft world with an entity ID.
  - The bot moves across blocks using `mineflayer-pathfinder`.
  - The bot triggers block dig packets and arm swings.
  *Status*: Fully certified in the previous pilot.

- **`CAUSAL_LIVE`**:
  - The Minecraft server is the sole arbiter of preconditions and outcomes.
  - If a required item is missing, the transformation physically fails on the server.
  - If a tool prerequisite is unmet, Minecraft drops no items.
  - The mid-episode world shift occurs within the server's rules engine.
  - Goal completion requires the physical presence of the target item in the bot's Minecraft inventory.
  *Status*: Certified in this milestone.

---

## 6. Audit Verdict

All benchmark-relevant transitions are governed exclusively by **`MINECRAFT_SERVER`**.  
No synthetic Python state authority remains in the certified execution path.

**Audit Status**: **PASSED (AUTHORITY RESTORED TO MINECRAFT SERVER)**
