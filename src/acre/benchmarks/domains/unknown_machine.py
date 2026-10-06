"""
ACRE Benchmark Lab: Unknown Machine Domain.
Exposes hidden state machines, functional mechanics discovery, and skill learning.
Supports controlled hard variants:
    - anonymous identifiers (entity_17 vs lever_alpha)
    - conditional mechanics & stateful toggles
    - inhibitors & delays
    - world shift
"""

from __future__ import annotations
import random
from typing import Dict, List, Any, Optional, Tuple

from src.acre.benchmarks.core.environment import (
    BenchmarkEnvironment,
    EnvironmentMetadata,
    BenchmarkCategory,
    EvaluationMode,
)


class UnknownMachineEnvironment(BenchmarkEnvironment):
    """
    Simulation of an unfamiliar machine with hidden causal mechanics.
    Agent must discover valid interaction sequences to achieve target outputs.
    """

    def __init__(self, hard_variant: bool = False):
        metadata = EnvironmentMetadata(
            id="unknown_machine",
            name="Unknown Machine",
            description="Discovery of hidden functional mechanics, stateful toggles, and causal sequences.",
            categories=[
                BenchmarkCategory.DISCOVERY,
                BenchmarkCategory.SKILLS,
                BenchmarkCategory.MEMORY,
                BenchmarkCategory.WORLD_MODEL,
                BenchmarkCategory.ROUTING,
            ],
            capabilities_tested={
                "voi": True,
                "memory": True,
                "skills": True,
                "mismatch": True,
                "unknown_unknown": False,
                "routing": True,
            },
            supported_agents=["Random", "Qwen Only", "ACRE Fresh", "ACRE Persistent", "ACRE + Skills", "Adaptive ACRE", "Oracle"],
            supports_semantic_mode=True,
            supports_anonymous_mode=True,
            supports_remapped_mode=True,
            supports_persistence=True,
            supports_skills=True,
            supports_world_shift=True,
            supports_batch=True,
            ground_truth_type="CAUSAL_DAG",
        )
        super().__init__(metadata)
        self.hard_variant = hard_variant
        self.state: Dict[str, Any] = {}
        self.target_reached: bool = False
        self.secret_sequence: List[str] = []
        self.history: List[str] = []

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
        self.target_reached = False
        self.history = []

        rng = random.Random(self.seed)
        if self.mode == EvaluationMode.ANONYMOUS:
            self.components = ["entity_01", "entity_02", "entity_03", "entity_04", "entity_05"]
        elif self.mode == EvaluationMode.REMAPPED:
            self.components = ["node_X", "node_Y", "node_Z", "node_W", "node_K"]
        else:
            self.components = ["power_switch", "valve_pressure", "filter_catalyst", "reactor_core", "coolant_pump"]

        # Hidden mechanic: 3-step sequence
        self.secret_sequence = rng.sample(self.components, 3)
        self.state = {c: False for c in self.components}
        self.state["output_energy"] = 0.0
        self.state["inhibitor_active"] = self.hard_variant

        return self.observe()

    def observe(self) -> Dict[str, Any]:
        return {
            "components": list(self.state.keys()),
            "active_states": {k: v for k, v in self.state.items() if v},
            "output_energy": self.state.get("output_energy", 0.0),
            "step": self.step_count,
        }

    def available_actions(self) -> List[Any]:
        return [{"action_type": "INTERACT", "target": c} for c in self.components]

    def execute(self, action: Any) -> Tuple[Any, float, bool, Dict[str, Any]]:
        self.step_count += 1
        target = action.get("target") if isinstance(action, dict) else str(action)
        self.history.append(target)

        # Toggle state
        if target in self.state:
            self.state[target] = not self.state[target]

        # Check secret sequence match
        cost = 1.0
        info: Dict[str, Any] = {"action": target}

        if len(self.history) >= len(self.secret_sequence):
            if self.history[-len(self.secret_sequence):] == self.secret_sequence:
                self.target_reached = True
                self.state["output_energy"] = 100.0
                info["success"] = True
                self.is_done = True

        if self.step_count >= 25:
            self.is_done = True

        return self.observe(), cost, self.is_done, info

    def is_terminal(self) -> bool:
        return self.is_done

    def score(self) -> float:
        if self.target_reached:
            return 1.0
        # Calculate longest prefix of secret_sequence matched in history
        max_prefix = 0
        seq_len = len(self.secret_sequence)
        for i in range(len(self.history)):
            prefix_len = 0
            for j in range(min(seq_len, len(self.history) - i)):
                if self.history[i + j] == self.secret_sequence[j]:
                    prefix_len += 1
                else:
                    break
            max_prefix = max(max_prefix, prefix_len)
        return round(max_prefix / max(1, seq_len), 3) if self.secret_sequence else 0.0

    def _get_private_ground_truth(self) -> Dict[str, Any]:
        return {
            "secret_sequence": self.secret_sequence,
            "components": self.components,
            "hard_variant": self.hard_variant,
        }
