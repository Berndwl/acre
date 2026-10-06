"""
ACRE Benchmark Lab: Environment Registry.
Maintains canonical registration of all 11 benchmark environments, capability matrix generation,
and metadata indexing.
"""

from __future__ import annotations
from typing import Dict, List, Any, Optional, Type, Callable

from src.acre.benchmarks.core.environment import (
    BenchmarkEnvironment,
    EnvironmentMetadata,
    BenchmarkCategory,
)
from src.acre.benchmarks.domains import (
    UnknownMachineEnvironment,
    APIDiscoveryEnvironment,
    RegressionHuntEnvironment,
    IncidentLabDomainEnvironment,
    UnknownUnknownEnvironment,
    SkillTransferEnvironment,
    WorldShiftEnvironment,
    MastermindDomainEnvironment,
    MinesweeperDomainEnvironment,
    HiddenConstraintDomainEnvironment,
    BattleshipDomainEnvironment,
    MineflayerEnvironment,
)


class BenchmarkRegistry:
    """
    Central registry for BenchmarkEnvironment implementations.
    """

    _instance: Optional[BenchmarkRegistry] = None

    def __new__(cls) -> BenchmarkRegistry:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._registry = {}
            cls._instance._factories = {}
            cls._instance._register_defaults()
        return cls._instance

    def _register_defaults(self):
        defaults: List[Tuple[str, Type[BenchmarkEnvironment]]] = [
            ("unknown_machine", UnknownMachineEnvironment),
            ("api_discovery", APIDiscoveryEnvironment),
            ("regression_hunt", RegressionHuntEnvironment),
            ("incident_lab", IncidentLabDomainEnvironment),
            ("unknown_unknown", UnknownUnknownEnvironment),
            ("skill_transfer", SkillTransferEnvironment),
            ("world_shift", WorldShiftEnvironment),
            ("mastermind", MastermindDomainEnvironment),
            ("minesweeper", MinesweeperDomainEnvironment),
            ("hidden_constraint", HiddenConstraintDomainEnvironment),
            ("battleship", BattleshipDomainEnvironment),
            ("mineflayer", MineflayerEnvironment),
        ]

        for env_id, cls_type in defaults:
            instance = cls_type()
            self._registry[env_id] = instance.metadata
            self._factories[env_id] = cls_type

    def register(self, env_id: str, metadata: EnvironmentMetadata, factory: Callable[[], BenchmarkEnvironment]):
        self._registry[env_id] = metadata
        self._factories[env_id] = factory

    def list_all(self) -> List[EnvironmentMetadata]:
        return list(self._registry.values())

    def get_metadata(self, env_id: str) -> Optional[EnvironmentMetadata]:
        return self._registry.get(env_id)

    def create(self, env_id: str, **kwargs) -> BenchmarkEnvironment:
        factory = self._factories.get(env_id)
        if not factory:
            raise KeyError(f"Unknown benchmark environment ID: '{env_id}'")
        try:
            return factory(**kwargs)
        except TypeError:
            return factory()

    def filter_by_category(self, category: BenchmarkCategory | str) -> List[EnvironmentMetadata]:
        cat_val = category.value if isinstance(category, BenchmarkCategory) else category
        return [
            meta for meta in self._registry.values()
            if any(c.value == cat_val for c in meta.categories)
        ]

    def get_capability_matrix(self) -> List[Dict[str, Any]]:
        """
        Generates dynamic capability matrix for the benchmark lab portal.
        """
        matrix = []
        for env_id, meta in self._registry.items():
            caps = meta.capabilities_tested
            matrix.append({
                "id": env_id,
                "name": meta.name,
                "categories": [c.value for c in meta.categories],
                "voi": caps.get("voi", False),
                "memory": caps.get("memory", False),
                "skills": caps.get("skills", False),
                "mismatch": caps.get("mismatch", False),
                "unknown_unknown": caps.get("unknown_unknown", False),
                "routing": caps.get("routing", False),
                "supported_agents": meta.supported_agents,
                "supports_semantic": meta.supports_semantic_mode,
                "supports_anonymous": meta.supports_anonymous_mode,
                "supports_remapped": meta.supports_remapped_mode,
            })
        return matrix


# Singleton accessor
registry = BenchmarkRegistry()
