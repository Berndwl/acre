"""
ACRE Benchmark Lab: Hidden Constraint Domain Adapter.
Mini-Sudoku / Latin Square constraint grid.
Evaluates deduction unlocking: revealing one key cell allows the symbolic constraint engine
to immediately deduce multiple other cells without additional queries.
"""

from __future__ import annotations
from typing import Dict, List, Any, Optional, Tuple

from src.acre.benchmarks.core.environment import (
    BenchmarkEnvironment,
    EnvironmentMetadata,
    BenchmarkCategory,
    EvaluationMode,
)
from src.pre_minecraft.environments.hidden_constraint import HiddenConstraintSimulator


class HiddenConstraintDomainEnvironment(BenchmarkEnvironment):
    """
    Adapter wrapping HiddenConstraintSimulator for the generic BenchmarkEnvironment contract.
    """

    def __init__(self, size: int = 4):
        metadata = EnvironmentMetadata(
            id="hidden_constraint",
            name="Hidden Constraint Grid",
            description="4x4 Mini-Sudoku deduction puzzle. Evaluates deduction cascading and active clue acquisition.",
            categories=[
                BenchmarkCategory.INFORMATION_GAIN,
                BenchmarkCategory.DISCOVERY,
                BenchmarkCategory.WORLD_MODEL,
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
            ground_truth_type="CONSTRAINT_SATISFACTION_GRID",
        )
        super().__init__(metadata)
        self.size = size
        self.sim: Optional[HiddenConstraintSimulator] = None
        self.max_steps = 16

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
        self.size = opts.get("size", self.size)

        self.sim = HiddenConstraintSimulator(self.size, self.seed)
        return self.observe()

    def observe(self) -> Dict[str, Any]:
        revealed_cells = {}
        assigned_cells = {}
        if self.sim:
            for (r, c), val in self.sim.revealed.items():
                revealed_cells[f"{r},{c}"] = val
            for (r, c), val in self.sim.assigned.items():
                assigned_cells[f"{r},{c}"] = val

        return {
            "size": self.size,
            "revealed_cells": revealed_cells,
            "assigned_cells": assigned_cells,
            "is_solved": self.sim.is_solved if self.sim else False,
            "step": self.step_count,
            "max_steps": self.max_steps,
        }

    def available_actions(self) -> List[Dict[str, Any]]:
        if self.is_done:
            return []
        actions = []
        for r in range(self.size):
            for c in range(self.size):
                coord = (r, c)
                if self.sim and coord not in self.sim.revealed:
                    actions.append({"action": "query_cell", "row": r, "col": c})
                if self.sim and coord not in self.sim.assigned:
                    for val in range(1, self.size + 1):
                        actions.append({"action": "assign_cell", "row": r, "col": c, "value": val})
        return actions[:32]

    def execute(self, action: Any) -> Tuple[Dict[str, Any], float, bool, Dict[str, Any]]:
        self.step_count += 1
        if isinstance(action, dict):
            act_type = action.get("action", "query_cell")
            r = action.get("row", 0)
            c = action.get("col", 0)
            val = action.get("value", 1)
        else:
            act_type = "query_cell"
            r, c, val = 0, 0, 1

        info = {"action": act_type, "row": r, "col": c, "value": val}

        if act_type == "query_cell":
            val_revealed = self.sim.probe_cell(r, c)
            info["revealed_value"] = val_revealed
            cost = 1.0
            return self.observe(), -cost, self.is_terminal(), info
        else:
            success = self.sim.assign_cell(r, c, val)
            info["assign_success"] = success
            if self.sim.is_solved:
                self.is_done = True
                return self.observe(), 10.0, True, info
            cost = 0.5 if success else 2.0
            if self.step_count >= self.max_steps:
                self.is_done = True
            return self.observe(), -cost, self.is_done, info

    def is_terminal(self) -> bool:
        if not self.sim:
            return True
        return self.sim.is_solved or (self.step_count >= self.max_steps)

    def score(self) -> float:
        if not self.sim:
            return 0.0
        if self.sim.is_solved:
            return 1.0
        total_cells = self.size * self.size
        correct = sum(
            1 for (r, c), v in self.sim.assigned.items()
            if self.sim._solution and self.sim._solution[r][c] == v
        )
        return round(correct / max(1, total_cells), 3)

    def _get_private_ground_truth(self) -> Dict[str, Any]:
        if not self.sim:
            return {}
        return self.sim.get_ground_truth()
