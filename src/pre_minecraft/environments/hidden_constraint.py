"""
Environment D: Hidden Constraint Grid (Mini-Sudoku / Latin Square).
Focuses on deduction unlocking: revealing one key cell allows the symbolic
constraint engine to immediately deduce multiple other cells without additional queries.
Includes classical constraint propagation (AC-3 / MRV) and Oracle baselines.
"""

from __future__ import annotations
import copy
import random
from typing import Dict, List, Tuple, Any, Optional, Set

from src.acre.environments.base import AcreEnvironment
from src.acre.core.types import Observation, Action, ProvenanceRecord
from src.acre.core.statuses import ProvenanceType


class HiddenConstraintSimulator:
    """
    Physical simulation of a 4x4 Mini-Sudoku grid with hidden digits [1, 2, 3, 4].
    Row, column, and 2x2 block uniqueness constraints apply.
    """

    VALID_4X4_PATTERNS = [
        [
            [1, 2, 3, 4],
            [3, 4, 1, 2],
            [2, 1, 4, 3],
            [4, 3, 2, 1],
        ],
        [
            [1, 3, 4, 2],
            [4, 2, 1, 3],
            [2, 4, 3, 1],
            [3, 1, 2, 4],
        ],
        [
            [2, 1, 4, 3],
            [4, 3, 2, 1],
            [1, 2, 3, 4],
            [3, 4, 1, 2],
        ],
        [
            [3, 4, 1, 2],
            [1, 2, 3, 4],
            [4, 3, 2, 1],
            [2, 1, 4, 3],
        ],
    ]

    def __init__(self, size: int = 4, seed: int = 42):
        self.size = size
        self.seed = seed
        self._solution: List[List[int]] = []
        self.revealed: Dict[Tuple[int, int], int] = {}
        self.assigned: Dict[Tuple[int, int], int] = {}
        self.budget_spent: float = 0.0
        self.is_solved = False
        self.reset(seed)

    def reset(self, seed: Optional[int] = None):
        if seed is not None:
            self.seed = seed
        rng = random.Random(self.seed)

        # Select base pattern and permute digits and rows/cols within blocks
        base = copy.deepcopy(rng.choice(self.VALID_4X4_PATTERNS))
        perm = list(range(1, 5))
        rng.shuffle(perm)
        mapping = {i + 1: perm[i] for i in range(4)}

        self._solution = [[mapping[val] for val in row] for row in base]
        self.revealed.clear()
        self.assigned.clear()
        self.budget_spent = 0.0
        self.is_solved = False

    def probe_cell(self, r: int, c: int) -> int:
        """Probes a cell, revealing its authoritative ground-truth value."""
        val = self._solution[r][c]
        self.revealed[(r, c)] = val
        self.assigned[(r, c)] = val
        self.budget_spent += 1.0
        self._check_solved()
        return val

    def assign_cell(self, r: int, c: int, val: int) -> bool:
        """Assigns an agent-inferred value to cell."""
        self.assigned[(r, c)] = val
        self.budget_spent += 0.1
        self._check_solved()
        return val == self._solution[r][c]

    def _check_solved(self):
        if len(self.assigned) == self.size * self.size:
            all_correct = True
            for r in range(self.size):
                for c in range(self.size):
                    if self.assigned.get((r, c)) != self._solution[r][c]:
                        all_correct = False
                        break
            if all_correct:
                self.is_solved = True

    def get_ground_truth(self) -> Dict[str, Any]:
        """Privileged evaluation only."""
        return {
            "solution": copy.deepcopy(self._solution),
            "size": self.size,
        }


class HiddenConstraintEnvironment(AcreEnvironment):
    """
    Adapter exposing the Hidden Constraint Grid to ACRE.
    Actions:
      - probe_cell: cost 1.0
      - assign_cell: cost 0.1
    """

    def __init__(self, size: int = 4, seed: int = 42, initial_clues: int = 2):
        super().__init__(name="Hidden_Constraint_Grid", domain="Deduction_Unlocking")
        self.size = size
        self.initial_clues = initial_clues
        self.sim = HiddenConstraintSimulator(size=size, seed=seed)

    def reset(self, seed: Optional[int] = None) -> Dict[str, Any]:
        if seed is not None:
            self.seed = seed
        self.sim.reset(self.seed)
        return self.public_state()

    def initial_observations(self) -> List[Observation]:
        """Reveals initial seed clues."""
        rng = random.Random(self.seed)
        all_cells = [(r, c) for r in range(self.size) for c in range(self.size)]
        chosen = rng.sample(all_cells, self.initial_clues)

        obs = []
        for r, c in chosen:
            val = self.sim.probe_cell(r, c)
            obs.append(Observation(
                id=f"obs_init_{r}_{c}",
                variable=f"cell_{r}_{c}",
                value=val,
                source=f"initial_clue_({r},{c})",
                cost=0,
                provenance=ProvenanceRecord(origin_type=ProvenanceType.DIRECT_OBSERVATION, source_entity=f"clue_grid"),
            ))
        return obs

    def available_actions(self) -> List[Action]:
        actions = []
        for r in range(self.size):
            for c in range(self.size):
                if (r, c) not in self.sim.revealed:
                    actions.append(Action(
                        id=f"act_probe_{r}_{c}",
                        action_type="probe_cell",
                        target=f"cell_{r}_{c}",
                        parameters={"row": r, "col": c},
                        cost=1,
                    ))
                # Can assign any cell not yet assigned or re-assign
                for v in range(1, self.size + 1):
                    if self.sim.assigned.get((r, c)) != v:
                        actions.append(Action(
                            id=f"act_assign_{r}_{c}_{v}",
                            action_type="assign_cell",
                            target=f"cell_{r}_{c}",
                            parameters={"row": r, "col": c, "value": v},
                            cost=1,
                        ))
        return actions

    def execute(self, action: Action) -> Tuple[List[Observation], Dict[str, Any]]:
        obs: List[Observation] = []
        meta: Dict[str, Any] = {"success": True, "action_type": action.action_type}

        if action.action_type == "probe_cell":
            r = action.parameters["row"]
            c = action.parameters["col"]
            val = self.sim.probe_cell(r, c)
            obs.append(Observation(
                id=f"obs_probe_{r}_{c}",
                variable=f"cell_{r}_{c}",
                value=val,
                source=f"probe_({r},{c})",
                cost=action.cost,
                provenance=ProvenanceRecord(origin_type=ProvenanceType.DIRECT_OBSERVATION, source_entity=f"clue_probe"),
            ))
            meta["value"] = val
            meta["is_solved"] = self.sim.is_solved
        elif action.action_type == "assign_cell":
            r = action.parameters["row"]
            c = action.parameters["col"]
            val = action.parameters["value"]
            correct = self.sim.assign_cell(r, c, val)
            obs.append(Observation(
                id=f"obs_assign_{r}_{c}",
                variable=f"cell_{r}_{c}_assigned",
                value=val,
                source=f"assign_({r},{c})",
                cost=action.cost,
                provenance=ProvenanceRecord(origin_type=ProvenanceType.INTERVENTION_OUTCOME, source_entity=f"cell_assignment"),

            ))
            meta["is_correct"] = correct
            meta["is_solved"] = self.sim.is_solved
        else:
            meta["success"] = False
            meta["error"] = f"Unknown action: {action.action_type}"

        return obs, meta

    def public_state(self) -> Dict[str, Any]:
        return {
            "size": self.size,
            "revealed": {f"{r}_{c}": v for (r, c), v in self.sim.revealed.items()},
            "assigned": {f"{r}_{c}": v for (r, c), v in self.sim.assigned.items()},
            "budget_spent": self.sim.budget_spent,
            "is_solved": self.sim.is_solved,
        }

    def evaluation_state(self) -> Dict[str, Any]:
        return self.sim.get_ground_truth()


class ConstraintPropagationSolver:
    """
    Classical constraint propagation engine (AC-3 / forward checking).
    Used as an algorithmic baseline and for calculating deductive yield (VOI).
    """

    def __init__(self, size: int = 4):
        self.size = size
        self.peers: Dict[Tuple[int, int], Set[Tuple[int, int]]] = {}
        self._init_peers()

    def _init_peers(self):
        for r in range(self.size):
            for c in range(self.size):
                peer_set = set()
                # Row & Col
                for i in range(self.size):
                    if i != c:
                        peer_set.add((r, i))
                    if i != r:
                        peer_set.add((i, c))
                # 2x2 Block
                br, bc = (r // 2) * 2, (c // 2) * 2
                for dr in range(2):
                    for dc in range(2):
                        nr, nc = br + dr, bc + dc
                        if (nr, nc) != (r, c):
                            peer_set.add((nr, nc))
                self.peers[(r, c)] = peer_set

    def propagate(self, known: Dict[Tuple[int, int], int]) -> Tuple[Dict[Tuple[int, int], Set[int]], Dict[Tuple[int, int], int]]:
        """
        Runs unit propagation / AC-3.
        Returns (domains, newly_deduced).
        """
        domains: Dict[Tuple[int, int], Set[int]] = {
            (r, c): set(range(1, self.size + 1))
            for r in range(self.size) for c in range(self.size)
        }

        # Fix known values
        for cell, val in known.items():
            domains[cell] = {val}

        # Elimination loop
        changed = True
        while changed:
            changed = False
            for (r, c), dom in list(domains.items()):
                if len(dom) == 1:
                    fixed_val = next(iter(dom))
                    for peer in self.peers[(r, c)]:
                        if fixed_val in domains[peer]:
                            domains[peer].remove(fixed_val)
                            changed = True

            # Unit rule: if a number can only appear in one cell in a unit
            # (row, col, or block), assign it
            for unit in self._all_units():
                for val in range(1, self.size + 1):
                    possible_cells = [cell for cell in unit if val in domains[cell]]
                    if len(possible_cells) == 1:
                        cell = possible_cells[0]
                        if len(domains[cell]) > 1:
                            domains[cell] = {val}
                            changed = True

        newly_deduced = {
            cell: next(iter(dom))
            for cell, dom in domains.items()
            if len(dom) == 1 and cell not in known
        }
        return domains, newly_deduced

    def _all_units(self) -> List[List[Tuple[int, int]]]:
        units = []
        # Rows
        for r in range(self.size):
            units.append([(r, c) for c in range(self.size)])
        # Cols
        for c in range(self.size):
            units.append([(r, c) for r in range(self.size)])
        # Blocks
        for br in (0, 2):
            for bc in (0, 2):
                units.append([(br + dr, bc + dc) for dr in (0, 1) for dc in (0, 1)])
        return units

    def compute_deductive_yield(self, known: Dict[Tuple[int, int], int], candidate_cell: Tuple[int, int]) -> float:
        """
        Expected number of deduced cells if candidate_cell is probed,
        averaged over all currently plausible candidate values.
        """
        domains, _ = self.propagate(known)
        plausible_values = domains[candidate_cell]
        if not plausible_values or len(plausible_values) <= 1:
            return 0.0

        total_new_deductions = 0
        for val in plausible_values:
            hypothetical_known = dict(known)
            hypothetical_known[candidate_cell] = val
            _, newly_deduced = self.propagate(hypothetical_known)
            total_new_deductions += len(newly_deduced)

        return total_new_deductions / len(plausible_values)

    def select_best_probe(self, known: Dict[Tuple[int, int], int]) -> Optional[Tuple[int, int]]:
        """Selects the unrevealed cell that unlocks the highest deductive yield (VOI)."""
        best_cell = None
        best_yield = -1.0

        for r in range(self.size):
            for c in range(self.size):
                if (r, c) not in known:
                    yield_val = self.compute_deductive_yield(known, (r, c))
                    if yield_val > best_yield:
                        best_yield = yield_val
                        best_cell = (r, c)

        return best_cell


class OracleConstraintSolver:
    """Privileged Oracle knowing ground truth."""

    def __init__(self, ground_truth: Dict[str, Any]):
        self.solution = ground_truth["solution"]
        self.size = ground_truth["size"]

    def get_assignment(self, r: int, c: int) -> int:
        return self.solution[r][c]
