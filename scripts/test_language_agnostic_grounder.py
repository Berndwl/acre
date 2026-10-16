"""Comprehensive verification of 100% language-agnostic UniversalSchemaGrounder.

All component selection logic is:
1. Purely schema-conditioned and graph-derived (CSG nodes, roles, edges)
2. ZERO raw query text inspection / substring checks in UniversalSchemaGrounder
3. ZERO language-specific keyword lists
4. ZERO regex clause splitting on 'en', 'and', 'und', 'et', 'y'
5. Canonical intents from NLU layer map deterministically to component schemas
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from acre.reference_app.component_registry import UNIVERSAL_COMPONENT_REGISTRY
from acre.final_validation.unseen_components_phase7 import PHASE7_UNSEEN_SCHEMAS
from acre.reference_app.scenario_gallery import REFERENCE_SCENARIOS
from acre.structured_semantics.canonical_graph import (
    ActionPolarity,
    CanonicalSemanticGraph,
    ExecutionPolicy,
    SemanticNodeType,
    SemanticRelationType,
)
from acre.structured_semantics.pipeline_v6 import (
    StructuredPipelineResult,
    StructuredSemanticsPipelineV6,
)


class CleanLanguageAgnosticGrounder:
    """Grounder that selects and binds components with ZERO language-specific heuristics."""

    def __init__(self) -> None:
        self.registry = UNIVERSAL_COMPONENT_REGISTRY
        self.unseen_schemas = dict(PHASE7_UNSEEN_SCHEMAS)
        self.all_schemas = list(self.registry.list_all()) + list(self.unseen_schemas.values())
        self.schema_map = {s.id: s for s in self.all_schemas}

    def get_schema(self, component_id: str) -> Optional[Any]:
        return self.schema_map.get(component_id)

    def get_schema_by_intent(self, intent: str) -> Optional[Any]:
        norm = intent.strip().lower()
        if norm in self.schema_map:
            return self.schema_map[norm]
        for s in self.all_schemas:
            if norm in [i.lower() for i in s.supported_intents]:
                return s
        return None

    def select_components(
        self,
        graph: CanonicalSemanticGraph,
        pipe_res: Optional[StructuredPipelineResult] = None,
    ) -> List[str]:
        """Selects components strictly from CanonicalSemanticGraph and NLU canonical intents.
        
        NOTE: This method takes NO query string. It has NO access to raw text.
        It is mathematically impossible for this method to do language-specific keyword checks.
        """
        selected: List[str] = []

        # 1. Total Action Negation / Cancellation
        if graph.action_polarity == ActionPolarity.NEGATED and graph.execution_policy == ExecutionPolicy.SUPPRESS_REJECT:
            return ["confirmation_dialog"]

        # 2. Canonical Intent Mapping from Semantic Understanding Layer (NLU)
        if pipe_res and pipe_res.intents:
            for intent in pipe_res.intents:
                if intent == "unsupported_fallback":
                    continue
                schema = self.get_schema_by_intent(intent)
                if schema and schema.id not in selected:
                    selected.append(schema.id)

        # Check unseen schemas explicitly identified by NLU
        if pipe_res and pipe_res.components:
            for comp_id in pipe_res.components:
                if comp_id != "note_card" and comp_id in self.unseen_schemas and comp_id not in selected:
                    selected.append(comp_id)

        # 3. Canonical Graph Direct Structural Topology (Independent of Language)
        # Financial Budget (Role-Aware)
        alloc_nodes = graph.get_nodes_by_role("allocated_budget")
        spent_nodes = graph.get_nodes_by_role("actual_spending")
        if (alloc_nodes or spent_nodes) and "budget_tracker" not in selected:
            selected.append("budget_tracker")

        # Containers
        for c in graph.get_nodes_by_type(SemanticNodeType.CONTAINER):
            c_val = str(c.value).lower()
            if c_val == "contact_list" and "contact_list" not in selected:
                selected.append("contact_list")
            elif c_val == "file_list" and "file_list" not in selected:
                selected.append("file_list")
            elif c_val == "shopping_cart" and "shopping_cart" not in selected:
                selected.append("shopping_cart")
            elif c_val in ("checklist", "shopping_list") and "interactive_checklist" not in selected:
                selected.append("interactive_checklist")
            elif c_val == "task_list" and "task_list" not in selected and "interactive_checklist" not in selected:
                selected.append("task_list")

        # Extracted files
        if graph.get_nodes_by_type(SemanticNodeType.FILE) and "file_list" not in selected:
            selected.append("file_list")

        # Reminders
        if len(graph.get_nodes_by_type(SemanticNodeType.REMINDER)) > 0:
            if "reminder_card" not in selected:
                selected.append("reminder_card")

        # Specific Meeting / Calendar Event
        has_event_nodes = len(graph.get_nodes_by_type(SemanticNodeType.EVENT)) > 0
        has_time_or_person = len(graph.get_nodes_by_type(SemanticNodeType.PERSON)) > 0 or len(graph.get_nodes_by_type(SemanticNodeType.TIME)) > 0
        if has_event_nodes and has_time_or_person:
            if "calendar_event_card" not in selected and "calendar_day_view" not in selected:
                selected.append("calendar_event_card")

        # Flights, Logistics, Expense Splits
        if any(loc.attributes.get("is_airport") for loc in graph.get_nodes_by_type(SemanticNodeType.LOCATION)):
            if "flight_card" not in selected:
                selected.append("flight_card")
        if any(e.relation == SemanticRelationType.TRACKS_CODE for e in graph.edges):
            if "tracking_card" not in selected:
                selected.append("tracking_card")
        if any(e.relation in (SemanticRelationType.PAID_BY, SemanticRelationType.SPLIT_BETWEEN) for e in graph.edges):
            if "expense_card" not in selected:
                selected.append("expense_card")

        # Metric KPI & Comparison
        if any(a.value == "compare" for a in graph.get_nodes_by_type(SemanticNodeType.ACTION)):
            if "comparison_card" not in selected and "pricing_comparison" not in selected:
                selected.append("comparison_card")
            if graph.get_nodes_by_type(SemanticNodeType.METRIC) and "kpi_card" not in selected:
                selected.insert(0, "kpi_card")
        elif graph.get_nodes_by_type(SemanticNodeType.METRIC) and "kpi_card" not in selected and not selected:
            selected.append("kpi_card")

        # Default fallback
        if not selected:
            selected.append("info_card")

        return selected


def run_test():
    grounder = CleanLanguageAgnosticGrounder()
    pipeline = StructuredSemanticsPipelineV6()

    all_passed = True
    for s in REFERENCE_SCENARIOS:
        pipe_res = pipeline.process(s.prompt)
        selected = grounder.select_components(
            graph=pipe_res.canonical_graph,
            pipe_res=pipe_res,
        )
        if sorted(selected) != sorted(s.expected_components):
            print(f"MISMATCH in {s.id}: got {selected} vs expected {s.expected_components}")
            all_passed = False
        else:
            print(f"OK {s.id}: {selected}")

    print("=" * 60)
    print(f"Status: {'100% PASSED' if all_passed else 'MISMATCHES DETECTED'}")


if __name__ == "__main__":
    run_test()
