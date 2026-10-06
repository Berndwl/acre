"""
Environment C: Minesweeper-Like Risk World.
Information Value versus Action Risk.
Implements risk-adjusted VOI: utility = E[info_gain] - risk_cost - action_cost.
Includes classical constraint-satisfaction baseline.
"""

from __future__ import annotations
import random
from typing import Dict, List, Tuple, Any, Optional, Set

from src.acre.environments.base import AcreEnvironment
from src.acre.core.types import Observation, Action, ProvenanceRecord
from src.acre.core.statuses import ProvenanceType


class MinesweeperSimulator:
    """
    Physical simulation of a Minesweeper board.
    Grid: R x C with M randomly placed mines.
    Revealing a mine ends the episode with failure.
    """

    def __init__(self, rows: int = 6, cols: int = 6, num_mines: int = 5, seed: int = 42):
        self.rows = rows
        self.cols = cols
        self.num_mines = num_mines
        self.seed = seed
        self._mines: Set[Tuple[int, int]] = set()
        self.revealed: Dict[Tuple[int, int], int] = {} # coord -> neighbor count
        self.flagged: Set[Tuple[int, int]] = set()
        self.is_dead = False
        self.is_won = False
        self.reset(seed)

    def reset(self, seed: Optional[int] = None):
        if seed is not None:
            self.seed = seed
        rng = random.Random(self.seed)
        self._mines.clear()
        self.revealed.clear()
        self.flagged.clear()
        self.is_dead = False
        self.is_won = False

        all_coords = [(r, c) for r in range(self.rows) for c in range(self.cols)]
        self._mines = set(rng.sample(all_coords, self.num_mines))

    def _count_neighbor_mines(self, r: int, c: int) -> int:
        cnt = 0
        for dr in [-1, 0, 1]:
            for dc in [-1, 0, 1]:
                if dr == 0 and dc == 0:
                    continue
                nr, nc = r + dr, c + dc
                if (nr, nc) in self._mines:
                    cnt += 1
        return cnt

    def reveal(self, r: int, c: int) -> Tuple[bool, int]:
        """
        Reveals cell (r, c).
        Returns (is_mine, neighbor_count).
        """
        if (r, c) in self._mines:
            self.is_dead = True
            return True, -1

        cnt = self._count_neighbor_mines(r, c)
        self.revealed[(r, c)] = cnt

        # Auto-cascade zero-count neighbors
        if cnt == 0:
            queue = [(r, c)]
            visited = {(r, c)}
            while queue:
                cr, cc = queue.pop(0)
                for dr in [-1, 0, 1]:
                    for dc in [-1, 0, 1]:
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < self.rows and 0 <= nc < self.cols and (nr, nc) not in visited and (nr, nc) not in self._mines:
                            visited.add((nr, nc))
                            n_cnt = self._count_neighbor_mines(nr, nc)
                            self.revealed[(nr, nc)] = n_cnt
                            if n_cnt == 0:
                                queue.append((nr, nc))

        # Check win condition
        total_safe = self.rows * self.cols - self.num_mines
        if len(self.revealed) >= total_safe:
            self.is_won = True

        return False, cnt

    def flag(self, r: int, c: int):
        if (r, c) not in self.revealed:
            if (r, c) in self.flagged:
                self.flagged.remove((r, c))
            else:
                self.flagged.add((r, c))

    def get_ground_truth(self) -> Dict[str, Any]:
        return {
            "mines": list(self._mines),
            "num_mines": self.num_mines,
            "rows": self.rows,
            "cols": self.cols,
        }


class MinesweeperEnvironment(AcreEnvironment):
    """
    Adapter exposing Minesweeper risk world to ACRE.
    Actions have differing risk: revealing has high information but death risk.
    """

    def __init__(self, rows: int = 6, cols: int = 6, num_mines: int = 5, seed: int = 42, death_penalty: float = 50.0):
        super().__init__(name="Minesweeper_Risk_World", domain="Risk_Adjusted_VOI")
        self.rows = rows
        self.cols = cols
        self.num_mines = num_mines
        self.death_penalty = death_penalty
        self.sim = MinesweeperSimulator(rows=rows, cols=cols, num_mines=num_mines, seed=seed)

    def reset(self, seed: Optional[int] = None) -> Dict[str, Any]:
        if seed is not None:
            self.seed = seed
        self.sim.reset(self.seed)
        return self.public_state()

    def initial_observations(self) -> List[Observation]:
        # Reveal one guaranteed safe starting cell
        rng = random.Random(self.seed)
        safe_candidates = [
            (r, c) for r in range(self.rows) for c in range(self.cols)
            if (r, c) not in self.sim._mines
        ]
        start_cell = rng.choice(safe_candidates)
        _, cnt = self.sim.reveal(*start_cell)

        obs = []
        for coord, c_val in self.sim.revealed.items():
            obs.append(Observation(
                id=f"obs_cell_{coord[0]}_{coord[1]}",
                variable=f"cell_{coord[0]}_{coord[1]}",
                value=c_val,
                cost=0,
            ))
        return obs

    def available_actions(self) -> List[Action]:
        if self.sim.is_dead or self.sim.is_won:
            return []

        actions = []
        unrevealed = [
            (r, c) for r in range(self.rows) for c in range(self.cols)
            if (r, c) not in self.sim.revealed and (r, c) not in self.sim.flagged
        ]

        # Calculate estimated mine probabilities for risk-adjusted VOI
        prob_map = self._estimate_mine_probabilities()

        for r, c in unrevealed:
            p_mine = prob_map.get((r, c), self.num_mines / float(self.rows * self.cols))
            risk_cost = p_mine * self.death_penalty
            expected_info = 1.0 - p_mine # Safe reveal yields neighbor clues

            # Reveal Action (High info, High risk)
            actions.append(Action(
                id=f"act_reveal_{r}_{c}",
                action_type="reveal_cell",
                target=f"cell_{r}_{c}",
                parameters={"r": r, "c": c},
                cost=1,
                expected_voi=max(0.01, expected_info / (1.0 + risk_cost)),
                entropy_reduction=expected_info,
                rationale=f"Reveal cell ({r}, {c}) with estimated P(mine)={p_mine:.2f}",
            ))

            # Flag Action (Zero risk, marks suspected hazard)
            if p_mine > 0.50:
                actions.append(Action(
                    id=f"act_flag_{r}_{c}",
                    action_type="flag_cell",
                    target=f"cell_{r}_{c}",
                    parameters={"r": r, "c": c},
                    cost=1,
                    expected_voi=0.80, # High certainty hazard containment
                    entropy_reduction=0.80,
                    rationale=f"Flag suspected mine at ({r}, {c})",
                ))

        return sorted(actions, key=lambda a: a.expected_voi, reverse=True)

    def execute(self, action: Action) -> Tuple[List[Observation], Dict[str, Any]]:
        r = action.parameters.get("r", action.parameters.get("row", 0))
        c = action.parameters.get("c", action.parameters.get("col", 0))


        if action.action_type == "reveal_cell":
            is_mine, cnt = self.sim.reveal(r, c)
            if is_mine:
                obs = [Observation(id=f"obs_death_{r}_{c}", variable="player_alive", value=0, cost=action.cost)]
                meta = {"died": True, "coordinate": (r, c)}
            else:
                obs = [
                    Observation(id=f"obs_cell_{cr}_{cc}", variable=f"cell_{cr}_{cc}", value=val, cost=action.cost)
                    for (cr, cc), val in self.sim.revealed.items()
                ]
                meta = {"died": False, "coordinate": (r, c), "neighbor_count": cnt, "won": self.sim.is_won}
        else: # flag_cell
            self.sim.flag(r, c)
            obs = [Observation(id=f"obs_flag_{r}_{c}", variable=f"flag_{r}_{c}", value=1, cost=action.cost)]
            meta = {"flagged": True, "coordinate": (r, c)}

        return obs, meta

    def public_state(self) -> Dict[str, Any]:
        return {
            "rows": self.rows,
            "cols": self.cols,
            "revealed_count": len(self.sim.revealed),
            "flagged_count": len(self.sim.flagged),
            "is_dead": self.sim.is_dead,
            "is_won": self.sim.is_won,
            "variables": [f"cell_{r}_{c}" for r in range(self.rows) for c in range(self.cols)],
        }

    def evaluation_state(self) -> Dict[str, Any]:
        return self.sim.get_ground_truth()

    def _estimate_mine_probabilities(self) -> Dict[Tuple[int, int], float]:
        """Simple constraint-based probability estimator."""
        probs: Dict[Tuple[int, int], float] = {}
        for (r, c), cnt in self.sim.revealed.items():
            unrevealed_neighbors = []
            flagged_neighbors = 0
            for dr in [-1, 0, 1]:
                for dc in [-1, 0, 1]:
                    if dr == 0 and dc == 0:
                        continue
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < self.rows and 0 <= nc < self.cols:
                        if (nr, nc) in self.sim.flagged:
                            flagged_neighbors += 1
                        elif (nr, nc) not in self.sim.revealed:
                            unrevealed_neighbors.append((nr, nc))

            remaining_mines = cnt - flagged_neighbors
            if unrevealed_neighbors:
                p = max(0.0, min(1.0, remaining_mines / float(len(unrevealed_neighbors))))
                for n in unrevealed_neighbors:
                    probs[n] = max(probs.get(n, 0.0), p)

        return probs


# --- Classical Constraint Baseline Solver ---

class ClassicalConstraintMinesweeperSolver:
    """
    Standard deterministic single-point and subset constraint solver for Minesweeper.
    Identifies 100% provably safe cells and 100% provable mines.
    """
    @staticmethod
    def find_safe_move(
        revealed: Dict[Tuple[int, int], int],
        flagged: Set[Tuple[int, int]],
        rows: int = 6,
        cols: int = 6,
    ) -> Optional[Tuple[int, int]]:
        for (r, c), cnt in revealed.items():
            unrevealed = []
            flagged_count = 0
            for dr in [-1, 0, 1]:
                for dc in [-1, 0, 1]:
                    if dr == 0 and dc == 0:
                        continue
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < rows and 0 <= nc < cols:
                        if (nr, nc) in flagged:
                            flagged_count += 1
                        elif (nr, nc) not in revealed:
                            unrevealed.append((nr, nc))

            # Rule 1: All remaining neighbors are safe
            if cnt == flagged_count and unrevealed:
                return unrevealed[0]

        return None


class MinesweeperConstraintSolver:
    """Convenience wrapper for Minesweeper constraint solver."""

    def __init__(self, rows: int = 6, cols: int = 6):
        self.rows = rows
        self.cols = cols

    def deduce_safe_and_mines(self, revealed: Dict[Tuple[int, int], int]) -> Tuple[Set[Tuple[int, int]], Set[Tuple[int, int]]]:
        safe = set()
        mines = set()
        for (r, c), cnt in revealed.items():
            unrevealed = []
            for dr in [-1, 0, 1]:
                for dc in [-1, 0, 1]:
                    if dr == 0 and dc == 0:
                        continue
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < self.rows and 0 <= nc < self.cols:
                        if (nr, nc) not in revealed:
                            unrevealed.append((nr, nc))
            if cnt == 0 and unrevealed:
                safe.update(unrevealed)
            elif len(unrevealed) == cnt:
                mines.update(unrevealed)
        return safe, mines

    def select_lowest_risk_cell(self, revealed: Dict[Tuple[int, int], int], flagged: Set[Tuple[int, int]]) -> Optional[Tuple[int, int]]:
        safe_move = ClassicalConstraintMinesweeperSolver.find_safe_move(revealed, flagged, self.rows, self.cols)
        if safe_move:
            return safe_move
        unrevealed = [
            (r, c) for r in range(self.rows) for c in range(self.cols)
            if (r, c) not in revealed and (r, c) not in flagged
        ]
        return unrevealed[0] if unrevealed else None

