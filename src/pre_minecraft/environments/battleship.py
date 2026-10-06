"""
Environment B: Battleship-Like Hidden Spatial World.
Spatial hypothesis management, local vs global information value,
and persistent spatial regularities across episodes.
"""

from __future__ import annotations
import random
from typing import Dict, List, Tuple, Any, Optional, Set

from src.acre.environments.base import AcreEnvironment
from src.acre.core.types import Observation, Action, ProvenanceRecord
from src.acre.core.statuses import ProvenanceType


class BattleshipSimulator:
    """
    Physical simulation of a hidden spatial grid with occupied clusters.
    Generates ships with a hidden structural regularity: e.g. ships prefer center coordinates.
    """

    def __init__(self, grid_size: int = 6, seed: int = 42, center_bias: float = 0.70):
        self.grid_size = grid_size
        self.seed = seed
        self.center_bias = center_bias
        self._occupied_cells: Set[Tuple[int, int]] = set()
        self.probed_cells: Dict[Tuple[int, int], bool] = {}
        self.ships: List[List[Tuple[int, int]]] = []
        self.reset(seed)

    def reset(self, seed: Optional[int] = None):
        if seed is not None:
            self.seed = seed
        rng = random.Random(self.seed)
        self._occupied_cells.clear()
        self.probed_cells.clear()
        self.ships.clear()

        # Place 3 ships of sizes 3, 2, 2
        ship_sizes = [3, 2, 2]
        for sz in ship_sizes:
            placed = False
            for _ in range(100):
                # Center bias regularity
                if rng.random() < self.center_bias:
                    r = rng.randint(1, self.grid_size - 2)
                    c = rng.randint(1, self.grid_size - 2)
                else:
                    r = rng.randint(0, self.grid_size - 1)
                    c = rng.randint(0, self.grid_size - 1)

                horizontal = rng.choice([True, False])
                cells = []
                valid = True
                for i in range(sz):
                    nr = r if horizontal else r + i
                    nc = c + i if horizontal else c
                    if nr >= self.grid_size or nc >= self.grid_size or (nr, nc) in self._occupied_cells:
                        valid = False
                        break
                    cells.append((nr, nc))

                if valid:
                    for cell in cells:
                        self._occupied_cells.add(cell)
                    self.ships.append(cells)
                    placed = True
                    break

    def probe(self, r: int, c: int) -> bool:
        """Returns True if cell is occupied, False otherwise."""
        is_hit = (r, c) in self._occupied_cells
        self.probed_cells[(r, c)] = is_hit
        return is_hit

    def is_all_discovered(self) -> bool:
        return self._occupied_cells.issubset(self.probed_cells.keys())

    def get_ground_truth(self) -> Dict[str, Any]:
        return {
            "occupied_cells": list(self._occupied_cells),
            "ships": self.ships,
            "grid_size": self.grid_size,
        }


class BattleshipEnvironment(AcreEnvironment):
    """
    Adapter exposing Battleship spatial grid to ACRE.
    Cells are anonymous: cell_r_c.
    """

    def __init__(self, grid_size: int = 6, seed: int = 42):
        super().__init__(name="Battleship_Spatial_World", domain="Spatial_Uncertainty")
        self.grid_size = grid_size
        self.sim = BattleshipSimulator(grid_size=grid_size, seed=seed)

    def reset(self, seed: Optional[int] = None) -> Dict[str, Any]:
        if seed is not None:
            self.seed = seed
        self.sim.reset(self.seed)
        return self.public_state()

    def initial_observations(self) -> List[Observation]:
        return [
            Observation(
                id="obs_spatial_init",
                variable="grid_initialized",
                value=1,
                source="grid_sensor",
                cost=0,
            )
        ]

    def available_actions(self) -> List[Action]:
        actions = []
        for r in range(self.grid_size):
            for c in range(self.grid_size):
                if (r, c) not in self.sim.probed_cells:
                    actions.append(Action(
                        id=f"act_probe_{r}_{c}",
                        action_type="probe_cell",
                        target=f"cell_{r}_{c}",
                        parameters={"r": r, "c": c},
                        cost=1,
                        rationale=f"Probe spatial coordinate ({r}, {c})",
                    ))
        return actions

    def execute(self, action: Action) -> Tuple[List[Observation], Dict[str, Any]]:
        r = action.parameters["r"]
        c = action.parameters["c"]
        is_hit = self.sim.probe(r, c)

        obs = [
            Observation(
                id=f"obs_cell_{r}_{c}",
                variable=f"cell_{r}_{c}",
                value=1 if is_hit else 0,
                cost=action.cost,
            )
        ]
        meta = {
            "coordinate": (r, c),
            "is_hit": is_hit,
            "hits_count": sum(1 for v in self.sim.probed_cells.values() if v),
            "all_ships_sunk": self.sim.is_all_discovered(),
        }
        return obs, meta

    def public_state(self) -> Dict[str, Any]:
        return {
            "grid_size": self.grid_size,
            "probed_cells_count": len(self.sim.probed_cells),
            "hits_count": sum(1 for v in self.sim.probed_cells.values() if v),
            "is_completed": self.sim.is_all_discovered(),
            "variables": [f"cell_{r}_{c}" for r in range(self.grid_size) for c in range(self.grid_size)],
        }

    def evaluation_state(self) -> Dict[str, Any]:
        return self.sim.get_ground_truth()


# --- Classical Solvers for Baseline Comparison ---

class ProbabilityDensityBattleshipSolver:
    """
    Standard Hunt/Target and probability density search for Battleship.
    Prioritizes neighbors of confirmed hits; otherwise probes center tiles.
    """
    @staticmethod
    def select_probe(
        probed_cells: Dict[Tuple[int, int], bool],
        grid_size: int = 6,
        learned_spatial_prior: Optional[Dict[Tuple[int, int], float]] = None,
    ) -> Tuple[int, int]:
        unprobed = [
            (r, c) for r in range(grid_size) for c in range(grid_size)
            if (r, c) not in probed_cells
        ]
        if not unprobed:
            return (0, 0)

        # 1. Target Mode: Check immediate neighbors of un-sunk hits
        hits = [coord for coord, is_hit in probed_cells.items() if is_hit]
        target_candidates = []
        for hr, hc in hits:
            for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                nr, nc = hr + dr, hc + dc
                if (nr, nc) in unprobed and (nr, nc) not in target_candidates:
                    target_candidates.append((nr, nc))

        if target_candidates:
            return target_candidates[0]

        # 2. Hunt Mode: Use learned spatial prior or center bias
        if learned_spatial_prior:
            return max(unprobed, key=lambda coord: learned_spatial_prior.get(coord, 0.1))

        # Default center-preference heuristic
        def center_dist(coord):
            r, c = coord
            mid = (grid_size - 1) / 2.0
            return -((r - mid)**2 + (c - mid)**2)

        return max(unprobed, key=center_dist)


class BattleshipProbabilitySolver:
    """Convenience wrapper for Battleship probability density solver."""

    def __init__(self, rows: int = 6, cols: int = 6, ships: Optional[List[Any]] = None):
        self.rows = rows
        self.cols = cols
        self.ships = ships or []

    def select_next_probe(self, probed_cells: Dict[Tuple[int, int], Any]) -> Optional[Tuple[int, int]]:
        flat_probed = {k: (v[0] if isinstance(v, (tuple, list)) else bool(v)) for k, v in probed_cells.items()}
        probe = ProbabilityDensityBattleshipSolver.select_probe(flat_probed, grid_size=self.rows)
        return probe if probe not in flat_probed else None


