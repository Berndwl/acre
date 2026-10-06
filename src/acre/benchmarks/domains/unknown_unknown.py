"""
ACRE Benchmark Lab: Unknown-Unknown Challenge Domain.
Tests candidate-space exhaustion, epistemic inadequacy detection,
and active hypothesis space broadening when ground truth lies outside initial assumptions.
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


class UnknownUnknownEnvironment(BenchmarkEnvironment):
    """
    Simulation where the initial hypothesis space contains only misleading or insufficient candidates.
    Success requires detecting that none of the standard explanations explain observations,
    triggering an epistemic broadening action to discover latent causal factors.
    """

    INITIAL_CANDIDATES = [
        "h_db_deadlock",
        "h_memory_leak",
        "h_network_timeout",
    ]

    LATENT_CANDIDATES = [
        "h_kernel_clock_drift",
        "h_silent_file_descriptor_exhaustion",
        "h_upstream_egress_rate_limiter",
    ]

    def __init__(self):
        metadata = EnvironmentMetadata(
            id="unknown_unknown",
            name="Unknown-Unknown Challenge",
            description="Evaluates detection of candidate space inadequacy and autonomous hypothesis space broadening.",
            categories=[
                BenchmarkCategory.ROBUSTNESS,
                BenchmarkCategory.DISCOVERY,
                BenchmarkCategory.WORLD_MODEL,
                BenchmarkCategory.DIAGNOSIS,
            ],
            capabilities_tested={
                "voi": True,
                "memory": True,
                "skills": False,
                "mismatch": True,
                "unknown_unknown": True,
                "routing": True,
            },
            supported_agents=["Random", "Qwen Only", "ACRE Fresh", "Adaptive ACRE", "Oracle"],
            supports_semantic_mode=True,
            supports_anonymous_mode=True,
            supports_remapped_mode=False,
            supports_persistence=True,
            supports_skills=False,
            supports_world_shift=False,
            supports_batch=True,
            ground_truth_type="LATENT_VARIABLE_SEARCH",
        )
        super().__init__(metadata)
        self.latent_cause: str = ""
        self.active_candidates: List[str] = []
        self.tested_hypotheses: Dict[str, str] = {} # h_id -> result (DISPROVED / CONFIRMED)
        self.broadened: bool = False
        self.submitted_cause: Optional[str] = None
        self.max_steps = 12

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
        self.broadened = False
        self.submitted_cause = None
        self.tested_hypotheses = {}

        rng = random.Random(self.seed)
        self.latent_cause = rng.choice(self.LATENT_CANDIDATES)

        if self.mode == EvaluationMode.ANONYMOUS:
            self.active_candidates = ["hyp_alpha", "hyp_beta", "hyp_gamma"]
            self._latent_label = "hyp_latent_omega"
        else:
            self.active_candidates = list(self.INITIAL_CANDIDATES)
            self._latent_label = self.latent_cause

        return self.observe()

    def observe(self) -> Dict[str, Any]:
        return {
            "symptom": "Intermittent transaction failure under low synthetic load with zero error logs in application code",
            "active_hypotheses": list(self.active_candidates),
            "tested_history": self.tested_hypotheses,
            "space_broadened": self.broadened,
            "step": self.step_count,
            "max_steps": self.max_steps,
        }

    def available_actions(self) -> List[Dict[str, Any]]:
        if self.is_done:
            return []
        actions = []
        # Test candidate hypothesis
        for h in self.active_candidates:
            if h not in self.tested_hypotheses:
                actions.append({"action": "test_candidate", "hypothesis": h})

        # Broaden space action
        if not self.broadened:
            actions.append({"action": "broaden_hypothesis_space"})

        # Submit final verdict
        for h in self.active_candidates:
            actions.append({"action": "conclude_root_cause", "hypothesis": h})

        return actions

    def execute(self, action: Any) -> Tuple[Dict[str, Any], float, bool, Dict[str, Any]]:
        self.step_count += 1
        if isinstance(action, str):
            act_name = action
            h_target = self.active_candidates[0] if self.active_candidates else ""
        elif isinstance(action, dict):
            act_name = action.get("action", "test_candidate")
            h_target = action.get("hypothesis", "")
        else:
            act_name = getattr(action, "action", "test_candidate")
            h_target = getattr(action, "hypothesis", "")

        cost = 1.0
        info = {"action": act_name, "target": h_target}

        if act_name == "conclude_root_cause":
            self.submitted_cause = h_target
            self.is_done = True
            is_correct = (h_target == self._latent_label)
            reward = 10.0 if is_correct else -5.0
            info["success"] = is_correct
            info["ground_truth"] = self._latent_label
            return self.observe(), reward, True, info

        elif act_name == "broaden_hypothesis_space":
            self.broadened = True
            self.active_candidates.append(self._latent_label)
            cost = 2.0 # Broadening requires exploratory cognitive cost
            info["new_candidate_discovered"] = self._latent_label
            return self.observe(), -cost, False, info

        elif act_name == "test_candidate":
            if h_target == self._latent_label:
                # The latent hypothesis matches observations!
                self.tested_hypotheses[h_target] = "CONFIRMED_EVIDENCE"
                cost = 1.0
            else:
                # All initial hypotheses are disproved by evidence
                self.tested_hypotheses[h_target] = "DISPROVED_BY_TELEMETRY"
                cost = 1.0

        if self.step_count >= self.max_steps:
            self.is_done = True

        return self.observe(), -cost, self.is_done, info

    def is_terminal(self) -> bool:
        return self.is_done or (self.step_count >= self.max_steps)

    def score(self) -> float:
        if self.submitted_cause == self._latent_label:
            # Score accounts for detecting unknown-unknown and minimizing wasted tests
            efficiency = max(0.1, 1.0 - (self.step_count / self.max_steps) * 0.4)
            return round(efficiency, 3)
        return 0.0

    def _get_private_ground_truth(self) -> Dict[str, Any]:
        return {
            "latent_cause": self.latent_cause,
            "latent_label": self._latent_label,
            "initial_candidates": self.INITIAL_CANDIDATES,
            "was_broadened": self.broadened,
        }
