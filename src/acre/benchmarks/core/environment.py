"""
ACRE Benchmark Lab: Generic Environment Contract.
Defines domain-neutral BenchmarkEnvironment, metadata, ground truth isolation,
and capability specifications.
"""

from __future__ import annotations
import abc
from enum import Enum
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field


class BenchmarkCategory(str, Enum):
    DISCOVERY = "DISCOVERY"
    DIAGNOSIS = "DIAGNOSIS"
    MEMORY = "MEMORY"
    SKILLS = "SKILLS"
    GENERALIZATION = "GENERALIZATION"
    ROBUSTNESS = "ROBUSTNESS"
    ROUTING = "ROUTING"
    INFORMATION_GAIN = "INFORMATION_GAIN"
    WORLD_MODEL = "WORLD_MODEL"


class EvaluationMode(str, Enum):
    SEMANTIC = "SEMANTIC"      # Natural domain names (e.g., cache_service, /login)
    ANONYMOUS = "ANONYMOUS"    # Abstract identifiers (e.g., entity_17, op_04)
    REMAPPED = "REMAPPED"      # Isomorphic structural shift (identity permutation)


@dataclass
class EnvironmentMetadata:
    """Canonical descriptor for a registered benchmark environment."""
    id: str
    name: str
    description: str
    categories: List[BenchmarkCategory]
    capabilities_tested: Dict[str, bool] = field(default_factory=lambda: {
        "voi": False,
        "memory": False,
        "skills": False,
        "mismatch": False,
        "unknown_unknown": False,
        "routing": False,
    })
    supported_agents: List[str] = field(default_factory=lambda: [
        "Random", "Qwen Only", "ACRE Fresh", "Adaptive ACRE", "Oracle"
    ])
    supports_semantic_mode: bool = True
    supports_anonymous_mode: bool = True
    supports_remapped_mode: bool = False
    supports_persistence: bool = True
    supports_skills: bool = True
    supports_world_shift: bool = False
    supports_batch: bool = True
    ground_truth_type: str = "STATE_MACHINE"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "categories": [c.value for c in self.categories],
            "capabilities_tested": self.capabilities_tested,
            "supported_agents": self.supported_agents,
            "supports_semantic_mode": self.supports_semantic_mode,
            "supports_anonymous_mode": self.supports_anonymous_mode,
            "supports_remapped_mode": self.supports_remapped_mode,
            "supports_persistence": self.supports_persistence,
            "supports_skills": self.supports_skills,
            "supports_world_shift": self.supports_world_shift,
            "supports_batch": self.supports_batch,
            "ground_truth_type": self.ground_truth_type,
        }


class BenchmarkEnvironment(abc.ABC):
    """
    Domain-neutral benchmark environment interface.
    Decoupled from games, software repositories, and API clients.
    """

    def __init__(self, metadata: EnvironmentMetadata):
        self.metadata = metadata
        self.seed: Optional[int] = None
        self.mode: EvaluationMode = EvaluationMode.SEMANTIC
        self.step_count: int = 0
        self.is_done: bool = False
        self._ground_truth_revealed: bool = False

    @abc.abstractmethod
    def reset(
        self,
        seed: Optional[int] = None,
        mode: EvaluationMode = EvaluationMode.SEMANTIC,
        options: Optional[Dict[str, Any]] = None,
    ) -> Any:
        """Resets environment state for a new episode."""
        pass

    @abc.abstractmethod
    def observe(self) -> Any:
        """Returns current raw environment state."""
        pass

    @abc.abstractmethod
    def available_actions(self) -> List[Any]:
        """Returns list of currently valid actions."""
        pass

    @abc.abstractmethod
    def execute(self, action: Any) -> Tuple[Any, float, bool, Dict[str, Any]]:
        """
        Executes an action in the environment.
        Returns: (observation, cost_or_reward, is_terminal, info_dict)
        """
        pass

    @abc.abstractmethod
    def is_terminal(self) -> bool:
        """Checks if episode has finished."""
        pass

    @abc.abstractmethod
    def score(self) -> float:
        """Calculates success / completeness score in [0.0, 1.0]."""
        pass

    @abc.abstractmethod
    def _get_private_ground_truth(self) -> Dict[str, Any]:
        """Subclass implementation of actual hidden mechanics/state."""
        pass

    def reveal_ground_truth(self) -> Dict[str, Any]:
        """
        Developer-only method to inspect hidden truth behind explicit confirmation.
        Never injected back into the agent context.
        """
        self._ground_truth_revealed = True
        return self._get_private_ground_truth()
