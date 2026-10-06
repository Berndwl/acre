"""
ACRE Benchmark Lab: Minesweeper Domain Adapter.
Information Value versus Action Risk under partial observability.
Evaluates risk-adjusted VOI: utility = E[info_gain] - risk_cost - action_cost.
"""

from __future__ import annotations
from typing import Dict, List, Any, Optional, Tuple

from src.acre.benchmarks.core.environment import (
    BenchmarkEnvironment,
    EnvironmentMetadata,
    BenchmarkCategory,
    EvaluationMode,
)
from src.pre_minecraft.environments.minesweeper import MinesweeperSimulator


class MinesweeperDomainEnvironment(BenchmarkEnvironment):
    """
    Adapter wrapping MinesweeperSimulator for the generic BenchmarkEnvironment contract.
    """

    def __init__(self, rows: int = 6, cols: int = 6, num_mines: int = 5):
        metadata = EnvironmentMetadata(
            id="minesweeper",
            name="Minesweeper Risk World",
            description="Active exploration under lethal penalty. Evaluates risk-adjusted VOI vs standard constraint solvers.",
            categories=[
                BenchmarkCategory.INFORMATION_GAIN,
                BenchmarkCategory.ROBUSTNESS,
                BenchmarkCategory.DISCOVERY,
            ],
            capabilities_tested={
                "voi": True,
                "memory": True,
                "skills": False,
                "mismatch": False,
                "unknown_unknown": False,
                "routing": False,
            },
            supported_agents=["Random", "Qwen Only", "ACRE Fresh", "Adaptive ACRE", "Oracle"],
            supports_semantic_mode=True,
            supports_anonymous_mode=True,
            supports_remapped_mode=False,
            supports_persistence=True,
            supports_skills=False,
            supports_world_shift=False,
            supports_batch=True,
            ground_truth_type="BINARY_GRID_HAZARD",
        )
        super().__init__(metadata)
        self.rows = rows
        self.cols = cols
        self.num_mines = num_mines
        self.sim: Optional[MinesweeperSimulator] = None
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
        self.rows = opts.get("rows", self.rows)
        self.cols = opts.get("cols", self.cols)
        self.num_mines = opts.get("num_mines", self.num_mines)

        self.sim = MinesweeperSimulator(self.rows, self.cols, self.num_mines, self.seed)
        # Reveal one guaranteed safe opening cell (matching legacy MinesweeperEnvironment)
        import random
        safe_candidates = [
            (r, c) for r in range(self.rows) for c in range(self.cols)
            if (r, c) not in self.sim._mines
        ]
        if safe_candidates:
            rng = random.Random(self.seed)
            start_cell = rng.choice(safe_candidates)
            self.sim.reveal(*start_cell)
        return self.observe()

    def observe(self) -> Dict[str, Any]:
        grid = {}
        if self.sim:
            for (r, c), count in self.sim.revealed.items():
                grid[f"{r},{c}"] = count
            for (r, c) in self.sim.flagged:
                grid[f"{r},{c}"] = "FLAG"

        return {
            "rows": self.rows,
            "cols": self.cols,
            "num_mines": self.num_mines,
            "revealed_cells": grid,
            "is_dead": self.sim.is_dead if self.sim else False,
            "is_won": self.sim.is_won if self.sim else False,
            "step": self.step_count,
            "max_steps": self.max_steps,
        }

    def available_actions(self) -> List[Dict[str, Any]]:
        if self.is_done:
            return []
        actions = []
        for r in range(self.rows):
            for c in range(self.cols):
                coord = (r, c)
                if self.sim and coord not in self.sim.revealed and coord not in self.sim.flagged:
                    actions.append({"action": "reveal", "row": r, "col": c})
                    actions.append({"action": "flag", "row": r, "col": c})
        return actions[:40]

    def execute(self, action: Any) -> Tuple[Dict[str, Any], float, bool, Dict[str, Any]]:
        self.step_count += 1
        if isinstance(action, dict):
            act_type = action.get("action", "reveal")
            r = action.get("row", 0)
            c = action.get("col", 0)
        else:
            act_type = "reveal"
            r, c = 0, 0

        info = {"action": act_type, "row": r, "col": c}

        if act_type == "flag":
            self.sim.flag(r, c)
            return self.observe(), 0.0, self.is_terminal(), info

        is_mine, count = self.sim.reveal(r, c)
        if is_mine:
            self.is_done = True
            info["hit_mine"] = True
            return self.observe(), -20.0, True, info

        if self.sim.is_won:
            self.is_done = True
            info["won"] = True
            return self.observe(), 20.0, True, info

        if self.step_count >= self.max_steps:
            self.is_done = True

        return self.observe(), 1.0, self.is_done, info

    def is_terminal(self) -> bool:
        if not self.sim:
            return True
        return self.sim.is_dead or self.sim.is_won or (self.step_count >= self.max_steps)

    def score(self) -> float:
        if not self.sim:
            return 0.0
        if self.sim.is_dead:
            return 0.0
        if self.sim.is_won:
            return 1.0
        total_safe = (self.rows * self.cols) - self.num_mines
        revealed_safe = len(self.sim.revealed)
        return round(min(1.0, revealed_safe / max(1, total_safe)), 3)

    def _get_private_ground_truth(self) -> Dict[str, Any]:
        if not self.sim:
            return {}
        return self.sim.get_ground_truth()
