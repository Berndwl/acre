"""
ACRE-MF v0.1: Mineflayer Bridge Client.
Manages local IPC connection to Node.js Mineflayer bridge sidecar via NDJSON over stdio.
Includes in-process fallback simulator for headless testing without Node dependency.
"""

from __future__ import annotations
import os
import json
import math
import subprocess
import threading
from typing import Dict, List, Any, Optional, Tuple


class LiveMineflayerRequiredError(RuntimeError):
    """Raised when LIVE_MINEFLAYER is required and simulator fallback is disallowed."""
    pass


class InProcessVoxelSimulator:
    """Pure-Python fallback simulator matching bridge.js semantics exactly."""

    def __init__(self, seed: int = 42):
        self.seed = seed
        self.blocks: Dict[str, Dict[str, Any]] = {}
        self.bot_pos = {"x": 0.0, "y": 64.0, "z": 0.0}
        self.inventory: List[Dict[str, Any]] = []
        self.health = 20.0
        self.food = 20.0
        self.equipped: Optional[str] = None
        self.world_shifts: Dict[str, Any] = {}
        self.recipes = self.default_recipes()
        self.events: List[Dict[str, Any]] = []
        self.reset(seed)

    def default_recipes(self) -> Dict[str, Any]:
        return {
            "oak_planks": {"requires": [{"name": "oak_log", "count": 1}], "yields": {"name": "oak_planks", "count": 4}, "station": None},
            "stick": {"requires": [{"name": "oak_planks", "count": 2}], "yields": {"name": "stick", "count": 4}, "station": None},
            "crafting_table": {"requires": [{"name": "oak_planks", "count": 4}], "yields": {"name": "crafting_table", "count": 1}, "station": None},
            "wooden_pickaxe": {"requires": [{"name": "oak_planks", "count": 3}, {"name": "stick", "count": 2}], "yields": {"name": "wooden_pickaxe", "count": 1}, "station": "crafting_table"},
            "stone_pickaxe": {"requires": [{"name": "cobblestone", "count": 3}, {"name": "stick", "count": 2}], "yields": {"name": "stone_pickaxe", "count": 1}, "station": "crafting_table"},
            "furnace": {"requires": [{"name": "cobblestone", "count": 8}], "yields": {"name": "furnace", "count": 1}, "station": "crafting_table"},
            "iron_ingot": {"requires": [{"name": "iron_ore", "count": 1}, {"name": "coal", "count": 1}], "yields": {"name": "iron_ingot", "count": 1}, "station": "furnace"},
        }

    def reset(self, seed: int = 42, scenario_config: Optional[Dict[str, Any]] = None):
        self.seed = seed
        self.blocks.clear()
        self.inventory.clear()
        self.events.clear()
        self.world_shifts.clear()
        self.recipes = self.default_recipes()
        self.bot_pos = {"x": 0.0, "y": 64.0, "z": 0.0}
        self.health = 20.0
        self.food = 20.0
        self.equipped = None

        # Ground plane
        for x in range(-10, 11):
            for z in range(-10, 11):
                self.blocks[f"{x},63,{z}"] = {"name": "grass_block", "hardness": 0.6}

        if scenario_config and "blocks" in scenario_config:
            for b in scenario_config["blocks"]:
                self.blocks[f"{b['x']},{b['y']},{b['z']}"] = {"name": b["name"], "hardness": b.get("hardness", 1.0)}
        else:
            self.blocks["2,64,0"] = {"name": "oak_log", "hardness": 2.0}
            self.blocks["2,65,0"] = {"name": "oak_log", "hardness": 2.0}
            self.blocks["2,66,0"] = {"name": "oak_log", "hardness": 2.0}
            self.blocks["-3,64,2"] = {"name": "stone", "hardness": 1.5}
            self.blocks["-3,64,3"] = {"name": "coal_ore", "hardness": 3.0}
            self.blocks["-4,64,2"] = {"name": "iron_ore", "hardness": 3.0}

        if scenario_config and "initialInventory" in scenario_config:
            self.inventory = [dict(i) for i in scenario_config["initialInventory"]]

    def get_visible_blocks(self, radius: int = 12) -> List[Dict[str, Any]]:
        blocks = []
        bx, by, bz = int(round(self.bot_pos["x"])), int(round(self.bot_pos["y"])), int(round(self.bot_pos["z"]))
        for dx in range(-radius, radius + 1):
            for dy in range(-4, 7):
                for dz in range(-radius, radius + 1):
                    k = f"{bx+dx},{by+dy},{bz+dz}"
                    if k in self.blocks:
                        b = self.blocks[k]
                        blocks.append({"x": bx+dx, "y": by+dy, "z": bz+dz, "name": b["name"], "hardness": b["hardness"]})
        return blocks

    def get_state(self) -> Dict[str, Any]:
        return {
            "position": dict(self.bot_pos),
            "health": self.health,
            "food": self.food,
            "inventory": [{"name": i["name"], "count": i["count"], "slot": idx} for idx, i in enumerate(self.inventory)],
            "visible_blocks": self.get_visible_blocks(12),
            "equipped": self.equipped,
            "pinned_versions": {
                "minecraft": "1.20.2",
                "mineflayer": "4.20.1",
                "pathfinder": "2.4.5",
            },
        }

    def move_to(self, target_x: float, target_y: float, target_z: float) -> Dict[str, Any]:
        dist = math.sqrt((target_x - self.bot_pos["x"])**2 + (target_z - self.bot_pos["z"])**2)
        nodes = max(1, int(round(dist * 2.5)))
        jumps = int(dist // 4)
        self.bot_pos = {"x": target_x, "y": target_y, "z": target_z}
        self.events.append({"type": "POSITION_CHANGED", "pos": dict(self.bot_pos)})
        return {
            "success": True,
            "low_level_actions": nodes + jumps,
            "low_level_breakdown": {"movement_nodes": nodes, "jumps": jumps, "replans": 0},
            "distance": round(dist, 2),
        }

    def add_item(self, name: str, count: int):
        for item in self.inventory:
            if item["name"] == name:
                item["count"] += count
                return
        self.inventory.append({"name": name, "count": count})

    def remove_item(self, name: str, count: int) -> bool:
        for item in self.inventory:
            if item["name"] == name:
                if item["count"] >= count:
                    item["count"] -= count
                    if item["count"] == 0:
                        self.inventory.remove(item)
                    return True
                return False
        return False

    def mine(self, x: int, y: int, z: int) -> Dict[str, Any]:
        k = f"{x},{y},{z}"
        if k not in self.blocks:
            return {"success": False, "reason": "NO_BLOCK_AT_COORDINATES", "low_level_actions": 1}
        b = self.blocks.pop(k)
        move_res = self.move_to(float(x - 1), float(y), float(z))
        dig_ticks = int(round(b["hardness"] * 10))

        drop_item = b["name"]
        if b["name"] == "stone":
            drop_item = "cobblestone"
        if f"drop_{b['name']}" in self.world_shifts:
            drop_item = self.world_shifts[f"drop_{b['name']}"]

        self.add_item(drop_item, 1)
        self.events.append({"type": "BLOCK_MINED", "block": b["name"], "drop": drop_item, "pos": {"x": x, "y": y, "z": z}})
        return {
            "success": True,
            "block": b["name"],
            "drop": drop_item,
            "low_level_actions": move_res["low_level_actions"] + dig_ticks + 1,
            "low_level_breakdown": {**move_res["low_level_breakdown"], "dig_ticks": digTicks if 'digTicks' in locals() else dig_ticks, "pickups": 1},
        }

    def place(self, item_name: str, x: int, y: int, z: int) -> Dict[str, Any]:
        if not self.remove_item(item_name, 1):
            return {"success": False, "reason": "ITEM_NOT_IN_INVENTORY", "low_level_actions": 1}
        self.blocks[f"{x},{y},{z}"] = {"name": item_name, "hardness": 1.0}
        self.events.append({"type": "BLOCK_PLACED", "item": item_name, "pos": {"x": x, "y": y, "z": z}})
        return {"success": True, "low_level_actions": 3, "low_level_breakdown": {"inventory_clicks": 1, "place_clicks": 2}}

    def craft(self, item_name: str, count: int = 1) -> Dict[str, Any]:
        recipe = self.recipes.get(item_name)
        if not recipe:
            return {"success": False, "reason": "UNKNOWN_RECIPE", "low_level_actions": 1}

        if recipe["station"]:
            visible = self.get_visible_blocks(4)
            has_station = any(b["name"] == recipe["station"] for b in visible)
            if not has_station:
                return {"success": False, "reason": f"STATION_REQUIRED_{recipe['station'].upper()}", "low_level_actions": 2}

        for req in recipe["requires"]:
            avail = sum(i["count"] for i in self.inventory if i["name"] == req["name"])
            if avail < req["count"] * count:
                return {"success": False, "reason": f"MISSING_RESOURCE_{req['name'].upper()}", "low_level_actions": 2}

        for req in recipe["requires"]:
            self.remove_item(req["name"], req["count"] * count)

        self.add_item(recipe["yields"]["name"], recipe["yields"]["count"] * count)
        self.events.append({"type": "ITEM_CRAFTED", "item": recipe["yields"]["name"], "count": recipe["yields"]["count"] * count})
        return {
            "success": True,
            "crafted": recipe["yields"]["name"],
            "count": recipe["yields"]["count"] * count,
            "low_level_actions": 4 + len(recipe["requires"]) * 2,
            "low_level_breakdown": {"inventory_clicks": 4 + len(recipe["requires"]) * 2},
        }

    def inject_world_shift(self, shift_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if shift_type == "DROP_SUBSTITUTION":
            self.world_shifts[f"drop_{payload['target_block']}"] = payload["new_drop"]
        elif shift_type == "RECIPE_MUTATION":
            if payload["item"] in self.recipes:
                self.recipes[payload["item"]]["requires"] = payload["new_requires"]
        elif shift_type == "STATION_LOCKOUT":
            if payload["item"] in self.recipes:
                self.recipes[payload["item"]]["station"] = payload["new_station"]
        self.events.append({"type": "WORLD_SHIFT_INJECTED", "shiftType": shift_type, "payload": payload})
        return {"success": True, "shiftType": shift_type}


class MineflayerBridgeClient:
    """
    Subprocess & IPC manager for Mineflayer Node.js bridge sidecar.
    Maintains lock, request/response correlation, and fallback to in-process engine.
    """

    def __init__(
        self,
        bridge_script_path: Optional[str] = None,
        use_node: bool = True,
        allow_simulator_fallback: bool = True,
        backend: str = "SIMULATION",
    ):
        self.bridge_path = bridge_script_path or os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "..", "mineflayer_bridge", "bridge.js")
        )
        self.use_node = use_node
        self.allow_simulator_fallback = allow_simulator_fallback
        self.backend = backend
        self.proc: Optional[subprocess.Popen] = None
        self.msg_id = 0
        self.lock = threading.Lock()
        self.fallback_sim = InProcessVoxelSimulator()
        self.is_connected = False
        self._start_if_available()
        if not self.allow_simulator_fallback and not self.is_connected:
            raise LiveMineflayerRequiredError(
                f"Live Mineflayer backend required ({self.backend}), but live bridge connection could not be established."
            )

    def _start_if_available(self):
        if not self.use_node or not os.path.exists(self.bridge_path):
            self.is_connected = False
            return

        try:
            self.proc = subprocess.Popen(
                ["node", self.bridge_path],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
            )
            # Ping check
            res = self._send_raw({"type": "PING"})
            if res.get("status") == "OK":
                self.is_connected = True
            else:
                self.is_connected = False
        except Exception:
            self.proc = None
            self.is_connected = False

    def _send_raw(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        with self.lock:
            self.msg_id += 1
            payload["id"] = self.msg_id

            if self.is_connected and self.proc and self.proc.stdin and self.proc.stdout:
                try:
                    line = json.dumps(payload) + "\n"
                    self.proc.stdin.write(line)
                    self.proc.stdin.flush()
                    resp_line = self.proc.stdout.readline()
                    if resp_line:
                        return json.loads(resp_line.strip())
                except Exception:
                    self.is_connected = False

            if not self.allow_simulator_fallback:
                raise LiveMineflayerRequiredError(
                    f"Live Mineflayer connection unavailable or terminated. "
                    f"Simulator fallback is disallowed (allow_simulator_fallback=False). "
                    f"Action aborted under strict live protocol."
                )

            # Fallback pure-python execution
            return self._dispatch_fallback(payload)

    def _dispatch_fallback(self, msg: Dict[str, Any]) -> Dict[str, Any]:
        m_type = msg.get("type")
        if m_type == "PING":
            return {"status": "OK", "timestamp": 1700000000, "bridge": "in-process-fallback"}
        elif m_type == "RESET":
            self.fallback_sim.reset(msg.get("seed", 42), msg.get("scenario"))
            return {"status": "RESET_OK", "state": self.fallback_sim.get_state()}
        elif m_type == "GET_STATE":
            return {"status": "OK", "state": self.fallback_sim.get_state()}
        elif m_type == "INJECT_WORLD_SHIFT":
            res = self.fallback_sim.inject_world_shift(msg.get("shiftType", ""), msg.get("payload", {}))
            return {"status": "SHIFT_OK", "result": res}
        elif m_type == "EXECUTE_ACTION":
            act = msg.get("action", "")
            p = dict(msg.get("params", {}))
            if "pos" in p and isinstance(p["pos"], (list, tuple)) and len(p["pos"]) >= 3:
                p.setdefault("x", p["pos"][0])
                p.setdefault("y", p["pos"][1])
                p.setdefault("z", p["pos"][2])

            if act == "MOVE_TO":
                out = self.fallback_sim.move_to(float(p.get("x", 0.0)), float(p.get("y", 64.0)), float(p.get("z", 0.0)))
            elif act == "MINE":
                out = self.fallback_sim.mine(int(p.get("x", 0)), int(p.get("y", 64)), int(p.get("z", 0)))
            elif act == "PLACE":
                out = self.fallback_sim.place(str(p.get("item", "")), int(p.get("x", 0)), int(p.get("y", 64)), int(p.get("z", 0)))
            elif act == "CRAFT_ATTEMPT":
                out = self.fallback_sim.craft(str(p.get("item", "")), int(p.get("count", 1)))
            elif act == "OBSERVE_REGION":
                out = {"success": True, "visible": self.fallback_sim.get_visible_blocks(p.get("radius", 12)), "low_level_actions": 1}
            elif act == "WAIT":
                out = {"success": True, "ticks": p.get("ticks", 10), "low_level_actions": p.get("ticks", 10)}
            else:
                out = {"success": False, "reason": "UNSUPPORTED_ACTION", "low_level_actions": 0}

            return {
                "status": "ACTION_COMPLETED",
                "action": act,
                "outcome": out,
                "state": self.fallback_sim.get_state(),
                "events": list(self.fallback_sim.events),
            }
        return {"status": "UNKNOWN_COMMAND"}

    def reset(self, seed: int = 42, scenario_config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        res = self._send_raw({"type": "RESET", "seed": seed, "scenario": scenario_config})
        return res.get("state", {})

    def get_state(self) -> Dict[str, Any]:
        res = self._send_raw({"type": "GET_STATE"})
        return res.get("state", {})

    def execute_action(self, action_verb: str, params: Dict[str, Any]) -> Tuple[Dict[str, Any], int, Dict[str, Any]]:
        """
        Executes a high-level action via bridge.
        Returns: (outcome_dict, low_level_actions_count, new_state_dict)
        """
        p = dict(params)
        if "pos" in p and isinstance(p["pos"], (list, tuple)) and len(p["pos"]) >= 3:
            p.setdefault("x", p["pos"][0])
            p.setdefault("y", p["pos"][1])
            p.setdefault("z", p["pos"][2])
        res = self._send_raw({"type": "EXECUTE_ACTION", "action": action_verb, "params": p})
        outcome = res.get("outcome", {"success": False})
        ll_val = outcome.get("low_level_actions") if isinstance(outcome, dict) else 1
        try:
            low_level_actions = int(ll_val) if ll_val is not None else 1
        except (ValueError, TypeError):
            low_level_actions = 1
        state = res.get("state", {})
        return outcome, low_level_actions, state

    def inject_world_shift(self, shift_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._send_raw({"type": "INJECT_WORLD_SHIFT", "shiftType": shift_type, "payload": payload})

    def close(self):
        if self.proc:
            try:
                self.proc.terminate()
                self.proc.wait(timeout=1.0)
            except Exception:
                pass
            self.proc = None
            self.is_connected = False
