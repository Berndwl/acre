"""
ACRE Benchmark Lab: Battleship Domain Adapter.
Hidden spatial world with occupied clusters and spatial regularity.
Evaluates spatial hypothesis management, hunt/target tracking, and persistent spatial priors.
"""

from __future__ import annotations
from typing import Dict, List, Any, Optional, Tuple

from src.acre.benchmarks.core.environment import (
    BenchmarkEnvironment,
    EnvironmentMetadata,
    BenchmarkCategory,
    EvaluationMode,
)
from src.pre_minecraft.environments.battleship import BattleshipSimulator


class BattleshipDomainEnvironment(BenchmarkEnvironment):
    """
    Adapter wrapping BattleshipSimulator for the generic BenchmarkEnvironment contract.
    """

    def __init__(self, grid_size: int = 6):
        metadata = EnvironmentMetadata(
            id="battleship",
            name="Battleship Spatial World",
            description="Spatial target tracking with structural clustering. Evaluates spatial hypothesis tracking and persistent priors.",
            categories=[
                BenchmarkCategory.INFORMATION_GAIN,
                BenchmarkCategory.DISCOVERY,
                BenchmarkCategory.MEMORY,
            ],
            capabilities_tested={
                "voi": True,
                "memory": True,
                "skills": False,
                "mismatch": False,
                "unknown_unknown": False,
                "routing": False,
            },
            supported_agents=["Random", "Qwen Only", "ACRE Fresh", "ACRE Persistent", "Adaptive ACRE", "Oracle"],
            supports_semantic_mode=True,
            supports_anonymous_mode=True,
            supports_remapped_mode=False,
            supports_persistence=True,
            supports_skills=False,
            supports_world_shift=False,
            supports_batch=True,
            ground_truth_type="SPATIAL_CLUSTER_COORDINATES",
        )
        super().__init__(metadata)
        self.grid_size = grid_size
        self.sim: Optional[BattleshipSimulator] = None
        self.max_steps = 25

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
        opts = options or {}
        self.grid_size = opts.get("grid_size", self.grid_size)

        self.sim = BattleshipSimulator(self.grid_size, self.seed)
        return self.observe()

    def observe(self) -> Dict[str, Any]:
        probed = {}
        if self.sim:
            for (r, c), is_hit in self.sim.probed_cells.items():
                probed[f"{r},{c}"] = "HIT" if is_hit else "MISS"

        return {
            "grid_size": self.grid_size,
            "probed_cells": probed,
            "total_ships": len(self.sim.ships) if self.sim else 3,
            "is_won": self.sim.is_all_discovered() if self.sim else False,
            "step": self.step_count,
            "max_steps": self.max_steps,
        }

    def available_actions(self) -> List[Dict[str, int]]:
        if self.is_done:
            return []
        actions = []
        for r in range(self.grid_size):
            for c in range(self.grid_size):
                if self.sim and (r, c) not in self.sim.probed_cells:
                    actions.append({"row": r, "col": c})
        return actions[:36]

    def execute(self, action: Any) -> Tuple[Dict[str, Any], float, bool, Dict[str, Any]]:
        self.step_count += 1
        if isinstance(action, dict):
            r = action.get("row", 0)
            c = action.get("col", 0)
        elif isinstance(action, (list, tuple)):
            r = int(action[0])
            c = int(action[1])
        else:
            r, c = 0, 0

        is_hit = self.sim.probe(r, c)
        info = {"row": r, "col": c, "hit": is_hit}

        if self.sim.is_all_discovered():
            self.is_done = True
            info["success"] = True
            return self.observe(), 10.0, True, info

        cost = 0.5 if is_hit else 1.0
        if self.step_count >= self.max_steps:
            self.is_done = True

        return self.observe(), -cost, self.is_done, info

    def is_terminal(self) -> bool:
        if not self.sim:
            return True
        return self.sim.is_all_discovered() or (self.step_count >= self.max_steps)

    def score(self) -> float:
        if not self.sim:
            return 0.0
        if self.sim.is_all_discovered():
            return 1.0
        total_ship_cells = len(self.sim._occupied_cells)
        hit_cells = sum(1 for c in self.sim._occupied_cells if self.sim.probed_cells.get(c, False))
        return round(hit_cells / max(1, total_ship_cells), 3)

    def _get_private_ground_truth(self) -> Dict[str, Any]:
        if not self.sim:
            return {}
        return self.sim.get_ground_truth()
