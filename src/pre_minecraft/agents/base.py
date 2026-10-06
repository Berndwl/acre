"""
ACRE Pre-Minecraft Benchmark: Agent Interface and Base Classes.
Defines the uniform evaluation protocol across all baseline systems A through H.
"""

from __future__ import annotations
from abc import ABC, abstractmethod
import time
from typing import Dict, List, Any, Optional

from src.acre.environments.base import AcreEnvironment
from src.acre.core.types import Observation, Action
from src.acre.providers.accounting import LLMCallAccountant


class BenchmarkAgent(ABC):
    """
    Standard interface for all benchmark systems A through H.
    Tracks step count, action costs, LLM calls, and execution metrics.
    """

    def __init__(self, name: str, accountant: Optional[LLMCallAccountant] = None):
        self.name = name
        self.accountant = accountant or LLMCallAccountant()
        self.current_episode = 0
        self.steps_in_episode = 0
        self.total_cost_in_episode = 0.0
        self.episode_start_time = 0.0
        self.episode_latency_ms = 0.0
        self.is_solved = False

    def reset_episode(self, episode: int):
        self.current_episode = episode
        self.steps_in_episode = 0
        self.total_cost_in_episode = 0.0
        self.is_solved = False
        self.episode_start_time = time.perf_counter()

    def end_episode(self):
        self.episode_latency_ms = (time.perf_counter() - self.episode_start_time) * 1000

    @abstractmethod
    def act(self, env: AcreEnvironment, observations: List[Observation]) -> Action:
        """Chooses the next action to execute in the environment."""
        pass

    @abstractmethod
    def observe(self, action: Action, new_observations: List[Observation], meta: Dict[str, Any]):
        """Ingests execution feedback from the environment."""
        pass

    def get_episode_metrics(self) -> Dict[str, Any]:
        """Returns standard metrics for the current episode."""
        call_stats = self.accountant.get_summary()
        return {
            "agent": self.name,
            "episode": self.current_episode,
            "steps": self.steps_in_episode,
            "cost": self.total_cost_in_episode,
            "is_solved": self.is_solved,
            "latency_ms": self.episode_latency_ms,
            "total_llm_calls": call_stats["total_calls"],
            "total_tokens": call_stats["total_tokens"],
        }
