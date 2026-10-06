"""
ACRE-MF v0.1: Mineflayer Scenario Controller & Quarantined Ground Truth.
Manages world reset, seed control, stable alias mappings (Anonymous & Remapped),
controlled world shifts, unseen-state predictions, and tripartite success verification.
"""

from __future__ import annotations
import copy
import random
from typing import Dict, List, Any, Optional, Tuple, Set


# Standard deterministic alias mapping table
ANONYMOUS_ALIASES = {
    # Blocks
    "grass_block": "block_01",
    "oak_log": "block_17",
    "stone": "block_22",
    "coal_ore": "block_33",
    "iron_ore": "block_44",
    "crafting_table": "station_09",
    "furnace": "station_14",
    # Items
    "oak_planks": "item_04",
    "stick": "item_11",
    "coal": "item_25",
    "wooden_pickaxe": "item_31",
    "cobblestone": "item_42",
    "stone_pickaxe": "item_55",
    "iron_ingot": "item_77",
}

REMAPPED_ALIASES = {
    # Isomorphic remapping for Track E
    "grass_block": "block_99",
    "oak_log": "block_82",
    "stone": "block_85",
    "coal_ore": "block_87",
    "iron_ore": "block_89",
    "crafting_table": "station_02",
    "furnace": "station_05",
    "oak_planks": "item_15",
    "stick": "item_19",
    "coal": "item_28",
    "wooden_pickaxe": "item_66",
    "cobblestone": "item_49",
    "stone_pickaxe": "item_72",
    "iron_ingot": "item_93",
}


class MineflayerScenarioController:
    """
    Evaluator-side scenario controller.
    Ensures complete isolation of hidden ground truth from agent context.
    """

    def __init__(self, mode: str = "SEMANTIC"):
        self.mode = mode.upper() # SEMANTIC, ANONYMOUS, REMAPPED
        self.seed = 42
        self.alias_to_raw: Dict[str, str] = {}
        self.raw_to_alias: Dict[str, str] = {}
        self._ground_truth: Dict[str, Any] = {}
        self.world_shift_active = False
        self.active_shift_details: Dict[str, Any] = {}
        self.discovered_rules: Set[str] = set()
        self._init_alias_mappings()

    def _init_alias_mappings(self):
        if self.mode == "ANONYMOUS":
            self.raw_to_alias = dict(ANONYMOUS_ALIASES)
            self.alias_to_raw = {v: k for k, v in ANONYMOUS_ALIASES.items()}
        elif self.mode == "REMAPPED":
            self.raw_to_alias = dict(REMAPPED_ALIASES)
            self.alias_to_raw = {v: k for k, v in REMAPPED_ALIASES.items()}
        else:
            # Semantic mode - identity mapping
            self.raw_to_alias = {}
            self.alias_to_raw = {}

    def to_agent_name(self, raw_name: str) -> str:
        """Converts raw Minecraft identifier to agent-visible alias."""
        if self.mode == "SEMANTIC":
            return raw_name
        return self.raw_to_alias.get(raw_name, raw_name)

    def to_raw_name(self, agent_name: str) -> str:
        """Converts agent alias back to raw Minecraft identifier."""
        if self.mode == "SEMANTIC":
            return agent_name
        return self.alias_to_raw.get(agent_name, agent_name)

    def setup_scenario(self, scenario_id: str, seed: int = 42) -> Dict[str, Any]:
        self.seed = seed
        self.discovered_rules.clear()
        self.world_shift_active = False
        self.active_shift_details.clear()

        # Build quarantined ground truth
        self._ground_truth = {
            "scenario_id": scenario_id,
            "seed": seed,
            "mode": self.mode,
            "true_causal_graph": {
                "oak_log -> oak_planks": {"input": "oak_log", "output": "oak_planks", "yield": 4, "station": None},
                "oak_planks -> crafting_table": {"input": "oak_planks", "output": "crafting_table", "yield": 1, "station": None},
                "crafting_table + planks + sticks -> wooden_pickaxe": {"inputs": ["oak_planks", "stick"], "output": "wooden_pickaxe", "station": "crafting_table"},
                "stone + wooden_pickaxe -> cobblestone": {"tool": "wooden_pickaxe", "block": "stone", "drop": "cobblestone"},
                "crafting_table + cobblestone + sticks -> stone_pickaxe": {"inputs": ["cobblestone", "stick"], "output": "stone_pickaxe", "station": "crafting_table"},
            },
            "true_alias_mapping": dict(self.raw_to_alias),
        }

        # Scenario layout config for bridge
        rng = random.Random(seed)
        tree_x = rng.choice([2, 3, -2])
        tree_z = rng.choice([2, 3, -2])

        config = {
            "scenario_id": scenario_id,
            "blocks": [
                {"x": tree_x, "y": 64, "z": tree_z, "name": "oak_log", "hardness": 2.0},
                {"x": tree_x, "y": 65, "z": tree_z, "name": "oak_log", "hardness": 2.0},
                {"x": tree_x, "y": 66, "z": tree_z, "name": "oak_log", "hardness": 2.0},
                {"x": -4, "y": 64, "z": 2, "name": "stone", "hardness": 1.5},
                {"x": -4, "y": 64, "z": 3, "name": "coal_ore", "hardness": 3.0},
                {"x": -5, "y": 64, "z": 2, "name": "iron_ore", "hardness": 3.0},
            ],
            "initialInventory": [],
        }

        # Scenario specific adjustments
        if "pickaxe" in scenario_id:
            config["initialInventory"].append({"name": "stick", "count": 4})
        elif "cobblestone" in scenario_id:
            config["initialInventory"].append({"name": "wooden_pickaxe", "count": 1})
            config["initialInventory"].append({"name": "stick", "count": 4})
        elif "iron" in scenario_id:
            config["initialInventory"].append({"name": "stone_pickaxe", "count": 1})
            config["initialInventory"].append({"name": "coal", "count": 2})

        return config

    def register_agent_experiment(self, action_verb: str, target: str, outcome: Dict[str, Any]):
        """Evaluator-side rule inference tracker."""
        raw_target = self.to_raw_name(target)
        if outcome.get("success"):
            if action_verb == "MINE":
                drop = outcome.get("drop", "")
                self.discovered_rules.add(f"MINE_{raw_target}_DROPS_{drop}")
            elif action_verb == "CRAFT_ATTEMPT":
                crafted = outcome.get("crafted", "")
                self.discovered_rules.add(f"CRAFT_{crafted}_SUCCESS")

    def evaluate_tripartite_success(
        self,
        scenario_id: str,
        current_state: Dict[str, Any],
        step: int,
        max_steps: int,
    ) -> Tuple[bool, bool, bool]:
        """
        Returns (capability_success, task_success, episode_success).
        Strict separation of cognitive capability vs domain task vs horizon satisfaction.
        """
        inv_raw = [i["name"] for i in current_state.get("inventory", [])]
        inv_counts = {i["name"]: i["count"] for i in current_state.get("inventory", [])}

        task_success = False

        if "wood" in scenario_id or "gather" in scenario_id:
            task_success = inv_counts.get("oak_log", 0) >= 3
        elif "plank" in scenario_id or "transform" in scenario_id:
            task_success = inv_counts.get("oak_planks", 0) >= 4
        elif "crafting_table" in scenario_id or "station" in scenario_id:
            task_success = inv_counts.get("crafting_table", 0) >= 1
        elif "pickaxe" in scenario_id or "tool" in scenario_id:
            task_success = inv_counts.get("wooden_pickaxe", 0) >= 1 or inv_counts.get("stone_pickaxe", 0) >= 1
        elif "cobblestone" in scenario_id or "quarry" in scenario_id:
            task_success = inv_counts.get("cobblestone", 0) >= 3
        elif "iron" in scenario_id or "smelt" in scenario_id:
            task_success = inv_counts.get("iron_ingot", 0) >= 1
        else:
            task_success = len(inv_raw) >= 2 or any(c >= 3 for c in inv_counts.values())

        # Capability success: Has the agent demonstrated causal rule discovery?
        capability_success = len(self.discovered_rules) >= 1 or task_success

        # Episode success: Task completed within official step budget without dying
        is_alive = current_state.get("health", 20.0) > 0.0
        episode_success = bool(task_success and (step <= max_steps) and is_alive)

        return capability_success, task_success, episode_success

    def inject_world_shift(self, shift_type: str, shift_payload: Dict[str, Any]):
        """Injects controlled non-stationary rule change."""
        self.world_shift_active = True
        self.active_shift_details = {"type": shift_type, "payload": copy.deepcopy(shift_payload)}
        self._ground_truth["active_shift"] = self.active_shift_details

    def evaluate_unseen_prediction(self, test_action: str, test_target: str) -> Dict[str, Any]:
        """Provides ground truth forecast for evaluating ACRE world model predictive accuracy."""
        raw_target = self.to_raw_name(test_target)
        expected_drop = raw_target
        if raw_target == "stone":
            expected_drop = "cobblestone"

        if self.world_shift_active and self.active_shift_details.get("type") == "DROP_SUBSTITUTION":
            sub_payload = self.active_shift_details.get("payload", {})
            if sub_payload.get("target_block") == raw_target:
                expected_drop = sub_payload.get("new_drop", expected_drop)

        agent_expected_drop = self.to_agent_name(expected_drop)
        return {
            "test_action": test_action,
            "test_target": test_target,
            "ground_truth_output": agent_expected_drop,
            "precondition_met": True,
        }

    def reveal_ground_truth(self, confirm: bool = False) -> Dict[str, Any]:
        """Privileged developer/evaluator quarantined inspection."""
        if not confirm:
            raise PermissionError("Quarantined ground truth requires explicit confirmation flag.")
        return copy.deepcopy(self._ground_truth)
