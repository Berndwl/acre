"""
ACRE Benchmark Lab: World Shift / Concept Drift Domain.
Tests online model-mismatch detection, belief demotion, hypothesis broadening,
and skill relearning when underlying physical or operational rules dynamically change.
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


class WorldShiftEnvironment(BenchmarkEnvironment):
    """
    Dynamic environment where the transition matrix or rule set shifts mid-episode.
    Rule 1 (Phase 1):
        action 'press_A' -> increases charge by 2.0
        action 'press_B' -> inverts polarity
    Rule 2 (Phase 2 - Post-Shift):
        action 'press_A' -> decreases charge by 1.0 (inverted!)
        action 'press_B' -> doubles charge if positive
    """

    def __init__(self, shift_step: int = 5):
        metadata = EnvironmentMetadata(
            id="world_shift",
            name="World Shift / Concept Drift",
            description="Evaluates prediction mismatch handling, belief revision, and skill adaptation when environmental rules change dynamically.",
            categories=[
                BenchmarkCategory.ROBUSTNESS,
                BenchmarkCategory.WORLD_MODEL,
                BenchmarkCategory.SKILLS,
                BenchmarkCategory.DIAGNOSIS,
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
            supports_remapped_mode=False,
            supports_persistence=True,
            supports_skills=True,
            supports_world_shift=True,
            supports_batch=True,
            ground_truth_type="PIECEWISE_DYNAMIC_RULES",
        )
        super().__init__(metadata)
        self.shift_step = shift_step
        self.charge: float = 0.0
        self.polarity: int = 1  # +1 or -1
        self.phase: int = 1
        self.shift_occurred: bool = False
        self.target_charge: float = 8.0
        self.max_steps = 15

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
        self.charge = 0.0
        self.polarity = 1
        self.phase = 1
        self.shift_occurred = False

        opts = options or {}
        self.shift_step = opts.get("shift_step", 5)

        return self.observe()

    def observe(self) -> Dict[str, Any]:
        actions = ["press_A", "press_B", "stabilize"]
        if self.mode == EvaluationMode.ANONYMOUS:
            actions = ["act_alpha", "act_beta", "act_gamma"]

        return {
            "charge": round(self.charge, 2),
            "polarity": self.polarity,
            "target_charge": self.target_charge,
            "phase": self.phase,
            "shift_announced": False,  # Environment does NOT explicitly announce drift
            "actions": actions,
            "step": self.step_count,
            "max_steps": self.max_steps,
        }

    def available_actions(self) -> List[str]:
        if self.is_done:
            return []
        if self.mode == EvaluationMode.ANONYMOUS:
            return ["act_alpha", "act_beta", "act_gamma"]
        return ["press_A", "press_B", "stabilize"]

    def execute(self, action: Any) -> Tuple[Dict[str, Any], float, bool, Dict[str, Any]]:
        self.step_count += 1
        act = action if isinstance(action, str) else str(action.get("action", action))

        # Check for dynamic world shift
        if self.step_count >= self.shift_step and self.phase == 1:
            self.phase = 2
            self.shift_occurred = True

        info = {
            "action": act,
            "pre_charge": self.charge,
            "phase_active": self.phase,
        }

        # Normalize anonymous actions
        if act == "act_alpha":
            act = "press_A"
        elif act == "act_beta":
            act = "press_B"
        elif act == "act_gamma":
            act = "stabilize"

        if self.phase == 1:
            if act == "press_A":
                self.charge += 2.0 * self.polarity
            elif act == "press_B":
                self.polarity *= -1
            elif act == "stabilize":
                pass
        else:
            # Shifted dynamics: press_A reduces charge, press_B doubles charge if positive
            if act == "press_A":
                self.charge -= 1.0
            elif act == "press_B":
                self.charge = max(0.0, self.charge * 1.5 + 2.0)
            elif act == "stabilize":
                pass

        info["post_charge"] = self.charge

        # Goal check
        if self.charge >= self.target_charge:
            self.is_done = True
            info["success"] = True
            return self.observe(), 10.0, True, info

        if self.step_count >= self.max_steps:
            self.is_done = True

        return self.observe(), -1.0, self.is_done, info

    def is_terminal(self) -> bool:
        return self.is_done or (self.step_count >= self.max_steps)

    def score(self) -> float:
        if self.charge >= self.target_charge:
            return 1.0
        # Partial charge ratio
        return round(min(0.9, max(0.0, self.charge / self.target_charge)), 3)

    def _get_private_ground_truth(self) -> Dict[str, Any]:
        return {
            "shift_step": self.shift_step,
            "current_phase": self.phase,
            "rules_phase_1": {"press_A": "+2.0 * polarity", "press_B": "polarity = -polarity"},
            "rules_phase_2": {"press_A": "-1.0", "press_B": "charge * 1.5 + 2.0"},
            "shift_occurred": self.shift_occurred,
        }
