"""Extended Component Catalog & Formal Input/Output Contracts (Experiment 3).

Equips all UI components and composite patterns with formal schema definitions:
- Semantic descriptions and multi-intent mappings
- Supported action modes (View, Preview, Draft, Commit)
- Required and optional props with static types
- Hard data contract filtering and compatibility validation
"""

from __future__ import annotations

import enum
import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from acre.intent_aware.schemas import (
    ActionMode,
    ComponentPropContract,
    ComponentSchema,
    EntityValue,
)


def _l2_norm(vec: Sequence[float]) -> List[float]:
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


def _dot(a: Sequence[float], b: Sequence[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


# ── Rich Component Catalog ───────────────────────────────────────────────────

INTENT_AWARE_COMPONENT_CATALOG: Dict[str, ComponentSchema] = {
    "calendar_event_card": ComponentSchema(
        id="calendar_event_card",
        title="Calendar Event Card",
        category="calendar",
        semantic_description="Displays or drafts a calendar event, birthday, appointment, or meeting with person, date, and time.",
        supported_intents=["calendar_event", "event", "birthday", "meeting", "appointment", "afspraak", "verjaardag"],
        supported_actions=[ActionMode.PREVIEW, ActionMode.DRAFT, ActionMode.VIEW],
        props={
            "title": ComponentPropContract(name="title", expected_type="str", required=True, description="Title or event summary"),
            "person": ComponentPropContract(name="person", expected_type="str", required=False, description="Person or attendee"),
            "date": ComponentPropContract(name="date", expected_type="str", required=False, description="ISO date YYYY-MM-DD or partial"),
            "time": ComponentPropContract(name="time", expected_type="str", required=False, description="Time in HH:MM"),
            "weekday": ComponentPropContract(name="weekday", expected_type="str", required=False, description="Day of the week"),
            "location": ComponentPropContract(name="location", expected_type="str", required=False, description="Event location"),
            "duration": ComponentPropContract(name="duration", expected_type="int", required=False, default=None, description="Duration in minutes"),
            "recurrence": ComponentPropContract(name="recurrence", expected_type="str", required=False, default=None, description="Recurrence rule"),
        },
        supports_partial_data=True,
        validation_constraints=["has_title_or_person"],
    ),

    "calendar_day_view": ComponentSchema(
        id="calendar_day_view",
        title="Calendar Day View",
        category="calendar",
        semantic_description="Shows the user's agenda, calendar schedule, or events for a specific day or date.",
        supported_intents=["calendar_view", "agenda_view", "schedule", "agenda", "afspraken", "afspraak"],
        supported_actions=[ActionMode.VIEW],
        props={
            "date": ComponentPropContract(name="date", expected_type="str", required=True, description="Target date to display schedule"),
            "view_mode": ComponentPropContract(name="view_mode", expected_type="str", required=False, default="day", description="View mode: day, week, or list"),
            "events": ComponentPropContract(name="events", expected_type="list", required=False, default=[], description="List of events"),
        },
        supports_partial_data=True,
    ),

    "reminder_card": ComponentSchema(
        id="reminder_card",
        title="Reminder Card",
        category="productivity",
        semantic_description="Drafts a notification or reminder for a specific task, item, time, or relative offset.",
        supported_intents=["reminder", "herinnering", "remind_me", "alarm_note"],
        supported_actions=[ActionMode.DRAFT, ActionMode.PREVIEW],
        props={
            "title": ComponentPropContract(name="title", expected_type="str", required=True, description="What to remind about"),
            "date": ComponentPropContract(name="date", expected_type="str", required=False, description="Reminder date"),
            "time": ComponentPropContract(name="time", expected_type="str", required=False, description="Reminder time"),
            "relative_offset": ComponentPropContract(name="relative_offset", expected_type="str", required=False, description="Offset relative to event"),
        },
        supports_partial_data=True,
    ),

    "split_bill_card": ComponentSchema(
        id="split_bill_card",
        title="Split Bill Card",
        category="finance",
        semantic_description="Splits an expense, dinner bill, or total cost among a group of people.",
        supported_intents=["split_bill", "split", "bill_split", "rekening_splitsen"],
        supported_actions=[ActionMode.VIEW, ActionMode.PREVIEW],
        props={
            "amount": ComponentPropContract(name="amount", expected_type="float", required=True, description="Total amount to split"),
            "people": ComponentPropContract(name="people", expected_type="int", required=True, default=2, description="Number of participants"),
            "currency": ComponentPropContract(name="currency", expected_type="str", required=False, default="EUR", description="Currency symbol"),
            "tip_percent": ComponentPropContract(name="tip_percent", expected_type="float", required=False, default=0.0, description="Tip percentage"),
        },
        supports_partial_data=False,
    ),

    "expense_card": ComponentSchema(
        id="expense_card",
        title="Expense Log Card",
        category="finance",
        semantic_description="Logs a paid expense, purchase, receipt, or monetary cost into a budget or category.",
        supported_intents=["expense", "expense_log", "uitgave", "kosten"],
        supported_actions=[ActionMode.DRAFT, ActionMode.PREVIEW, ActionMode.VIEW],
        props={
            "amount": ComponentPropContract(name="amount", expected_type="float", required=False, default=None, description="Amount spent"),
            "period": ComponentPropContract(name="period", expected_type="str", required=False, description="Expense timeframe, e.g. deze maand"),
            "category": ComponentPropContract(name="category", expected_type="str", required=False, default="General", description="Expense category"),
            "description": ComponentPropContract(name="description", expected_type="str", required=False, description="Description or note"),
            "currency": ComponentPropContract(name="currency", expected_type="str", required=False, default="EUR", description="Currency"),
            "date": ComponentPropContract(name="date", expected_type="str", required=False, description="Date of expense"),
        },
        supports_partial_data=True,
    ),

    "calculator_card": ComponentSchema(
        id="calculator_card",
        title="Arithmetic & Percentage Calculator",
        category="math",
        semantic_description="Calculates arithmetic expressions, percentages, VAT (BTW), tips, or fractions.",
        supported_intents=["calculator", "math", "percentage", "rekenmachine", "btw"],
        supported_actions=[ActionMode.VIEW],
        props={
            "expression": ComponentPropContract(name="expression", expected_type="str", required=True, description="Math or percentage formula"),
            "result": ComponentPropContract(name="result", expected_type="float", required=False, description="Calculated answer"),
        },
        supports_partial_data=False,
    ),

    "weather_card": ComponentSchema(
        id="weather_card",
        title="Weather Forecast Card",
        category="weather",
        semantic_description="Displays current weather, temperature, and forecast for a given city or location and date.",
        supported_intents=["weather", "forecast", "weer", "temperatuur"],
        supported_actions=[ActionMode.VIEW],
        props={
            "location": ComponentPropContract(name="location", expected_type="str", required=True, description="City, country, or coordinates"),
            "date": ComponentPropContract(name="date", expected_type="str", required=False, description="Forecast target date"),
        },
        supports_partial_data=True,
    ),

    "kpi_card": ComponentSchema(
        id="kpi_card",
        title="KPI & Revenue Metric",
        category="analytics",
        semantic_description="Visualizes revenue, turnover (omzet), sales numbers, and performance indicators for a quarter or period.",
        supported_intents=["kpi_view", "revenue", "omzet", "metrics", "analytics", "sales"],
        supported_actions=[ActionMode.VIEW],
        props={
            "metric_name": ComponentPropContract(name="metric_name", expected_type="str", required=True, description="Name of KPI or metric"),
            "period": ComponentPropContract(name="period", expected_type="str", required=False, description="Timeframe or fiscal period, e.g. Q3"),
            "value": ComponentPropContract(name="value", expected_type="float", required=False, description="Metric numeric value"),
        },
        supports_partial_data=True,
    ),

    "comparison_card": ComponentSchema(
        id="comparison_card",
        title="Metric & Period Comparison Card",
        category="analytics",
        semantic_description="Compares metrics, revenue, sales, performance, or financial figures across two periods, months, quarters, or datasets side by side.",
        supported_intents=["comparison", "compare_metrics", "period_comparison", "quarterly_comparison", "vergelijk"],
        supported_actions=[ActionMode.VIEW],
        props={
            "period_a": ComponentPropContract(name="period_a", expected_type="str", required=False, default="current_period", description="First period, e.g. januari"),
            "period_b": ComponentPropContract(name="period_b", expected_type="str", required=False, default="previous_period", description="Second period, e.g. februari"),
            "metric": ComponentPropContract(name="metric", expected_type="str", required=False, default="omzet", description="Metric being compared"),
        },
        supports_partial_data=True,
    ),

    "todo_list_card": ComponentSchema(
        id="todo_list_card",
        title="Todo List & Task Checklist",
        category="productivity",
        semantic_description="Maintains a list of todo tasks, action items, checklist items, or groceries, with optional sorting.",
        supported_intents=["todo_list", "todo_task", "todo", "task", "action_item", "checklist", "boodschappen", "takenlijst"],
        supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
        props={
            "task": ComponentPropContract(name="task", expected_type="str", required=False, description="Primary task or action item description"),
            "items": ComponentPropContract(name="items", expected_type="list", required=False, default=[], description="List of items or tasks"),
            "title": ComponentPropContract(name="title", expected_type="str", required=False, default="Items", description="List title"),
            "sort_by": ComponentPropContract(name="sort_by", expected_type="str", required=False, default="natural", description="Sort order: priority, status, natural"),
        },
        supports_partial_data=True,
    ),

    "timer_card": ComponentSchema(
        id="timer_card",
        title="Focus & Countdown Timer",
        category="utility",
        semantic_description="Starts an active countdown or focus interval for a set number of minutes or seconds.",
        supported_intents=["timer", "countdown", "kookwekker", "pomodoro"],
        supported_actions=[ActionMode.PREVIEW, ActionMode.DRAFT],
        props={
            "seconds": ComponentPropContract(name="seconds", expected_type="int", required=True, default=60, description="Duration in seconds"),
            "label": ComponentPropContract(name="label", expected_type="str", required=False, description="Timer activity label"),
        },
        supports_partial_data=False,
    ),

    "unit_convert_card": ComponentSchema(
        id="unit_convert_card",
        title="Unit Converter Card",
        category="utility",
        semantic_description="Converts physical quantities between units: miles to km, pounds to kg, fahrenheit to celsius.",
        supported_intents=["unit_convert", "convert", "omrekenen", "eenheden"],
        supported_actions=[ActionMode.VIEW],
        props={
            "value": ComponentPropContract(name="value", expected_type="float", required=True, description="Source value"),
            "from_unit": ComponentPropContract(name="from_unit", expected_type="str", required=True, description="Source unit"),
            "to_unit": ComponentPropContract(name="to_unit", expected_type="str", required=True, description="Target unit"),
            "result": ComponentPropContract(name="result", expected_type="float", required=False, description="Converted result"),
        },
        supports_partial_data=False,
    ),

    "note_card": ComponentSchema(
        id="note_card",
        title="Memo & Note Card",
        category="productivity",
        semantic_description="Records a freeform text note, idea, thought, memo, or fallback content.",
        supported_intents=["note", "memo", "generic", "notitie", "gedachte"],
        supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
        props={
            "text": ComponentPropContract(name="text", expected_type="str", required=True, description="Body text of note"),
            "title": ComponentPropContract(name="title", expected_type="str", required=False, default="Note", description="Note heading"),
        },
        supports_partial_data=True,
    ),
}


# ── Schema-Guided Retriever ───────────────────────────────────────────────────

class RetrievalStrategy(str, enum.Enum):
    DESCRIPTION_ONLY = "DESCRIPTION_ONLY"
    SCHEMA_AWARE = "SCHEMA_AWARE"
    CONTRACT_FILTERED = "CONTRACT_FILTERED"
    COMPATIBILITY_RERANKED = "COMPATIBILITY_RERANKED"


class SchemaGuidedRetriever:
    """Retrieves components using embeddings, prototype anchors, and schema contracts."""

    def __init__(self, embeddings_provider: Any = None, dimensions: int = 256) -> None:
        self.dimensions = dimensions
        self.provider = embeddings_provider
        self.catalog = INTENT_AWARE_COMPONENT_CATALOG
        self._cached_schema_vectors: Dict[str, List[float]] = {}

    def _ensure_provider(self) -> Any:
        if self.provider is None:
            from acre.developer_platform.embeddings import EmbeddingGemma2Embeddings
            self.provider = EmbeddingGemma2Embeddings(
                dimensions=self.dimensions,
                device="auto",
                precision="auto",
                local_files_only=True,
            )
        return self.provider

    def _get_schema_vector(self, comp_id: str) -> List[float]:
        if comp_id not in self._cached_schema_vectors:
            schema = self.catalog[comp_id]
            props_str = ", ".join(f"{k} ({v.expected_type})" for k, v in schema.props.items())
            text = f"{schema.title}: {schema.semantic_description} Props: [{props_str}]. Intents: {', '.join(schema.supported_intents)}"

            prov = self._ensure_provider()
            from acre.developer_platform.embeddings import embed_with_role
            raw = embed_with_role(prov, [text], "DOCUMENT")[0][:self.dimensions]
            self._cached_schema_vectors[comp_id] = _l2_norm(raw)

        return self._cached_schema_vectors[comp_id]

    def retrieve(
        self,
        query: str,
        extracted_entities: Optional[Dict[str, EntityValue]] = None,
        top_k: int = 3,
        strategy: str = "COMPATIBILITY_RERANKED",
    ) -> List[Tuple[ComponentSchema, float]]:
        """Retrieves and scores component schemas under specified strategy.
        
        Strategies:
        - DESCRIPTION_ONLY: Cosine similarity with description.
        - SCHEMA_AWARE: Semantic match against description + props contract.
        - CONTRACT_FILTERED: Filters out components whose hard required props are completely missing.
        - COMPATIBILITY_RERANKED: Schema match reranked by entity compatibility bonus.
        """
        prov = self._ensure_provider()
        from acre.developer_platform.embeddings import embed_with_role
        q_vec = _l2_norm(embed_with_role(prov, [query], "QUERY")[0][:self.dimensions])

        scored: List[Tuple[ComponentSchema, float]] = []

        for cid, schema in self.catalog.items():
            base_sim = _dot(q_vec, self._get_schema_vector(cid))
            score = base_sim

            if strategy == "CONTRACT_FILTERED" and extracted_entities is not None:
                # If component requires props that have zero overlap with extracted entities, penalize heavily
                reqs = schema.get_required_props()
                if reqs and not any(r in extracted_entities for r in reqs):
                    score -= 0.50

            elif strategy == "COMPATIBILITY_RERANKED" and extracted_entities is not None:
                # Bonus for each entity that maps cleanly to a defined schema prop
                matched_props = sum(1 for e in extracted_entities if e in schema.props)
                prop_ratio = matched_props / max(len(schema.props), 1)
                score = 0.7 * base_sim + 0.3 * prop_ratio

            scored.append((schema, round(score, 4)))

        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]
