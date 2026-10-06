"""Canonical entity identity utilities for ACRE reasoning.

The environment may expose an entity through a physical name while a
benchmark or adapter exposes the same entity through an anonymous alias.  ACRE
reasoning must use one namespace; translation back to a physical name belongs
to the environment boundary.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any, Dict, Mapping, Optional


_NON_ENTITY_KEYS = {
    "success",
    "updated_obs",
    "region",
    "position",
    "x",
    "y",
    "z",
    "count",
    "quantity",
}


@dataclass
class CanonicalIdentityService:
    """Map physical and adapter aliases into one internal namespace.

    ``alias_to_physical`` is the adapter-owned mapping.  The aliases are the
    canonical ACRE identities; the physical values are never used as separate
    causal nodes after normalization.
    """

    alias_to_physical: Dict[str, str] = field(default_factory=dict)
    _physical_to_alias: Dict[str, str] = field(init=False, default_factory=dict)

    def __post_init__(self) -> None:
        self.alias_to_physical = {
            str(alias): str(physical)
            for alias, physical in (self.alias_to_physical or {}).items()
        }
        for alias, physical in self.alias_to_physical.items():
            self._physical_to_alias[physical] = alias
            self._physical_to_alias[self._without_namespace(physical)] = alias

    @staticmethod
    def _without_namespace(entity: str) -> str:
        if entity.startswith("minecraft:"):
            return entity.split(":", 1)[1]
        return entity

    def canonicalize_entity(self, entity: Any) -> Any:
        """Return the canonical identity for alias, physical, or unknown input."""
        if not isinstance(entity, str):
            return entity
        if entity in self.alias_to_physical:
            return entity
        if entity in self._physical_to_alias:
            return self._physical_to_alias[entity]
        unnamespaced = self._without_namespace(entity)
        return self._physical_to_alias.get(unnamespaced, entity)

    # Short spelling used by callers that treat this as a boundary service.
    canonicalize = canonicalize_entity

    def physicalize_entity(self, entity: Any) -> Any:
        """Translate a canonical identity back to its adapter physical name."""
        if not isinstance(entity, str):
            return entity
        return self.alias_to_physical.get(entity, entity)

    def canonicalize_count_map(self, values: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
        """Canonicalize inventory/input maps and merge duplicate representations."""
        result: Dict[str, Any] = {}
        for key, value in (values or {}).items():
            canonical = self.canonicalize_entity(key)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                result[canonical] = result.get(canonical, 0) + value
            else:
                result[canonical] = value
        return result

    def canonicalize_entity_map(self, values: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
        """Canonicalize an entity-keyed map while preserving control keys."""
        result: Dict[str, Any] = {}
        for key, value in (values or {}).items():
            out_key = key if key in _NON_ENTITY_KEYS else self.canonicalize_entity(key)
            if key in ("requires_tool", "drop", "drop_item", "target_entity", "item", "tool"):
                out_value = self.canonicalize_entity(value)
            else:
                out_value = value
            result[out_key] = out_value
        return result

    def canonicalize_effects(self, values: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
        """Canonicalize expected effects, including ``drop`` value fields."""
        return self.canonicalize_entity_map(values)

    def canonicalize_candidate(self, candidate: Any) -> Any:
        """Return a copy of an ActionCandidate with entity fields normalized."""
        normalized = copy.deepcopy(candidate)
        normalized.proposed_inputs = self.canonicalize_count_map(candidate.proposed_inputs)
        normalized.expected_effect = self.canonicalize_effects(candidate.expected_effect)
        normalized.known_preconditions = self.canonicalize_entity_map(candidate.known_preconditions)
        normalized.target = self.canonicalize_entity(candidate.target)
        return normalized

    def canonicalize_skill(self, skill: Mapping[str, Any]) -> Dict[str, Any]:
        """Normalize persisted skill entity fields without changing its key."""
        normalized = copy.deepcopy(dict(skill))
        for field_name in ("target", "target_entity", "produces", "consumes", "requires"):
            if field_name in normalized:
                normalized[field_name] = self.canonicalize_entity(normalized[field_name])
        for field_name in ("preconditions", "postconditions", "expected_effect", "inputs", "outputs"):
            if field_name in normalized and isinstance(normalized[field_name], Mapping):
                if field_name in ("preconditions", "inputs"):
                    normalized[field_name] = self.canonicalize_count_map(normalized[field_name])
                    if "requires_tool" in normalized[field_name]:
                        normalized[field_name]["requires_tool"] = self.canonicalize_entity(
                            normalized[field_name]["requires_tool"]
                        )
                else:
                    normalized[field_name] = self.canonicalize_effects(normalized[field_name])
        return normalized

    def canonicalize_observation(self, observation: Mapping[str, Any]) -> Dict[str, Any]:
        """Keep physical inventory for diagnostics and expose canonical inventory to ACRE."""
        normalized = copy.deepcopy(dict(observation))
        physical_inventory = copy.deepcopy(observation.get("inventory", {}))
        canonical_inventory = self.canonicalize_count_map(physical_inventory)
        normalized["inventory_physical"] = physical_inventory
        normalized["inventory_canonical"] = canonical_inventory
        normalized["inventory"] = canonical_inventory
        return normalized

    def canonicalize_scenario_info(self, scenario_info: Mapping[str, Any]) -> Dict[str, Any]:
        """Normalize domain-provided goal and causal operation descriptions."""
        normalized = copy.deepcopy(dict(scenario_info))
        if "goal_item" in normalized:
            normalized["goal_item_physical"] = normalized["goal_item"]
            normalized["goal_item"] = self.canonicalize_entity(normalized["goal_item"])

        for block in normalized.get("blocks", []) or []:
            if not isinstance(block, dict):
                continue
            if "drop_item" in block:
                block["drop_item_physical"] = block["drop_item"]
            if "drop_alias" in block:
                block["drop_alias"] = self.canonicalize_entity(block["drop_alias"])
            elif "drop_item" in block:
                block["drop_alias"] = self.canonicalize_entity(block["drop_item"])
            if "requires_tool" in block:
                block["requires_tool"] = self.canonicalize_entity(block["requires_tool"])

        for station in normalized.get("stations", []) or []:
            if not isinstance(station, dict):
                continue
            for recipe in station.get("recipes", []) or []:
                if not isinstance(recipe, dict):
                    continue
                if "inputs" in recipe:
                    recipe["inputs"] = self.canonicalize_count_map(recipe["inputs"])
                if "outputs" in recipe:
                    recipe["outputs"] = self.canonicalize_count_map(recipe["outputs"])
        return normalized

    def identity_pairs(self) -> Dict[str, str]:
        return dict(self.alias_to_physical)
