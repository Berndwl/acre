"""
ACRE Environments: Abstract Base Class.
Defines the clean boundary between external environments and the ACRE Core.
Strictly encapsulates ground truth: evaluation_state() is inaccessible during discovery.
"""

from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional, Tuple

from src.acre.core.types import Observation, Action


class AcreEnvironment(ABC):
    """
    Standard interface for any environment connected to ACRE.
    Translates environment dynamics into generic epistemic primitives.
    """

    def __init__(self, name: str, domain: str):
        self.name = name
        self.domain = domain
        self.seed: Optional[int] = None

    @abstractmethod
    def reset(self, seed: Optional[int] = None) -> Dict[str, Any]:
        """Resets the environment with the specified random seed."""
        pass

    @abstractmethod
    def initial_observations(self) -> List[Observation]:
        """Provides initial sparse sensor telemetry without revealing hidden state."""
        pass

    @abstractmethod
    def available_actions(self) -> List[Action]:
        """Enumerates permissible experimental actions and their costs."""
        pass

    @abstractmethod
    def execute(self, action: Action) -> Tuple[List[Observation], Dict[str, Any]]:
        """
        Executes an experimental action in the simulator.
        Returns newly generated observations and execution metadata.
        """
        pass

    @abstractmethod
    def public_state(self) -> Dict[str, Any]:
        """Returns the public, agent-visible representation of the environment."""
        pass

    @abstractmethod
    def evaluation_state(self) -> Dict[str, Any]:
        """
        Returns ground-truth simulator state for evaluation only.
        MANDATORY CONSTRAINT: ACRE agents must NEVER call this during normal execution.
        """
        pass
