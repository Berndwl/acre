"""
Environment E: Procedural Discovery Micro-World ("The Hero Environment").
Rich multi-tier tech tree, crafting, spatial navigation, and tool use.
Supports:
- Anonymous mode (loc_0..4, item_0..4, act_0..5)
- World-change injection at Episode 31+ (recipe shift)
- Observation noise / stochastic yields
- Classical BFS / A* planner baseline and Oracle baseline
"""

from __future__ import annotations
import copy
import random
from typing import Dict, List, Tuple, Any, Optional, Set

from src.acre.environments.base import AcreEnvironment
from src.acre.core.types import Observation, Action, ProvenanceRecord
from src.acre.core.statuses import ProvenanceType


class ProceduralWorldSimulator:
    """
    Physical simulation of a 5-location crafting & discovery micro-world.
    Locations:
      - loc_0 (Grove): gather item_0 (Wood)
      - loc_1 (Quarry): gather item_1 (Stone)
      - loc_2 (Workshop): craft item_2 (Tool) using recipe
      - loc_3 (Cavern): mine item_3 (Ore) requiring item_2
      - loc_4 (Forge): smelt item_4 (Ingot) requiring item_3 + item_0

    Goal: Produce item_4.
    World change at episode >= 31:
      Recipe for item_2 shifts from {item_0: 1, item_1: 1} to {item_0: 2, item_1: 1}.
    """

    def __init__(self, seed: int = 42, noise_rate: float = 0.0, world_change_at_ep: Optional[int] = 31):
        self.seed = seed
        self.noise_rate = noise_rate
        self.world_change_at_ep = world_change_at_ep
        self.episode_count = 0

        self.current_location: str = "loc_0"
        self.inventory: Dict[str, int] = {}
        self.action_history: List[str] = []
        self.is_goal_achieved: bool = False
        self.steps_taken: int = 0
        self.reset(seed)

    def reset(self, seed: Optional[int] = None, episode: Optional[int] = None):
        if seed is not None:
            self.seed = seed
        if episode is not None:
            self.episode_count = episode
        else:
            self.episode_count += 1

        self.current_location = "loc_0"
        self.inventory = {"item_0": 0, "item_1": 0, "item_2": 0, "item_3": 0, "item_4": 0}
        self.action_history.clear()
        self.is_goal_achieved = False
        self.steps_taken = 0

    @property
    def is_world_changed(self) -> bool:
        if self.world_change_at_ep is None:
            return False
        return self.episode_count >= self.world_change_at_ep

    def get_recipe_tool(self) -> Dict[str, int]:
        """Returns the active recipe for item_2."""
        if self.is_world_changed:
            # Shifted recipe: requires 2x item_0 and 1x item_1
            return {"item_0": 2, "item_1": 1}
        return {"item_0": 1, "item_1": 1}

    def move(self, target_loc: str) -> bool:
        self.steps_taken += 1
        valid_locs = {"loc_0", "loc_1", "loc_2", "loc_3", "loc_4"}
        if target_loc in valid_locs:
            self.current_location = target_loc
            self.action_history.append(f"move_{target_loc}")
            return True
        return False

    def gather(self) -> Tuple[bool, Optional[str]]:
        self.steps_taken += 1
        rng = random.Random(self.seed + self.steps_taken)
        if rng.random() < self.noise_rate:
            return False, None

        if self.current_location == "loc_0":
            self.inventory["item_0"] += 1
            self.action_history.append("gather_item_0")
            return True, "item_0"
        elif self.current_location == "loc_1":
            self.inventory["item_1"] += 1
            self.action_history.append("gather_item_1")
            return True, "item_1"
        return False, None

    def craft_tool(self) -> Tuple[bool, Optional[str]]:
        self.steps_taken += 1
        if self.current_location != "loc_2":
            return False, None

        req = self.get_recipe_tool()
        for itm, qty in req.items():
            if self.inventory.get(itm, 0) < qty:
                return False, None

        for itm, qty in req.items():
            self.inventory[itm] -= qty
        self.inventory["item_2"] += 1
        self.action_history.append("craft_item_2")
        return True, "item_2"

    def mine_ore(self) -> Tuple[bool, Optional[str]]:
        self.steps_taken += 1
        if self.current_location != "loc_3":
            return False, None
        if self.inventory.get("item_2", 0) < 1:
            return False, None

        self.inventory["item_3"] += 1
        self.action_history.append("mine_item_3")
        return True, "item_3"

    def smelt_ingot(self) -> Tuple[bool, Optional[str]]:
        self.steps_taken += 1
        if self.current_location != "loc_4":
            return False, None
        if self.inventory.get("item_3", 0) < 1 or self.inventory.get("item_0", 0) < 1:
            return False, None

        self.inventory["item_3"] -= 1
        self.inventory["item_0"] -= 1
        self.inventory["item_4"] += 1
        self.is_goal_achieved = True
        self.action_history.append("smelt_item_4")
        return True, "item_4"

    def get_ground_truth(self) -> Dict[str, Any]:
        return {
            "locations": ["loc_0", "loc_1", "loc_2", "loc_3", "loc_4"],
            "tool_recipe": self.get_recipe_tool(),
            "smelt_recipe": {"item_3": 1, "item_0": 1},
            "is_world_changed": self.is_world_changed,
            "goal": "item_4",
            "current_location": self.current_location,
            "inventory": dict(self.inventory),
        }


class ProceduralWorldEnvironment(AcreEnvironment):
    """
    ACRE Adapter for the Procedural Discovery World.
    Exposes discrete actions:
      - move_to(target_loc): cost 1.0
      - gather(): cost 1.0
      - craft_tool(): cost 1.0
      - mine_ore(): cost 1.0
      - smelt_ingot(): cost 1.0
    """

    def __init__(self, seed: int = 42, noise_rate: float = 0.0, world_change_at_ep: Optional[int] = 31):
        super().__init__(name="Procedural_Discovery_World", domain="Crafting_Exploration")
        self.sim = ProceduralWorldSimulator(seed=seed, noise_rate=noise_rate, world_change_at_ep=world_change_at_ep)

    def reset(self, seed: Optional[int] = None, episode: Optional[int] = None) -> Dict[str, Any]:
        if seed is not None:
            self.seed = seed
        self.sim.reset(seed=self.seed, episode=episode)
        return self.public_state()

    def initial_observations(self) -> List[Observation]:
        return [
            Observation(
                id="obs_init_location",
                variable="agent_location",
                value=self.sim.current_location,
                source="spawn",
                cost=0,
                provenance=ProvenanceRecord(origin_type=ProvenanceType.DIRECT_OBSERVATION, source_entity="spawn_sensor"),
            ),
            Observation(
                id="obs_init_goal",
                variable="agent_goal",
                value="item_4",
                source="quest_giver",
                cost=0,
                provenance=ProvenanceRecord(origin_type=ProvenanceType.DIRECT_OBSERVATION, source_entity="quest_giver"),
            ),
        ]

    def available_actions(self) -> List[Action]:
        actions = []
        # Movement to any other location
        for loc in ["loc_0", "loc_1", "loc_2", "loc_3", "loc_4"]:
            if loc != self.sim.current_location:
                actions.append(Action(
                    id=f"act_move_{loc}",
                    action_type="move_to",
                    target=loc,
                    parameters={"location": loc},
                    cost=1,
                ))

        # Location-dependent actions
        if self.sim.current_location in ("loc_0", "loc_1"):
            actions.append(Action(id="act_gather", action_type="gather", target=self.sim.current_location, cost=1))
        elif self.sim.current_location == "loc_2":
            actions.append(Action(id="act_craft_tool", action_type="craft_tool", target="loc_2", cost=1))
        elif self.sim.current_location == "loc_3":
            actions.append(Action(id="act_mine_ore", action_type="mine_ore", target="loc_3", cost=1))
        elif self.sim.current_location == "loc_4":
            actions.append(Action(id="act_smelt_ingot", action_type="smelt_ingot", target="loc_4", cost=1))

        return actions

    def execute(self, action: Action) -> Tuple[List[Observation], Dict[str, Any]]:
        obs: List[Observation] = []
        meta: Dict[str, Any] = {"success": False, "action_type": action.action_type}
        t = self.sim.steps_taken

        if action.action_type == "move_to":
            target_loc = action.parameters.get("location", action.target)
            ok = self.sim.move(target_loc)
            meta["success"] = ok
            if ok:
                obs.append(Observation(
                    id=f"obs_move_{t}",
                    variable="agent_location",
                    value=self.sim.current_location,
                    source="move",
                    cost=action.cost,
                    provenance=ProvenanceRecord(origin_type=ProvenanceType.INTERVENTION_OUTCOME, source_entity="motion_actuator"),
                ))
        elif action.action_type == "gather":
            ok, item = self.sim.gather()
            meta["success"] = ok
            meta["item"] = item
            if ok and item:
                obs.append(Observation(
                    id=f"obs_gather_{item}_{t}",
                    variable=f"inventory_{item}",
                    value=self.sim.inventory[item],
                    source=f"gather_{item}",
                    cost=action.cost,
                    provenance=ProvenanceRecord(origin_type=ProvenanceType.INTERVENTION_OUTCOME, source_entity="gather_action"),
                ))
        elif action.action_type == "craft_tool":
            ok, item = self.sim.craft_tool()
            meta["success"] = ok
            meta["item"] = item
            if ok and item:
                obs.append(Observation(
                    id=f"obs_craft_{item}_{t}",
                    variable=f"inventory_{item}",
                    value=self.sim.inventory[item],
                    source="craft_tool",
                    cost=action.cost,
                    provenance=ProvenanceRecord(origin_type=ProvenanceType.INTERVENTION_OUTCOME, source_entity="craft_action"),
                ))
                for itm in ["item_0", "item_1"]:
                    obs.append(Observation(
                        id=f"obs_consumed_{itm}_{t}",
                        variable=f"inventory_{itm}",
                        value=self.sim.inventory[itm],
                        source="craft_tool_consumed",
                        cost=0,
                        provenance=ProvenanceRecord(origin_type=ProvenanceType.INTERVENTION_OUTCOME, source_entity="craft_action"),
                    ))
        elif action.action_type == "mine_ore":
            ok, item = self.sim.mine_ore()
            meta["success"] = ok
            meta["item"] = item
            if ok and item:
                obs.append(Observation(
                    id=f"obs_mine_{item}_{t}",
                    variable=f"inventory_{item}",
                    value=self.sim.inventory[item],
                    source="mine_ore",
                    cost=action.cost,
                    provenance=ProvenanceRecord(origin_type=ProvenanceType.INTERVENTION_OUTCOME, source_entity="mine_action"),
                ))
        elif action.action_type == "smelt_ingot":
            ok, item = self.sim.smelt_ingot()
            meta["success"] = ok
            meta["item"] = item
            meta["goal_achieved"] = self.sim.is_goal_achieved
            if ok and item:
                obs.append(Observation(
                    id=f"obs_smelt_{item}_{t}",
                    variable=f"inventory_{item}",
                    value=self.sim.inventory[item],
                    source="smelt_ingot",
                    cost=action.cost,
                    provenance=ProvenanceRecord(origin_type=ProvenanceType.INTERVENTION_OUTCOME, source_entity="smelt_action"),
                ))
                obs.append(Observation(
                    id=f"obs_goal_achieved_{t}",
                    variable="goal_achieved",
                    value=True,
                    source="smelt_ingot",
                    cost=0,
                    provenance=ProvenanceRecord(origin_type=ProvenanceType.INTERVENTION_OUTCOME, source_entity="smelt_action"),
                ))


        meta["goal_achieved"] = self.sim.is_goal_achieved
        meta["steps_taken"] = self.sim.steps_taken
        return obs, meta

    def public_state(self) -> Dict[str, Any]:
        return {
            "location": self.sim.current_location,
            "current_location": self.sim.current_location,
            "inventory": dict(self.sim.inventory),
            "goal_achieved": self.sim.is_goal_achieved,
            "steps_taken": self.sim.steps_taken,
            "episode": self.sim.episode_count,
        }


    def evaluation_state(self) -> Dict[str, Any]:
        return self.sim.get_ground_truth()


class OracleProceduralPlanner:
    """
    Privileged planner knowing optimal execution path to reach item_4.
    """

    def __init__(self, ground_truth: Dict[str, Any]):
        self.ground_truth = ground_truth

    def get_optimal_plan(self, is_world_changed: bool = False) -> List[Action]:
        plan = []
        needed_item_0 = 3 if is_world_changed else 2
        for i in range(needed_item_0):
            plan.append(Action(id=f"plan_gather_0_{i}", action_type="gather", target="loc_0", cost=1))
        plan.append(Action(id="plan_move_1", action_type="move_to", target="loc_1", parameters={"location": "loc_1"}, cost=1))
        plan.append(Action(id="plan_gather_1", action_type="gather", target="loc_1", cost=1))
        plan.append(Action(id="plan_move_2", action_type="move_to", target="loc_2", parameters={"location": "loc_2"}, cost=1))
        plan.append(Action(id="plan_craft_tool", action_type="craft_tool", target="loc_2", cost=1))
        plan.append(Action(id="plan_move_3", action_type="move_to", target="loc_3", parameters={"location": "loc_3"}, cost=1))
        plan.append(Action(id="plan_mine_ore", action_type="mine_ore", target="loc_3", cost=1))
        plan.append(Action(id="plan_move_4", action_type="move_to", target="loc_4", parameters={"location": "loc_4"}, cost=1))
        plan.append(Action(id="plan_smelt_ingot", action_type="smelt_ingot", target="loc_4", cost=1))
        return plan

