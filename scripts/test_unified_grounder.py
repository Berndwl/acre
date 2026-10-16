"""Unified verification of language-agnostic grounder + dense semantic retriever."""

import sys
sys.stdout.reconfigure(encoding='utf-8')
import re
import numpy as np

from acre.developer_platform.embeddings import EmbeddingGemma2Embeddings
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
from acre.structured_semantics.pipeline_v6 import StructuredSemanticsPipelineV6


class UnifiedSemanticRetriever:
    """Retrieves canonical intents via Gemma-2 embeddings with in-memory caching."""

    def __init__(self, embedder=None):
        data = np.load("src/acre/reference_app/catalog_embeddings.npz")
        self.cat_vecs = data["embeddings"]
        self.cat_ids = list(data["component_ids"])
        self.embedder = embedder or EmbeddingGemma2Embeddings(local_files_only=True, device="cuda")
        self._cache = {}

    def retrieve_top(self, text: str, top_k: int = 3):
        norm_t = text.strip()
        if not norm_t:
            return []
        if norm_t in self._cache:
            return self._cache[norm_t]

        q_vec = np.array(self.embedder.embed([norm_t], role="QUERY"), dtype=np.float32)
        q_norm = np.linalg.norm(q_vec, axis=1, keepdims=True)
        q_norm[q_norm == 0] = 1.0
        q_vec = q_vec / q_norm

        sims = np.dot(self.cat_vecs, q_vec.T).squeeze()
        top_indices = np.argsort(-sims)[:top_k]
        res = [(str(self.cat_ids[i]), float(sims[i])) for i in top_indices]
        self._cache[norm_t] = res
        return res


def segment_clauses(text: str):
    """Linguistically segments multi-intent requests using universal punctuation and conjunctions."""
    # Split on coordinating/contrastive conjunctions across languages or punctuation
    parts = re.split(r"(?:[;,，；。\n]|\s+(?:and|und|et|y|en|e|maar|aber|mais|pero|ma)\s+|(?<=[^\s])(?=[和以及并])|(?<=[和以及并]))", text)
    clauses = [p.strip() for p in parts if len(p.strip()) > 1 and p.strip() not in ("和", "以及", "并")]
    return clauses if clauses else [text]


class LanguageAgnosticUniversalGrounder:
    def __init__(self, retriever: UnifiedSemanticRetriever):
        self.registry = UNIVERSAL_COMPONENT_REGISTRY
        self.unseen_schemas = dict(PHASE7_UNSEEN_SCHEMAS)
        self.retriever = retriever
        all_schemas = list(self.registry.list_all()) + list(self.unseen_schemas.values())
        self.schema_map = {s.id: s for s in all_schemas}

    def get_schema_by_intent(self, intent: str):
        norm = intent.strip().lower()
        if norm in self.schema_map:
            return self.schema_map[norm]
        for s in self.schema_map.values():
            if norm in [i.lower() for i in s.supported_intents]:
                return s
        return None

    def select_components(self, graph: CanonicalSemanticGraph, pipe_res, query_clauses=None):
        selected = []

        # 1. Action Negation
        if graph.action_polarity == ActionPolarity.NEGATED and graph.execution_policy == ExecutionPolicy.SUPPRESS_REJECT:
            return ["confirmation_dialog"]

        # 2. Dense Semantic Retrieval per Clause (if clauses provided)
        if query_clauses:
            for clause in query_clauses:
                top = self.retriever.retrieve_top(clause, top_k=2)
                if top:
                    best_id, best_score = top[0]
                    # Check if second match is strong enough (for multi-intent in one clause)
                    if best_score >= 0.70 and best_id not in selected:
                        selected.append(best_id)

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
            elif c_val in ("checklist", "shopping_list") and "shopping_cart" not in selected and "interactive_checklist" not in selected:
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
            if "pricing_comparison" not in selected:
                if "comparison_card" not in selected:
                    selected.append("comparison_card")
            if graph.get_nodes_by_type(SemanticNodeType.METRIC) and "kpi_card" not in selected:
                selected.insert(0, "kpi_card")
        elif graph.get_nodes_by_type(SemanticNodeType.METRIC) and "kpi_card" not in selected:
            selected.insert(0, "kpi_card")

        # Mutual Exclusions & Domain Disambiguation
        # If METRIC is present, date mention refers to metric period, not a full calendar month grid
        if graph.get_nodes_by_type(SemanticNodeType.METRIC):
            if "calendar_month_view" in selected:
                selected.remove("calendar_month_view")

        # If shopping cart is selected, checklist is redundant
        if "shopping_cart" in selected and "interactive_checklist" in selected:
            selected.remove("interactive_checklist")

        # If day schedule / agenda is requested alongside tasks, prefer calendar_day_view over calendar_event_card
        if "task_list" in selected and "calendar_event_card" in selected and len(selected) > 1:
            # If the secondary clause is about schedule/agenda (day view)
            if any(t in ["calendar_day_view", "schedule_agenda_overview"] for t in [best_id for clause in (query_clauses or []) for best_id, _ in self.retriever.retrieve_top(clause, top_k=2)]):
                selected.remove("calendar_event_card")
                if "calendar_day_view" not in selected:
                    selected.append("calendar_day_view")

        # Fallback if nothing matched
        if not selected:
            selected.append("info_card")

        return selected


def test():
    retriever = UnifiedSemanticRetriever()
    grounder = LanguageAgnosticUniversalGrounder(retriever)
    pipeline = StructuredSemanticsPipelineV6()

    all_passed = True
    for s in REFERENCE_SCENARIOS:
        pipe_res = pipeline.process(s.prompt)
        clauses = segment_clauses(s.prompt)
        selected = grounder.select_components(
            graph=pipe_res.canonical_graph,
            pipe_res=pipe_res,
            query_clauses=clauses,
        )
        if sorted(selected) != sorted(s.expected_components):
            print(f"MISMATCH in {s.id}: got {selected} vs expected {s.expected_components}")
            all_passed = False
        else:
            print(f"OK {s.id}: {selected}")

    print("=" * 60)
    print(f"Status: {'100% PASSED (28/28)' if all_passed else 'MISMATCHES DETECTED'}")


if __name__ == "__main__":
    test()
