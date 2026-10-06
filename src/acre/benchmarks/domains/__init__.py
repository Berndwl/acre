"""
ACRE Benchmark Lab: Domain Adapters.
"""

from src.acre.benchmarks.domains.unknown_machine import UnknownMachineEnvironment
from src.acre.benchmarks.domains.api_discovery import APIDiscoveryEnvironment
from src.acre.benchmarks.domains.regression_hunt import RegressionHuntEnvironment
from src.acre.benchmarks.domains.incident_lab import IncidentLabDomainEnvironment
from src.acre.benchmarks.domains.unknown_unknown import UnknownUnknownEnvironment
from src.acre.benchmarks.domains.skill_transfer import SkillTransferEnvironment
from src.acre.benchmarks.domains.world_shift import WorldShiftEnvironment
from src.acre.benchmarks.domains.mastermind import MastermindDomainEnvironment
from src.acre.benchmarks.domains.minesweeper import MinesweeperDomainEnvironment
from src.acre.benchmarks.domains.hidden_constraint import HiddenConstraintDomainEnvironment
from src.acre.benchmarks.domains.battleship import BattleshipDomainEnvironment
from src.acre.benchmarks.domains.mineflayer import MineflayerEnvironment

__all__ = [
    "UnknownMachineEnvironment",
    "APIDiscoveryEnvironment",
    "RegressionHuntEnvironment",
    "IncidentLabDomainEnvironment",
    "UnknownUnknownEnvironment",
    "SkillTransferEnvironment",
    "WorldShiftEnvironment",
    "MastermindDomainEnvironment",
    "MinesweeperDomainEnvironment",
    "HiddenConstraintDomainEnvironment",
    "BattleshipDomainEnvironment",
    "MineflayerEnvironment",
]
