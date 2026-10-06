"""
ACRE Benchmark Lab: Mastermind Domain Adapter.
Hidden code breaking with exact and symbol match feedback.
Tests pure Value of Information (VOI), entropy reduction, and hypothesis-space pruning.
"""

from __future__ import annotations
import itertools
from typing import Dict, List, Any, Optional, Tuple

from src.acre.benchmarks.core.environment import (
    BenchmarkEnvironment,
    EnvironmentMetadata,
    BenchmarkCategory,
    EvaluationMode,
)
from src.pre_minecraft.environments.mastermind import MastermindSimulator


class MastermindDomainEnvironment(BenchmarkEnvironment):
    """
    Adapter wrapping MastermindSimulator for the generic BenchmarkEnvironment contract.
    """

    def __init__(self, code_length: int = 4, num_symbols: int = 6):
        metadata = EnvironmentMetadata(
            id="mastermind",
            name="Mastermind Code Breaker",
            description="Hidden code discovery under exact and partial feedback. Evaluates pure VOI and entropy reduction.",
            categories=[
                BenchmarkCategory.INFORMATION_GAIN,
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
            ground_truth_type="EXACT_DISCRETE_CODE",
        )
        super().__init__(metadata)
        self.code_length = code_length
        self.num_symbols = num_symbols
        self.sim: Optional[MastermindSimulator] = None
        self.max_steps = 10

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
        self.code_length = opts.get("code_length", self.code_length)
        self.num_symbols = opts.get("num_symbols", self.num_symbols)

        self.sim = MastermindSimulator(self.code_length, self.num_symbols, self.seed)
        return self.observe()

    def observe(self) -> Dict[str, Any]:
        history = []
        if self.sim:
            for g, exact, sym in self.sim.guesses_history:
                history.append({
                    "guess": list(g),
                    "exact_matches": exact,
                    "symbol_matches": sym,
                })
        return {
            "code_length": self.code_length,
            "num_symbols": self.num_symbols,
            "guesses_history": history,
            "is_solved": self.sim.is_solved if self.sim else False,
            "step": self.step_count,
            "max_steps": self.max_steps,
        }

    def available_actions(self) -> List[Tuple[int, ...]]:
        if self.is_done:
            return []
        # Return a sample of candidate guesses if full permutation space is large
        all_guesses = list(itertools.product(range(self.num_symbols), repeat=self.code_length))
        return all_guesses[:30]

    def execute(self, action: Any) -> Tuple[Dict[str, Any], float, bool, Dict[str, Any]]:
        self.step_count += 1
        if isinstance(action, (list, tuple)):
            guess = tuple(int(x) for x in action[:self.code_length])
        elif isinstance(action, dict):
            raw = action.get("guess", action.get("code", [0] * self.code_length))
            guess = tuple(int(x) for x in raw[:self.code_length])
        else:
            guess = (0,) * self.code_length

        exact, sym = self.sim.evaluate_guess(guess)
        info = {
            "guess": list(guess),
            "exact_matches": exact,
            "symbol_matches": sym,
        }

        if exact == self.code_length:
            self.is_done = True
            info["success"] = True
            return self.observe(), 10.0, True, info

        if self.step_count >= self.max_steps:
            self.is_done = True

        return self.observe(), -1.0, self.is_done, info

    def is_terminal(self) -> bool:
        return (self.sim is not None and self.sim.is_solved) or (self.step_count >= self.max_steps)

    def score(self) -> float:
        if self.sim and self.sim.is_solved:
            # Fewer guesses = higher score
            eff = max(0.2, 1.0 - (self.step_count / self.max_steps) * 0.5)
            return round(eff, 3)
        return 0.0

    def _get_private_ground_truth(self) -> Dict[str, Any]:
        if not self.sim:
            return {}
        return self.sim.get_ground_truth()
