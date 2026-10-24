"""Factor graph and constraint management for ACRE task clarification."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Set, Tuple

from .contracts import (
    CandidateConfiguration,
    ClarificationTask,
    FieldDefinition,
    QuestionAction,
    SchemaDefinition,
)


class ConstraintGraph:
    """Manages the factor graph of schemas, attributes, and candidate configurations.
    
    Reflects the canonical ACRE edges:
      task -> USES_SCHEMA -> schema
      schema -> HAS_ATTRIBUTE -> field
      field -> HAS_VALUE -> candidate_value
    """

    def __init__(self, task: ClarificationTask):
        self.task = task
        self.known_facts: Dict[str, str] = dict(task.known_initial_facts)
        self.candidates: List[CandidateConfiguration] = [
            c for c in task.candidate_configurations if c.matches(self.known_facts)
        ]

    def get_remaining_candidates(self) -> List[CandidateConfiguration]:
        return [c for c in self.candidates if c.matches(self.known_facts)]

    def get_plausible_schemas(self) -> Set[str]:
        rem = self.get_remaining_candidates()
        return {c.schema_id for c in rem}

    def get_active_fields(self) -> Set[str]:
        """Fields that are relevant in at least one plausible remaining schema."""
        plausible_schemas = self.get_plausible_schemas()
        active: Set[str] = set()
        for s_id in plausible_schemas:
            schema = self.task.schemas.get(s_id)
            if schema:
                active.update(schema.required_fields)
                active.update(schema.optional_fields)
        return active

    def get_unresolved_fields(self) -> List[str]:
        """Fields that are active and not yet fixed to a single unambiguous value."""
        rem = self.get_remaining_candidates()
        if not rem:
            return []
        
        active = self.get_active_fields()
        unresolved = []
        for field_id in sorted(active):
            if field_id in self.known_facts:
                continue
            # Check values across ALL remaining candidates (including None if absent in a candidate)
            values = {c.field_values.get(field_id) for c in rem}
            # If multiple values exist (e.g. different strings, or string vs None), it's unresolved
            if len(values) > 1:
                unresolved.append(field_id)
            elif len(values) == 1:
                # All remaining candidates agree on the exact same value
                val = next(iter(values))
                if val is not None and field_id not in self.known_facts:
                    self.known_facts[field_id] = val
        return unresolved


    def is_resolved(self) -> bool:
        rem = self.get_remaining_candidates()
        if len(rem) != 1:
            return False
        # In ACRE, record is resolved when 1 candidate is left AND all its required fields are known
        cand = rem[0]
        schema = self.task.schemas.get(cand.schema_id)
        if not schema:
            return True
        for req in schema.required_fields:
            if req not in self.known_facts:
                if req in cand.field_values:
                    self.known_facts[req] = cand.field_values[req]
                else:
                    return False
        return True

    def apply_observation(self, field_id: str, value: str) -> None:
        """Update known facts with an observed user response."""
        self.known_facts[field_id] = value
        self.candidates = [c for c in self.candidates if c.matches(self.known_facts)]

    def get_marginal_field_distribution(
        self, field_id: str, use_calibrated_weights: bool = False
    ) -> Dict[str, float]:
        """Compute the marginal distribution over possible values for a field."""
        rem = self.get_remaining_candidates()
        if not rem:
            return {}

        counts: Dict[str, float] = {}
        total_weight = 0.0

        for c in rem:
            w = c.unnormalized_weight if use_calibrated_weights else 1.0
            val = c.field_values.get(field_id)
            if val is not None:
                counts[val] = counts.get(val, 0.0) + w
                total_weight += w

        if total_weight <= 0:
            return {}

        return {val: w / total_weight for val, w in counts.items()}

    def get_candidate_probabilities(
        self, candidates: List[CandidateConfiguration], use_calibrated: bool = False
    ) -> List[float]:
        if not candidates:
            return []
        if not use_calibrated:
            n = len(candidates)
            return [1.0 / n] * n
        weights = [c.unnormalized_weight for c in candidates]
        total = sum(weights)
        if total <= 0:
            n = len(candidates)
            return [1.0 / n] * n
        return [w / total for w in weights]
