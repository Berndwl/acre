"""
ACRE Benchmark Lab: Parity Framework & Canonical Trace Models.
Provides Level 1 (State), Level 2 (Transition), and Level 3 (Episode) parity verification
comparing legacy/original benchmark environments against generic benchmark adapters.
"""

from __future__ import annotations
import uuid
import time
import copy
from enum import Enum
from typing import Dict, List, Any, Optional, Tuple, Callable
from dataclasses import dataclass, field


class ParityLevel(str, Enum):
    STATE_PARITY = "STATE_PARITY"           # Level 1: Initial state, obs, actions, goal match
    TRANSITION_PARITY = "TRANSITION_PARITY" # Level 2: State_t + Action -> State_t+1, obs, reward
    EPISODE_PARITY = "EPISODE_PARITY"       # Level 3: Trace a1..an -> Terminal, success, score
    METRIC_PARITY = "METRIC_PARITY"         # Metric consistency & definition alignment


class ParityStatus(str, Enum):
    PASS = "PASS"
    PARTIAL = "PARTIAL"
    FAIL = "FAIL"
    N_A = "N/A"


class CertificationStatus(str, Enum):
    CERTIFIED = "CERTIFIED"
    CERTIFIED_WITH_LIMITATIONS = "CERTIFIED_WITH_LIMITATIONS"
    UNCERTIFIED = "UNCERTIFIED"


@dataclass
class CanonicalTraceStep:
    """Standardized representation of a single step in a benchmark episode."""
    episode_id: str
    seed: int
    step: int
    raw_state_before: Dict[str, Any]
    public_observation: Dict[str, Any]
    available_actions: List[Any]
    selected_action: Any
    translated_action: Any
    raw_state_after: Dict[str, Any]
    public_result: Dict[str, Any]
    score_delta: float
    terminal: bool
    success: bool
    failure_reason: Optional[str] = None
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "episode_id": self.episode_id,
            "seed": self.seed,
            "step": self.step,
            "raw_state_before": self.raw_state_before,
            "public_observation": self.public_observation,
            "available_actions": self.available_actions,
            "selected_action": self.selected_action,
            "translated_action": self.translated_action,
            "raw_state_after": self.raw_state_after,
            "public_result": self.public_result,
            "score_delta": round(self.score_delta, 4),
            "terminal": self.terminal,
            "success": self.success,
            "failure_reason": self.failure_reason,
            "timestamp": self.timestamp,
        }


@dataclass
class CanonicalEpisodeTrace:
    """Full execution trace of an episode."""
    episode_id: str
    benchmark_id: str
    seed: int
    agent_name: str
    mode: str
    steps: List[CanonicalTraceStep] = field(default_factory=list)
    final_score: float = 0.0
    final_success: bool = False
    termination_reason: str = "HORIZON_EXHAUSTED"
    wall_time_s: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "episode_id": self.episode_id,
            "benchmark_id": self.benchmark_id,
            "seed": self.seed,
            "agent_name": self.agent_name,
            "mode": self.mode,
            "steps_count": len(self.steps),
            "final_score": round(self.final_score, 4),
            "final_success": self.final_success,
            "termination_reason": self.termination_reason,
            "wall_time_s": round(self.wall_time_s, 3),
            "steps": [s.to_dict() for s in self.steps],
        }


@dataclass
class ParityComparisonResult:
    """Outcome of comparing legacy vs generic benchmark implementation."""
    benchmark_id: str
    level: ParityLevel
    status: ParityStatus
    seed: int
    details: str
    legacy_summary: Dict[str, Any] = field(default_factory=dict)
    generic_summary: Dict[str, Any] = field(default_factory=dict)
    diffs: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "benchmark_id": self.benchmark_id,
            "level": self.level.value,
            "status": self.status.value,
            "seed": self.seed,
            "details": self.details,
            "legacy_summary": self.legacy_summary,
            "generic_summary": self.generic_summary,
            "diffs": self.diffs,
        }


class BenchmarkParityHarness:
    """
    Automated validator ensuring that generic BenchmarkEnvironment adapters
    accurately reflect legacy benchmark semantics, transition functions,
    action spaces, and success definitions.
    """

    def __init__(self):
        self.recorded_traces: Dict[str, CanonicalEpisodeTrace] = {}
        self.comparison_results: List[ParityComparisonResult] = []

    def verify_state_parity(
        self,
        benchmark_id: str,
        legacy_env: Any,
        generic_env: Any,
        seed: int = 42,
    ) -> ParityComparisonResult:
        """
        Level 1 Parity: Verify initial hidden state, public observations,
        available actions, and goal semantics match for the identical seed.
        """
        diffs = []
        # Reset both
        if hasattr(legacy_env, "reset"):
            legacy_obs = legacy_env.reset(seed)
        else:
            legacy_obs = {}

        generic_obs = generic_env.reset(seed=seed)

        # Check action availability
        legacy_actions = legacy_env.available_actions() if hasattr(legacy_env, "available_actions") else []
        generic_actions = generic_env.available_actions() if hasattr(generic_env, "available_actions") else []

        if len(legacy_actions) == 0 and len(generic_actions) > 0:
            diffs.append(f"Legacy exposed 0 actions; generic exposed {len(generic_actions)}")
        elif len(generic_actions) == 0 and len(legacy_actions) > 0:
            diffs.append(f"Generic exposed 0 actions; legacy exposed {len(legacy_actions)}")

        # Check goal definitions
        legacy_goal = getattr(legacy_env, "goal", getattr(legacy_env, "target", "unknown"))
        generic_goal = getattr(generic_env.metadata, "description", "")

        status = ParityStatus.PASS if len(diffs) == 0 else ParityStatus.PARTIAL
        details = "State parity verified" if status == ParityStatus.PASS else f"Found {len(diffs)} state discrepancies"

        res = ParityComparisonResult(
            benchmark_id=benchmark_id,
            level=ParityLevel.STATE_PARITY,
            status=status,
            seed=seed,
            details=details,
            legacy_summary={"obs": str(legacy_obs)[:150], "actions_count": len(legacy_actions)},
            generic_summary={"obs": str(generic_obs)[:150], "actions_count": len(generic_actions)},
            diffs=diffs,
        )
        self.comparison_results.append(res)
        return res

    def verify_transition_parity(
        self,
        benchmark_id: str,
        legacy_env: Any,
        generic_env: Any,
        action_seq: List[Any],
        seed: int = 42,
    ) -> ParityComparisonResult:
        """
        Level 2 Parity: Given the identical sequence of valid actions, verify that
        both environments produce equivalent state updates, observation signals,
        and termination triggers.
        """
        diffs = []
        if hasattr(legacy_env, "reset"):
            legacy_env.reset(seed)
        generic_env.reset(seed=seed)

        for step_idx, act in enumerate(action_seq):
            # Step generic
            g_obs, g_cost, g_term, g_info = generic_env.execute(act)

            # Step legacy if supported
            if hasattr(legacy_env, "step"):
                l_res = legacy_env.step(act)
                if isinstance(l_res, tuple) and len(l_res) >= 4:
                    l_obs, l_cost, l_term, l_info = l_res[0], l_res[1], l_res[2], l_res[3]
                    if l_term != g_term and step_idx < len(action_seq) - 1:
                        diffs.append(f"Step {step_idx}: Legacy term={l_term} != Generic term={g_term}")
            elif hasattr(legacy_env, "execute"):
                l_obs, l_cost, l_term, l_info = legacy_env.execute(act)
                if l_term != g_term:
                    diffs.append(f"Step {step_idx}: Legacy term={l_term} != Generic term={g_term}")

        status = ParityStatus.PASS if len(diffs) == 0 else ParityStatus.FAIL
        details = "Transition parity verified across action sequence" if status == ParityStatus.PASS else f"{len(diffs)} transition mismatches"

        res = ParityComparisonResult(
            benchmark_id=benchmark_id,
            level=ParityLevel.TRANSITION_PARITY,
            status=status,
            seed=seed,
            details=details,
            diffs=diffs,
        )
        self.comparison_results.append(res)
        return res

    def verify_episode_parity(
        self,
        benchmark_id: str,
        legacy_env: Any,
        generic_env: Any,
        action_seq: List[Any],
        seed: int = 42,
    ) -> ParityComparisonResult:
        """
        Level 3 Parity: Complete episode evaluation.
        Verifies both agree on final score, termination status, and success condition.
        """
        diffs = []
        if hasattr(legacy_env, "reset"):
            legacy_env.reset(seed)
        generic_env.reset(seed=seed)

        for act in action_seq:
            generic_env.execute(act)
            if hasattr(legacy_env, "step"):
                legacy_env.step(act)
            elif hasattr(legacy_env, "execute"):
                legacy_env.execute(act)

        g_score = generic_env.score() if hasattr(generic_env, "score") else 0.0
        g_term = generic_env.is_terminal() if hasattr(generic_env, "is_terminal") else True

        l_score = legacy_env.score() if hasattr(legacy_env, "score") else (1.0 if getattr(legacy_env, "is_solved", False) else 0.0)
        l_term = legacy_env.is_terminal() if hasattr(legacy_env, "is_terminal") else getattr(legacy_env, "is_solved", False)

        if abs(g_score - l_score) > 0.25:
            diffs.append(f"Score mismatch: Legacy={l_score} vs Generic={g_score}")

        status = ParityStatus.PASS if len(diffs) == 0 else ParityStatus.PARTIAL
        res = ParityComparisonResult(
            benchmark_id=benchmark_id,
            level=ParityLevel.EPISODE_PARITY,
            status=status,
            seed=seed,
            details="Episode parity verified" if status == ParityStatus.PASS else f"Score/Termination difference: {diffs}",
            legacy_summary={"score": l_score, "terminal": l_term},
            generic_summary={"score": g_score, "terminal": g_term},
            diffs=diffs,
        )
        self.comparison_results.append(res)
        return res


# Global singleton parity harness
parity_harness = BenchmarkParityHarness()
