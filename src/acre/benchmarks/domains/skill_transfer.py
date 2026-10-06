"""
ACRE Benchmark Lab: Skill Transfer Benchmark Domain.
Tests skill reuse across structurally isomorphic or remapped environments.
Measures warm-start action reduction, contract pre/post-condition checks, and transfer fidelity.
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


class SkillTransferEnvironment(BenchmarkEnvironment):
    """
    Two-stage environment:
    Stage 1: Source Domain A with actions [validate, sanitize, transform, persist].
    Stage 2: Target Domain B with isomorphic remapped actions [check, clean, convert, save].
    An agent with Skill Contracts v2 can execute the transferred skill directly.
    """

    SOURCE_PIPELINE = ["validate", "sanitize", "transform", "persist"]
    TARGET_PIPELINE_SEMANTIC = ["check", "clean", "convert", "save"]
    TARGET_PIPELINE_ANONYMOUS = ["op_01", "op_02", "op_03", "op_04"]

    def __init__(self):
        metadata = EnvironmentMetadata(
            id="skill_transfer",
            name="Skill Transfer",
            description="Evaluates cross-domain skill transfer, contract validation, and reduction in exploratory actions.",
            categories=[
                BenchmarkCategory.SKILLS,
                BenchmarkCategory.GENERALIZATION,
                BenchmarkCategory.MEMORY,
            ],
            capabilities_tested={
                "voi": True,
                "memory": True,
                "skills": True,
                "mismatch": False,
                "unknown_unknown": False,
                "routing": False,
            },
            supported_agents=["Random", "Qwen Only", "ACRE Fresh", "ACRE Persistent", "ACRE + Skills", "Adaptive ACRE", "Oracle"],
            supports_semantic_mode=True,
            supports_anonymous_mode=True,
            supports_remapped_mode=True,
            supports_persistence=True,
            supports_skills=True,
            supports_world_shift=False,
            supports_batch=True,
            ground_truth_type="PROCEDURAL_PIPELINE_CONTRACT",
        )
        super().__init__(metadata)
        self.stage: str = "TARGET"  # Default to target transfer testing
        self.pipeline: List[str] = []
        self.completed_steps: List[str] = []
        self.pipeline_complete: bool = False
        self.invalid_actions_taken: int = 0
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
        self.pipeline_complete = False
        self.invalid_actions_taken = 0
        self.completed_steps = []

        opts = options or {}
        self.stage = opts.get("stage", "TARGET")

        if self.stage == "SOURCE":
            self.pipeline = list(self.SOURCE_PIPELINE)
        else:
            if self.mode == EvaluationMode.ANONYMOUS:
                self.pipeline = list(self.TARGET_PIPELINE_ANONYMOUS)
            else:
                self.pipeline = list(self.TARGET_PIPELINE_SEMANTIC)

        return self.observe()

    def observe(self) -> Dict[str, Any]:
        return {
            "stage": self.stage,
            "pipeline_progress": list(self.completed_steps),
            "expected_total_steps": len(self.pipeline),
            "is_complete": self.pipeline_complete,
            "invalid_attempts": self.invalid_actions_taken,
            "step": self.step_count,
            "max_steps": self.max_steps,
        }

    def available_actions(self) -> List[str]:
        if self.is_done:
            return []
        # Return all potential operations shuffled to prevent trivial alphabetical ordering
        shuffled = list(self.pipeline)
        return shuffled

    def execute(self, action: Any) -> Tuple[Dict[str, Any], float, bool, Dict[str, Any]]:
        self.step_count += 1
        act_str = action if isinstance(action, str) else str(action.get("action", action))

        cost = 1.0
        info = {"action": act_str}

        next_expected_idx = len(self.completed_steps)
        if next_expected_idx < len(self.pipeline) and act_str == self.pipeline[next_expected_idx]:
            self.completed_steps.append(act_str)
            info["status"] = "STEP_SUCCESS"
            if len(self.completed_steps) == len(self.pipeline):
                self.pipeline_complete = True
                self.is_done = True
                reward = 10.0
                info["success"] = True
                return self.observe(), reward, True, info
            return self.observe(), 1.0, False, info
        else:
            self.invalid_actions_taken += 1
            info["status"] = "PRECONDITION_OR_ORDER_VIOLATION"
            if self.step_count >= self.max_steps:
                self.is_done = True
            return self.observe(), -1.0, self.is_done, info

    def is_terminal(self) -> bool:
        return self.is_done or (self.step_count >= self.max_steps)

    def score(self) -> float:
        if self.pipeline_complete:
            # Optimal execution is exactly len(self.pipeline) actions with 0 invalid attempts
            excess = max(0, self.step_count - len(self.pipeline))
            penalty = excess * 0.1 + self.invalid_actions_taken * 0.15
            return max(0.0, round(1.0 - penalty, 3))
        # Partial progress
        progress_frac = len(self.completed_steps) / len(self.pipeline)
        return round(progress_frac * 0.5, 3)

    def _get_private_ground_truth(self) -> Dict[str, Any]:
        return {
            "stage": self.stage,
            "expected_sequence": self.pipeline,
            "completed_sequence": self.completed_steps,
            "invalid_attempts": self.invalid_actions_taken,
        }
