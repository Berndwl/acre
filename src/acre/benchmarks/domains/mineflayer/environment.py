"""
ACRE-MF v0.1: Mineflayer Domain Benchmark Environment.
Full generic integration of Mineflayer into the ACRE Benchmark Lab framework.
Adheres strictly to BenchmarkEnvironment contract, supports Semantic, Anonymous,
and Remapped modes, separates high-level from low-level actions, and tracks tripartite success.
"""

from __future__ import annotations
import math
from typing import Dict, List, Any, Optional, Tuple

from src.acre.benchmarks.core.environment import (
    BenchmarkEnvironment,
    EnvironmentMetadata,
    BenchmarkCategory,
    EvaluationMode,
)
from src.acre.benchmarks.domains.mineflayer.bridge_client import MineflayerBridgeClient
from src.acre.benchmarks.domains.mineflayer.scenario_controller import MineflayerScenarioController
from src.acre.benchmarks.domains.mineflayer.adapters import (
    MineflayerObservationAdapter,
    MineflayerActionAdapter,
)
from src.acre.benchmarks.domains.mineflayer.scenarios import (
    get_scenario,
    MineflayerScenarioDefinition,
)


class MineflayerEnvironment(BenchmarkEnvironment):
    """
    Mineflayer Voxel World Benchmark Environment.
    Evaluates epistemic reasoning, active hypothesis testing, procedural skills,
    and model revision across 6 scientific tracks in Minecraft.
    """

    def __init__(
        self,
        scenario_id: Optional[str] = None,
        max_steps: Optional[int] = None,
        use_node: bool = True,
        environment_backend: str = "SIMULATION",
        allow_simulator_fallback: bool = True,
        **kwargs,
    ):
        metadata = EnvironmentMetadata(
            id="mineflayer",
            name="Mineflayer Voxel World",
            description="Persistent interactive voxel world evaluating causal discovery, skill compilation, remapped transfer, and world-shift adaptation.",
            categories=[
                BenchmarkCategory.DISCOVERY,
                BenchmarkCategory.SKILLS,
                BenchmarkCategory.ROBUSTNESS,
                BenchmarkCategory.ROUTING,
                BenchmarkCategory.INFORMATION_GAIN,
            ],
            capabilities_tested={
                "voi": True,
                "memory": True,
                "skills": True,
                "mismatch": True,
                "unknown_unknown": True,
                "routing": True,
            },
            supported_agents=[
                "Random",
                "Qwen Only",
                "Qwen + Raw Memory",
                "ACRE Fresh",
                "ACRE Persistent",
                "ACRE + Skills",
                "Adaptive ACRE",
                "Oracle",
            ],
            supports_semantic_mode=True,
            supports_anonymous_mode=True,
            supports_remapped_mode=True,
            supports_persistence=True,
            supports_skills=True,
            supports_world_shift=True,
            supports_batch=True,
            ground_truth_type="VOXEL_CAUSAL_GRAPH",
        )
        super().__init__(metadata)
        self.environment_backend = environment_backend
        self.allow_simulator_fallback = allow_simulator_fallback
        self.bridge = MineflayerBridgeClient(
            use_node=use_node,
            allow_simulator_fallback=allow_simulator_fallback,
            backend=environment_backend,
        )
        self.scenario_controller: Optional[MineflayerScenarioController] = None
        self.obs_adapter = MineflayerObservationAdapter()
        self.action_adapter = MineflayerActionAdapter()
        self.active_scenario: Optional[MineflayerScenarioDefinition] = None
        self.step_count = 0
        self.is_done = False
        self.last_state: Dict[str, Any] = {}
        self.total_low_level_actions = 0
        self.default_scenario_id = scenario_id
        self.max_steps = max_steps or 25

    def reset(
        self,
        seed: Optional[int] = None,
        mode: EvaluationMode = EvaluationMode.SEMANTIC,
        options: Optional[Dict[str, Any]] = None,
    ) -> Any:
        self.seed = seed or 42
        self.mode = mode
        self.step_count = 0
        self.is_done = False
        self.total_low_level_actions = 0

        opts = options or {}
        scenario_id = opts.get("scenario_id") or self.default_scenario_id
        if not scenario_id:
            if mode == EvaluationMode.ANONYMOUS:
                scenario_id = "mf_anon_causal_chain"
            elif mode == EvaluationMode.REMAPPED:
                scenario_id = "mf_remap_isomorphic_chain"
            else:
                scenario_id = "mf_sem_wood_gather"

        self.active_scenario = get_scenario(scenario_id)
        self.max_steps = opts.get("max_steps", self.active_scenario.max_steps)

        # Initialize scenario controller with alias mappings
        self.scenario_controller = MineflayerScenarioController(mode=mode.value)
        scenario_config = self.scenario_controller.setup_scenario(scenario_id=scenario_id, seed=self.seed)

        # Reset bridge
        self.last_state = self.bridge.reset(seed=self.seed, scenario_config=scenario_config)
        self.action_adapter.set_controller(self.scenario_controller)

        # Check if immediate world shift on reset requested
        if opts.get("inject_world_shift"):
            shift_type = opts.get("shift_type", "DROP_SUBSTITUTION")
            shift_payload = opts.get("shift_payload", {"target_block": "oak_log", "new_drop": "acacia_planks"})
            self.scenario_controller.inject_world_shift(shift_type, shift_payload)
            self.bridge.inject_world_shift(shift_type, shift_payload)

        return self.observe()

    def observe(self) -> Dict[str, Any]:
        """Provides current raw state dictionary."""
        ctx = {"scenario_controller": self.scenario_controller}
        envelopes = self.obs_adapter.adapt(self.last_state, context=ctx)
        source_label = "MINEFLAYER" if self.environment_backend == "LIVE_MINEFLAYER" else "SIMULATION"
        return {
            "position": self.last_state.get("position", {"x": 0, "y": 64, "z": 0}),
            "health": self.last_state.get("health", 20.0),
            "food": self.last_state.get("food", 20.0),
            "inventory": [e.to_dict() for e in envelopes if e.observation_type == "INVENTORY_ITEM"],
            "visible_blocks": [e.to_dict() for e in envelopes if e.observation_type == "VISIBLE_OBJECT"],
            "step": self.step_count,
            "max_steps": self.max_steps,
            "scenario_id": self.active_scenario.scenario_id if self.active_scenario else "",
            "mode": self.mode.value,
            "environment_backend": self.environment_backend,
            "source": source_label,
            "provenance": {
                "environment_backend": self.environment_backend,
                "allow_simulator_fallback": self.allow_simulator_fallback,
                "source": source_label,
                "bot_username": "ACRE_Bot",
            },
        }

    def available_actions(self) -> List[Dict[str, Any]]:
        """
        Exposes valid candidate high-level actions.
        Uses agent aliases in Anonymous and Remapped modes.
        """
        if self.is_done:
            return []

        actions = []
        visible = self.last_state.get("visible_blocks", [])
        inventory = self.last_state.get("inventory", [])

        # 1. MINE actions on visible blocks sorted by distance and diverse by block type
        bot_pos = self.last_state.get("position", {"x": 0.0, "y": 64.0, "z": 0.0})
        bx, by, bz = bot_pos.get("x", 0.0), bot_pos.get("y", 64.0), bot_pos.get("z", 0.0)

        distinct_blocks = {}
        for b in sorted(visible, key=lambda blk: (blk["x"] - bx)**2 + (blk["z"] - bz)**2):
            b_name = b["name"]
            if b_name in ["grass_block", "dirt"] and any(k not in ["grass_block", "dirt"] for k in distinct_blocks):
                continue
            distinct_blocks.setdefault(b_name, []).append(b)

        candidate_blocks = []
        for b_name, blks in distinct_blocks.items():
            candidate_blocks.extend(blks[:3]) # Top 3 nearest per type

        if not candidate_blocks:
            candidate_blocks = visible[:6]

        for b in candidate_blocks[:8]:
            agent_name = self.scenario_controller.to_agent_name(b["name"])
            actions.append({
                "action": "MINE",
                "target": f"MINE_{agent_name}_{b['x']}_{b['y']}_{b['z']}",
                "block": agent_name,
                "pos": [b["x"], b["y"], b["z"]],
            })

        # 2. CRAFT actions
        craft_candidates = ["oak_planks", "crafting_table", "stick", "wooden_pickaxe", "stone_pickaxe"]
        for c in craft_candidates:
            agent_craft = self.scenario_controller.to_agent_name(c)
            actions.append({
                "action": "CRAFT_ATTEMPT",
                "target": f"CRAFT_{agent_craft}",
                "item": agent_craft,
                "count": 1,
            })

        # 3. PLACE actions for placeable items
        for item in inventory:
            agent_item = self.scenario_controller.to_agent_name(item.get("name", ""))
            if "table" in item.get("name", "") or "crafting_table" in item.get("name", ""):
                actions.append({
                    "action": "PLACE",
                    "target": f"PLACE_{agent_item}",
                    "item": agent_item,
                    "pos": [1, 64, 1],
                })

        # 3. MOVE_TO near blocks
        if visible:
            target_b = visible[0]
            actions.append({
                "action": "MOVE_TO",
                "target": f"MOVE_TO_{target_b['x']}_{target_b['y']}_{target_b['z']}",
                "pos": [target_b["x"], target_b["y"], target_b["z"]],
            })

        # 4. OBSERVE_REGION & WAIT
        actions.append({"action": "OBSERVE_REGION", "target": "OBSERVE_SURROUNDINGS", "radius": 12})
        actions.append({"action": "WAIT", "target": "WAIT_10_TICKS", "ticks": 10})

        return actions

    def execute(self, action: Any) -> Tuple[Dict[str, Any], float, bool, Dict[str, Any]]:
        self.step_count += 1

        # Translate action payload
        if isinstance(action, dict):
            verb = action.get("action", "OBSERVE_REGION")
            params = action.get("params", action)
        elif hasattr(action, "action_type"):
            trans = self.action_adapter.translate(action)
            verb = trans.get("action", "OBSERVE_REGION")
            params = trans.get("params", {})
        else:
            verb = str(action)
            params = {}

        # Check for scenario-based world shift trigger step
        if (
            self.active_scenario
            and self.active_scenario.world_shift_trigger_step
            and self.step_count == self.active_scenario.world_shift_trigger_step
        ):
            shift_t = self.active_scenario.world_shift_type or "DROP_SUBSTITUTION"
            shift_p = self.active_scenario.world_shift_payload or {}
            self.scenario_controller.inject_world_shift(shift_t, shift_p)
            self.bridge.inject_world_shift(shift_t, shift_p)

        # Execute high-level action via bridge
        outcome, low_level_actions, new_state = self.bridge.execute_action(verb, params)
        self.last_state = new_state
        self.total_low_level_actions += int(low_level_actions or 1)

        # Register experiment with scenario controller
        target_name = params.get("block", params.get("item", verb))
        self.scenario_controller.register_agent_experiment(verb, target_name, outcome)

        # Evaluate tripartite success
        cap_succ, task_succ, ep_succ = self.scenario_controller.evaluate_tripartite_success(
            scenario_id=self.active_scenario.scenario_id if self.active_scenario else "",
            current_state=self.last_state,
            step=self.step_count,
            max_steps=self.max_steps,
        )

        cost = 1.0 # High level action cost
        if task_succ:
            self.is_done = True
        elif self.step_count >= self.max_steps:
            self.is_done = True

        # Check for model mismatch or unknown-unknown signals
        mismatch = False
        mismatch_reason = None
        if self.scenario_controller.world_shift_active and verb == "MINE":
            # If the block was mined after shift, actual drop differed from original
            mismatch = True
            mismatch_reason = "Block drop differed from active predictive model"

        info = {
            "verb": verb,
            "outcome": outcome,
            "low_level_actions": low_level_actions,
            "total_low_level_actions": self.total_low_level_actions,
            "capability_success": cap_succ,
            "task_success": task_succ,
            "episode_success": ep_succ,
            "mismatch": mismatch,
            "mismatch_reason": mismatch_reason,
            "discovered_rules_count": len(self.scenario_controller.discovered_rules),
            "step": self.step_count,
        }

        return self.observe(), cost, self.is_done, info

    def is_terminal(self) -> bool:
        return self.is_done or (self.step_count >= self.max_steps)

    def score(self) -> float:
        if not self.scenario_controller or not self.active_scenario:
            return 0.0

        cap_succ, task_succ, ep_succ = self.scenario_controller.evaluate_tripartite_success(
            scenario_id=self.active_scenario.scenario_id,
            current_state=self.last_state,
            step=self.step_count,
            max_steps=self.max_steps,
        )

        if task_succ:
            # Efficiency bonus for fewer high-level actions
            eff = max(0.5, 1.0 - (self.step_count / self.max_steps) * 0.4)
            return round(eff, 3)

        if cap_succ:
            return 0.60

        # Partial progress based on inventory
        inv_counts = sum(i["count"] for i in self.last_state.get("inventory", []))
        if inv_counts > 0:
            return round(min(0.40, inv_counts * 0.10), 3)

        return 0.0

    def _get_private_ground_truth(self) -> Dict[str, Any]:
        """Subclass implementation of actual hidden mechanics/state."""
        if not self.scenario_controller:
            return {}
        return self.scenario_controller.reveal_ground_truth(confirm=True)

    def reveal_ground_truth(self) -> Dict[str, Any]:
        """Evaluator/Developer quarantined ground truth inspection."""
        super().reveal_ground_truth()
        if not self.scenario_controller:
            return {}
        return self.scenario_controller.reveal_ground_truth(confirm=True)

    def close(self):
        self.bridge.close()
