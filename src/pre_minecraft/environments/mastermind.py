"""
Environment A: Mastermind-Like Hidden Code.
Pure hypothesis-space reduction in an anonymous symbol world.
Includes Knuth/Entropy-maximizing classical solver and Oracle baseline.
"""

from __future__ import annotations
import itertools
import math
import random
from typing import Dict, List, Tuple, Any, Optional

from src.acre.environments.base import AcreEnvironment
from src.acre.core.types import Observation, Action, ProvenanceRecord
from src.acre.core.statuses import ProvenanceType


class MastermindSimulator:
    """
    Physical simulation of a hidden code breaker game.
    Hidden code: Tuple of L integers in [0, K-1].
    Anonymous feedback: exact_matches, symbol_matches.
    """

    def __init__(self, code_length: int = 4, num_symbols: int = 6, seed: int = 42):
        self.code_length = code_length
        self.num_symbols = num_symbols
        self.seed = seed
        self._secret_code: Tuple[int, ...] = (0, 0, 0, 0)
        self.guesses_history: List[Tuple[Tuple[int, ...], int, int]] = []
        self.is_solved = False
        self.reset(seed)

    def reset(self, seed: Optional[int] = None):
        if seed is not None:
            self.seed = seed
        rng = random.Random(self.seed)
        self._secret_code = tuple(rng.randint(0, self.num_symbols - 1) for _ in range(self.code_length))
        self.guesses_history.clear()
        self.is_solved = False

    def evaluate_guess(self, guess: Tuple[int, ...]) -> Tuple[int, int]:
        """Returns (exact_matches, symbol_matches)."""
        exact = sum(1 for g, s in zip(guess, self._secret_code) if g == s)
        guess_counts: Dict[int, int] = {}
        secret_counts: Dict[int, int] = {}

        for g, s in zip(guess, self._secret_code):
            if g != s:
                guess_counts[g] = guess_counts.get(g, 0) + 1
                secret_counts[s] = secret_counts.get(s, 0) + 1

        symbol_matches = sum(min(guess_counts.get(k, 0), secret_counts.get(k, 0)) for k in guess_counts)
        self.guesses_history.append((guess, exact, symbol_matches))
        if exact == self.code_length:
            self.is_solved = True
        return exact, symbol_matches

    def get_ground_truth(self) -> Dict[str, Any]:
        """Privileged evaluation only."""
        return {
            "secret_code": list(self._secret_code),
            "code_length": self.code_length,
            "num_symbols": self.num_symbols,
        }


class MastermindEnvironment(AcreEnvironment):
    """
    Adapter exposing Mastermind as an AcreEnvironment.
    Variables and guesses use anonymous identifiers: sym_0..sym_5, pos_0..pos_3.
    """

    def __init__(self, code_length: int = 4, num_symbols: int = 6, seed: int = 42):
        super().__init__(name="Mastermind_Hidden_Code", domain="Hypothesis_Elimination")
        self.code_length = code_length
        self.num_symbols = num_symbols
        self.sim = MastermindSimulator(code_length=code_length, num_symbols=num_symbols, seed=seed)
        self.all_possible_codes = list(itertools.product(range(num_symbols), repeat=code_length))
        self.candidate_hypotheses = list(self.all_possible_codes)

    def reset(self, seed: Optional[int] = None) -> Dict[str, Any]:
        if seed is not None:
            self.seed = seed
        self.sim.reset(self.seed)
        self.candidate_hypotheses = list(self.all_possible_codes)
        return self.public_state()

    def initial_observations(self) -> List[Observation]:
        return [
            Observation(
                id="obs_mastermind_init",
                variable="code_unsolved",
                value=1,
                source="mastermind_board",
                cost=0,
                provenance=ProvenanceRecord(origin_type=ProvenanceType.DIRECT_OBSERVATION, source_entity="board"),
            )
        ]

    def available_actions(self) -> List[Action]:
        # Offer candidate guesses
        sample_guesses = random.Random(self.seed).sample(self.candidate_hypotheses, min(10, len(self.candidate_hypotheses)))
        actions = []
        for g in sample_guesses:
            code_str = "-".join(f"sym_{x}" for x in g)
            actions.append(Action(
                id=f"act_guess_{code_str}",
                action_type="guess_code",
                target=code_str,
                parameters={"guess": list(g)},
                cost=1,
                rationale=f"Test hypothesis code {code_str}",
            ))
        return actions

    def execute(self, action: Action) -> Tuple[List[Observation], Dict[str, Any]]:
        guess = tuple(action.parameters["guess"])
        exact, sym_matches = self.sim.evaluate_guess(guess)

        # Eliminate candidates inconsistent with feedback
        new_candidates = []
        for cand in self.candidate_hypotheses:
            cand_exact, cand_sym = self._simulate_feedback(guess, cand)
            if cand_exact == exact and cand_sym == sym_matches:
                new_candidates.append(cand)
        self.candidate_hypotheses = new_candidates

        obs = [
            Observation(
                id=f"obs_exact_{exact}_{len(self.sim.guesses_history)}",
                variable=f"exact_matches",
                value=exact,
                cost=action.cost,
            ),
            Observation(
                id=f"obs_sym_{sym_matches}_{len(self.sim.guesses_history)}",
                variable=f"symbol_matches",
                value=sym_matches,
                cost=action.cost,
            ),
            Observation(
                id=f"obs_solved_{int(self.sim.is_solved)}",
                variable="code_solved",
                value=1 if self.sim.is_solved else 0,
                cost=action.cost,
            )
        ]
        meta = {
            "exact": exact,
            "symbol_matches": sym_matches,
            "remaining_candidates": len(self.candidate_hypotheses),
            "is_solved": self.sim.is_solved,
        }
        return obs, meta

    def public_state(self) -> Dict[str, Any]:
        return {
            "code_length": self.code_length,
            "num_symbols": self.num_symbols,
            "guesses_count": len(self.sim.guesses_history),
            "remaining_hypothesis_space": len(self.candidate_hypotheses),
            "is_solved": self.sim.is_solved,
            "variables": [f"pos_{i}" for i in range(self.code_length)],
        }

    def evaluation_state(self) -> Dict[str, Any]:
        return self.sim.get_ground_truth()

    @staticmethod
    def _simulate_feedback(guess: Tuple[int, ...], code: Tuple[int, ...]) -> Tuple[int, int]:
        exact = sum(1 for g, s in zip(guess, code) if g == s)
        gc: Dict[int, int] = {}
        sc: Dict[int, int] = {}
        for g, s in zip(guess, code):
            if g != s:
                gc[g] = gc.get(g, 0) + 1
                sc[s] = sc.get(s, 0) + 1
        sym = sum(min(gc.get(k, 0), sc.get(k, 0)) for k in gc)
        return exact, sym


# --- Classical Solvers for Baseline Comparison ---

class ClassicalEntropyMastermindSolver:
    """
    Entropy-maximizing solver (Knuth/Shannon information minimax).
    Selects the guess that maximizes expected Shannon entropy reduction over remaining candidates.
    """
    @staticmethod
    def select_guess(
        candidates: List[Tuple[int, ...]],
        all_codes: List[Tuple[int, ...]],
    ) -> Tuple[int, ...]:
        if len(candidates) <= 2:
            return candidates[0]

        best_guess = candidates[0]
        max_entropy = -1.0

        # Sample pool to keep computation fast
        pool = candidates if len(candidates) < 100 else random.sample(candidates, 60)

        for guess in pool:
            partitions: Dict[Tuple[int, int], int] = {}
            for cand in candidates:
                fb = MastermindEnvironment._simulate_feedback(guess, cand)
                partitions[fb] = partitions.get(fb, 0) + 1

            total = len(candidates)
            entropy = -sum((cnt / total) * math.log2(cnt / total) for cnt in partitions.values())

            if entropy > max_entropy:
                max_entropy = entropy
                best_guess = guess

        return best_guess


class KnuthEntropySolver:
    """Convenience wrapper for Knuth/Shannon entropy solver."""

    def __init__(self, code_length: int = 4, num_symbols: int = 6):
        self.code_length = code_length
        self.num_symbols = num_symbols
        self.all_codes = list(itertools.product(range(num_symbols), repeat=code_length))
        self.candidates = list(self.all_codes)

    def select_next_guess(self, history: List[Any]) -> Tuple[int, ...]:
        cands = list(self.all_codes)
        for guess, exact, sym in history:
            cands = [
                c for c in cands
                if MastermindEnvironment._simulate_feedback(guess, c) == (exact, sym)
            ]
        self.candidates = cands
        return ClassicalEntropyMastermindSolver.select_guess(self.candidates, self.all_codes)

