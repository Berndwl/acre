"""Universal Declarative Component Registry for ACRE Generative UI (v7.0-GA).

Defines 60 genuinely distinct component schemas across 6 functional families:
- Family A: Information & Content (10 components)
- Family B: Data Visualization (10 components)
- Family C: Forms & Input (10 components)
- Family D: Productivity (10 components)
- Family E: Commerce & Finance (8 components)
- Family F: Workflow & Utility (12 components)

Every component defines typed props contracts, defaults, actions, validation rules,
responsive behaviors, accessibility roles, and example semantic queries.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from acre.intent_aware.schemas import (
    ActionMode,
    ComponentPropContract,
    ComponentSchema,
)


class ComponentFamily(str, enum.Enum):
    INFORMATION = "information"
    VISUALIZATION = "visualization"
    FORMS = "forms"
    PRODUCTIVITY = "productivity"
    COMMERCE = "commerce"
    WORKFLOW = "workflow"


@dataclass
class UniversalPropContract(ComponentPropContract):
    """Extended typed prop contract with rich metadata."""
    pass


@dataclass
class UniversalComponentSchema(ComponentSchema):
    """Universal declarative schema governing semantic grounding, validation, and rendering."""
    version: str = "1.0"
    family: ComponentFamily = ComponentFamily.INFORMATION
    supported_ui_actions: List[str] = field(default_factory=list)
    allowed_children: List[str] = field(default_factory=list)
    data_binding_shape: str = "record"  # "primitive", "record", "list_records", "time_series", "matrix"
    responsive_behavior: str = "full-width"  # "full-width", "grid-item", "flex-shrink", "modal", "sidebar"
    accessibility_role: str = "region"  # "region", "article", "form", "table", "status", "dialog", "list"
    example_queries: List[str] = field(default_factory=list)

    def validate_props(self, props: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """Validates a dictionary of props against this schema's contracts."""
        errors: List[str] = []
        for name, contract in self.props.items():
            if contract.required and (name not in props or props[name] is None):
                errors.append(f"Missing required property: '{name}'")
            elif name in props and props[name] is not None:
                val = props[name]
                ok, err = contract.validate_value(val)
                if not ok:
                    errors.append(err or f"Validation failed for prop '{name}'")
        return len(errors) == 0, errors

    def get_effective_props(self, user_props: Dict[str, Any]) -> Dict[str, Any]:
        """Merges user-provided props with schema defaults."""
        effective = dict(self.default_props)
        for name, contract in self.props.items():
            if contract.default is not None and name not in effective:
                effective[name] = contract.default
        effective.update(user_props)
        return effective


class UniversalComponentRegistry:
    """Central registry holding all 60 component schemas with discovery and validation."""

    def __init__(self) -> None:
        self._components: Dict[str, UniversalComponentSchema] = {}
        self._initialize_library()

    def register(self, schema: UniversalComponentSchema) -> None:
        """Registers or updates a component schema."""
        self._components[schema.id] = schema

    def get(self, component_id: str) -> Optional[UniversalComponentSchema]:
        """Retrieves a schema by ID."""
        return self._components.get(component_id)

    def list_all(self) -> List[UniversalComponentSchema]:
        """Returns all registered schemas."""
        return list(self._components.values())

    def list_by_family(self, family: ComponentFamily) -> List[UniversalComponentSchema]:
        """Returns schemas matching a component family."""
        return [c for c in self._components.values() if c.family == family]

    def count(self) -> int:
        """Returns total count of registered distinct components."""
        return len(self._components)

    def to_catalog_dict(self) -> Dict[str, ComponentSchema]:
        """Converts registered schemas to standard ACRE ComponentSchema catalog dict."""
        return {cid: schema for cid, schema in self._components.items()}

    def _initialize_library(self) -> None:
        """Populates the complete 60-component library."""

        # ═══════════════════════════════════════════════════════════════════
        # FAMILY A: INFORMATION & CONTENT (10 Components)
        # ═══════════════════════════════════════════════════════════════════

        # 1. Text Block
        self.register(UniversalComponentSchema(
            id="text_block",
            title="Text Block",
            category="content",
            family=ComponentFamily.INFORMATION,
            semantic_description="Displays a single block of plain or styled text with customizable alignment and font size.",
            supported_intents=["text_block", "text", "paragraph", "description", "note_text"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=[],
            props={
                "content": UniversalPropContract(name="content", expected_type="str", required=True, default=""),
                "size": UniversalPropContract(name="size", expected_type="str", default="base", allowed_values=["sm", "base", "lg", "xl"]),
                "align": UniversalPropContract(name="align", expected_type="str", default="left", allowed_values=["left", "center", "right", "justify"]),
                "color": UniversalPropContract(name="color", expected_type="str", default="default"),
            },
            default_props={"content": "Default informational text.", "size": "base", "align": "left", "color": "default"},
            data_binding_shape="primitive",
            accessibility_role="article",
            example_queries=["Show descriptive text", "Display notes on the policy", "Toon een toelichting"],
        ))

        # 2. Rich Text Display
        self.register(UniversalComponentSchema(
            id="rich_text",
            title="Rich Text Display",
            category="content",
            family=ComponentFamily.INFORMATION,
            semantic_description="Renders multi-paragraph formatted markdown text, hyperlinks, inline emphasis, and code snippets.",
            supported_intents=["rich_text", "markdown", "formatted_text", "article", "document_text"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=[],
            props={
                "markdown": UniversalPropContract(name="markdown", expected_type="str", required=True, default=""),
                "lead_paragraph": UniversalPropContract(name="lead_paragraph", expected_type="bool", default=False),
            },
            default_props={"markdown": "### Overview\nThis is formatted **markdown** text with [documentation links](https://example.com).", "lead_paragraph": False},
            data_binding_shape="primitive",
            accessibility_role="article",
            example_queries=["Show the formatted release notes in markdown", "Display article summary", "Toon uitgebreide documentatie"],
        ))

        # 3. Heading Card
        self.register(UniversalComponentSchema(
            id="heading_card",
            title="Heading Card",
            category="content",
            family=ComponentFamily.INFORMATION,
            semantic_description="Prominent section heading title with optional subtitle, category badge, and divider.",
            supported_intents=["heading_card", "heading", "title", "section_header", "headline"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=[],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", required=True, default="Section Title"),
                "subtitle": UniversalPropContract(name="subtitle", expected_type="str", default=""),
                "badge": UniversalPropContract(name="badge", expected_type="str", default=""),
                "level": UniversalPropContract(name="level", expected_type="int", default=1, allowed_values=[1, 2, 3, 4]),
            },
            default_props={"title": "Dashboard Overview", "subtitle": "Real-time summary of business metrics", "badge": "LIVE", "level": 1},
            data_binding_shape="record",
            accessibility_role="region",
            example_queries=["Add heading 'Executive Summary'", "Title section Financial Report", "Koptekst Kwartaalcijfers"],
        ))

        # 4. Callout Card
        self.register(UniversalComponentSchema(
            id="callout_card",
            title="Callout Card",
            category="content",
            family=ComponentFamily.INFORMATION,
            semantic_description="Highlighted contextual callout banner with status variants (info, warning, success, error) and dismiss action.",
            supported_intents=["callout_card", "callout", "alert", "banner", "notice"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["dismiss"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", required=True, default="Attention"),
                "message": UniversalPropContract(name="message", expected_type="str", required=True, default=""),
                "variant": UniversalPropContract(name="variant", expected_type="str", default="info", allowed_values=["info", "warning", "success", "error"]),
                "dismissible": UniversalPropContract(name="dismissible", expected_type="bool", default=True),
            },
            default_props={"title": "Scheduled Maintenance", "message": "The system will undergo scheduled updates at midnight.", "variant": "info", "dismissible": True},
            data_binding_shape="record",
            accessibility_role="status",
            example_queries=["Show warning banner about network maintenance", "Display success notice", "Toon een waarschuwing"],
        ))

        # 5. Info Card
        self.register(UniversalComponentSchema(
            id="info_card",
            title="Information Card",
            category="content",
            family=ComponentFamily.INFORMATION,
            semantic_description="Structured information card displaying an icon, title, body description, and optional action link.",
            supported_intents=["info_card", "card", "feature_card"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["interact"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", required=True, default="Information"),
                "description": UniversalPropContract(name="description", expected_type="str", required=True, default=""),
                "tag": UniversalPropContract(name="tag", expected_type="str", default=""),
                "action_label": UniversalPropContract(name="action_label", expected_type="str", default="Learn More"),
            },
            default_props={"title": "Security Best Practices", "description": "Ensure multi-factor authentication is active on all workspace accounts.", "tag": "POLICY", "action_label": "Read Policy"},
            data_binding_shape="record",
            accessibility_role="region",
            example_queries=["Show card for security policy", "Display information card about backup schedule", "Informatiekaart over opslag"],
        ))

        # 6. Expandable Accordion
        self.register(UniversalComponentSchema(
            id="accordion_card",
            title="Expandable Accordion",
            category="content",
            family=ComponentFamily.INFORMATION,
            semantic_description="Collapsible accordion section containing multiple expandable panels with headers and hidden content.",
            supported_intents=["accordion_card", "accordion", "collapsible", "faq", "expandable"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["expand", "collapse"],
            props={
                "items": UniversalPropContract(name="items", expected_type="list", required=True, default=[]),
                "allow_multiple": UniversalPropContract(name="allow_multiple", expected_type="bool", default=False),
                "active_index": UniversalPropContract(name="active_index", expected_type="int", default=0),
            },
            default_props={
                "items": [
                    {"id": "acc_1", "title": "What is ACRE Generative UI?", "content": "ACRE translates natural language into typed, composable frontend scene graphs."},
                    {"id": "acc_2", "title": "How does schema grounding work?", "content": "Components declare typed prop contracts which are populated deterministically from canonical semantic graphs."},
                    {"id": "acc_3", "title": "Are external LLMs required?", "content": "No, local fast-path execution operates with sub-millisecond latency on CPU."},
                ],
                "allow_multiple": False,
                "active_index": 0,
            },
            data_binding_shape="list_records",
            accessibility_role="region",
            example_queries=["Show FAQ accordion", "Display collapsible details", "Toon een uitklapbare vraag en antwoord lijst"],
        ))

        # 7. Tabs Card
        self.register(UniversalComponentSchema(
            id="tabs_card",
            title="Tabbed Navigation",
            category="content",
            family=ComponentFamily.INFORMATION,
            semantic_description="Tabbed layout container organizing content panels under selectable navigation headers.",
            supported_intents=["tabs_card", "tabs", "tab_panel", "tabbed_view"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["select_tab"],
            props={
                "tabs": UniversalPropContract(name="tabs", expected_type="list", required=True, default=[]),
                "active_tab_id": UniversalPropContract(name="active_tab_id", expected_type="str", default=""),
            },
            default_props={
                "tabs": [
                    {"id": "tab_overview", "label": "Overview", "content": "System status is healthy. All services operational."},
                    {"id": "tab_metrics", "label": "Metrics", "content": "Throughput: 1,420 req/s. P95 Latency: 0.32 ms."},
                    {"id": "tab_logs", "label": "Audit Logs", "content": "Zero exceptions recorded in the last 24 hours."},
                ],
                "active_tab_id": "tab_overview",
            },
            data_binding_shape="list_records",
            accessibility_role="region",
            example_queries=["Show tabbed view with Overview, Metrics and Logs", "Create tabs for settings", "Maak tabbladen voor rapportage"],
        ))

        # 8. Timeline Card
        self.register(UniversalComponentSchema(
            id="timeline_card",
            title="Timeline Card",
            category="content",
            family=ComponentFamily.INFORMATION,
            semantic_description="Chronological event timeline displaying milestones, timestamps, event descriptions, and status dots.",
            supported_intents=["timeline_card", "timeline", "milestones", "history", "chronology"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=[],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Project Milestones"),
                "events": UniversalPropContract(name="events", expected_type="list", required=True, default=[]),
            },
            default_props={
                "title": "Release Roadmap",
                "events": [
                    {"timestamp": "2026-10-01", "title": "Architecture Freeze", "description": "Canonical semantic graph interfaces locked.", "status": "completed"},
                    {"timestamp": "2026-10-08", "title": "Universal Grounder", "description": "Zero-parser schema extraction certified.", "status": "completed"},
                    {"timestamp": "2026-10-15", "title": "Reference Application", "description": "Full 60-component library deployed.", "status": "in_progress"},
                    {"timestamp": "2026-10-22", "title": "Production Rollout", "description": "Enterprise cluster deployment.", "status": "pending"},
                ],
            },
            data_binding_shape="list_records",
            accessibility_role="list",
            example_queries=["Show project timeline", "Display history of releases", "Tijdlijn van de implementatie tonen"],
        ))

        # 9. Stepper Card
        self.register(UniversalComponentSchema(
            id="stepper_card",
            title="Workflow Stepper Card",
            category="workflow",
            family=ComponentFamily.INFORMATION,
            semantic_description="Horizontal or vertical multi-step progress stepper showing completed, active, and upcoming workflow stages and pipeline steps.",
            supported_intents=["stepper_card", "workflow_stepper", "stepper", "workflow_steps", "steps"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["step_forward", "step_back"],
            props={
                "steps": UniversalPropContract(name="steps", expected_type="list", required=True, default=[]),
                "current_step": UniversalPropContract(name="current_step", expected_type="int", default=1),
            },
            default_props={
                "steps": [
                    {"step": 1, "title": "Prompt Parsing", "description": "Linguistic decomposition & intent identification"},
                    {"step": 2, "title": "Semantic Grounding", "description": "Canonical graph node & relation binding"},
                    {"step": 3, "title": "Scene Composition", "description": "Typed DAG rendering & reactive data flows"},
                    {"step": 4, "title": "Verification", "description": "Automated DAG cycle check & guardrail check"},
                ],
                "current_step": 2,
            },
            data_binding_shape="list_records",
            accessibility_role="region",
            example_queries=["Show workflow steps", "Display stepper for onboarding", "Stappenplan voor validatie"],
        ))

        # 10. Key-Value Details
        self.register(UniversalComponentSchema(
            id="key_value_details",
            title="Key-Value Details",
            category="content",
            family=ComponentFamily.INFORMATION,
            semantic_description="Structured two-column specification table displaying entity attributes, labels, values, and copy buttons.",
            supported_intents=["key_value_details", "key_value", "details", "attributes", "specs"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["copy"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Properties"),
                "entries": UniversalPropContract(name="entries", expected_type="list", required=True, default=[]),
            },
            default_props={
                "title": "Hardware Specifications",
                "entries": [
                    {"label": "Host GPU", "value": "NVIDIA RTX 2000 Ada Generation"},
                    {"label": "VRAM Total", "value": "8.59 GB GDDR6"},
                    {"label": "CUDA Compute", "value": "Version 12.8 (Cap 8.9)"},
                    {"label": "Inference Route", "value": "B12 Adaptive Fast-Path (0.32 ms)"},
                ],
            },
            data_binding_shape="list_records",
            accessibility_role="table",
            example_queries=["Show system details and properties", "Display metadata attributes", "Toon specificaties van de machine"],
        ))

        # ═══════════════════════════════════════════════════════════════════
        # FAMILY B: DATA VISUALIZATION (10 Components)
        # ═══════════════════════════════════════════════════════════════════

        # 11. KPI / Metric Card
        self.register(UniversalComponentSchema(
            id="kpi_card",
            title="KPI Metric Card",
            category="analytics",
            family=ComponentFamily.VISUALIZATION,
            semantic_description="Single metric card with prominent primary value, delta percentage change, trend direction, and period label.",
            supported_intents=["kpi_card", "kpi", "metric", "revenue", "sales", "churn"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=[],
            props={
                "metric": UniversalPropContract(name="metric", expected_type="str", required=True, default="Revenue"),
                "value": UniversalPropContract(name="value", expected_type="str", default="€ 124,500"),
                "delta": UniversalPropContract(name="delta", expected_type="str", default="+12.4%"),
                "trend": UniversalPropContract(name="trend", expected_type="str", default="up", allowed_values=["up", "down", "neutral"]),
                "period": UniversalPropContract(name="period", expected_type="str", default="Q3 2026"),
            },
            default_props={"metric": "Monthly Recurring Revenue", "value": "€ 84,250", "delta": "+8.2%", "trend": "up", "period": "October 2026"},
            data_binding_shape="record",
            accessibility_role="status",
            example_queries=["Show my revenue for October", "KPI metric for user growth", "Toon mijn omzet van deze maand"],
        ))

        # 12. Comparison Card
        self.register(UniversalComponentSchema(
            id="comparison_card",
            title="Comparison Card",
            category="analytics",
            family=ComponentFamily.VISUALIZATION,
            semantic_description="Side-by-side or delta variance card comparing performance between two time periods or entities.",
            supported_intents=["comparison_card", "compare", "comparison"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=[],
            props={
                "target": UniversalPropContract(name="target", expected_type="str", default="prior_period"),
                "metric_name": UniversalPropContract(name="metric_name", expected_type="str", default="Revenue"),
                "current_value": UniversalPropContract(name="current_value", expected_type="str", default="€ 84,250"),
                "prior_value": UniversalPropContract(name="prior_value", expected_type="str", default="€ 77,800"),
                "delta_value": UniversalPropContract(name="delta_value", expected_type="str", default="+€ 6,450 (+8.3%)"),
                "current_period": UniversalPropContract(name="current_period", expected_type="str", default="October 2026"),
                "prior_period": UniversalPropContract(name="prior_period", expected_type="str", default="September 2026"),
            },
            default_props={
                "target": "prior_period",
                "metric_name": "Operating Margin",
                "current_value": "34.2%",
                "prior_value": "31.8%",
                "delta_value": "+2.4%",
                "current_period": "Q3",
                "prior_period": "Q2",
            },
            data_binding_shape="record",
            accessibility_role="region",
            example_queries=["Compare Q3 revenue with Q2", "Compare this month with last month", "Vergelijk omzet met vorige maand"],
        ))

        # 13. Line Chart
        self.register(UniversalComponentSchema(
            id="line_chart",
            title="Line Chart",
            category="visualization",
            family=ComponentFamily.VISUALIZATION,
            semantic_description="Continuous time-series line chart with data points, axes, grid lines, and interactive tooltip markers.",
            supported_intents=["line_chart", "trend_line", "time_series_chart"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["interact"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Performance Trend"),
                "labels": UniversalPropContract(name="labels", expected_type="list", required=True, default=[]),
                "series": UniversalPropContract(name="series", expected_type="list", required=True, default=[]),
            },
            default_props={
                "title": "Weekly Active Users",
                "labels": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
                "series": [{"name": "Active Users", "data": [1200, 1450, 1680, 1620, 1890, 2100, 2350], "color": "#6366f1"}],
            },
            data_binding_shape="time_series",
            accessibility_role="region",
            example_queries=["Show user trend line chart", "Display weekly activity as a line graph", "Lijngrafiek van bezoekers"],
        ))

        # 14. Bar Chart
        self.register(UniversalComponentSchema(
            id="bar_chart",
            title="Bar Chart",
            category="visualization",
            family=ComponentFamily.VISUALIZATION,
            semantic_description="Categorical column or bar chart comparing discrete entities, categories, or monthly totals.",
            supported_intents=["bar_chart", "column_chart", "histogram"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["interact"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Category Comparison"),
                "categories": UniversalPropContract(name="categories", expected_type="list", required=True, default=[]),
                "values": UniversalPropContract(name="values", expected_type="list", required=True, default=[]),
                "orientation": UniversalPropContract(name="orientation", expected_type="str", default="vertical", allowed_values=["vertical", "horizontal"]),
            },
            default_props={
                "title": "Monthly Cloud Spend",
                "categories": ["Compute", "Storage", "Database", "Networking", "AI Inference"],
                "values": [4200, 1850, 2900, 1200, 3100],
                "orientation": "vertical",
            },
            data_binding_shape="list_records",
            accessibility_role="region",
            example_queries=["Bar chart of expenses by category", "Make this a bar chart", "Staafdiagram van kosten per afdeling"],
        ))

        # 15. Area Chart
        self.register(UniversalComponentSchema(
            id="area_chart",
            title="Area Chart",
            category="visualization",
            family=ComponentFamily.VISUALIZATION,
            semantic_description="Cumulative area chart highlighting cumulative volume and time-series distribution under shaded curves.",
            supported_intents=["area_chart", "shaded_chart", "cumulative_trend"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=[],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Cumulative Volume"),
                "labels": UniversalPropContract(name="labels", expected_type="list", required=True, default=[]),
                "values": UniversalPropContract(name="values", expected_type="list", required=True, default=[]),
            },
            default_props={
                "title": "Total Processed Inferences",
                "labels": ["08:00", "10:00", "12:00", "14:00", "16:00", "18:00"],
                "values": [350, 920, 1850, 2940, 4120, 5600],
            },
            data_binding_shape="time_series",
            accessibility_role="region",
            example_queries=["Show area chart of API traffic", "Cumulative volume graph", "Vlakdiagram van verwerkte transacties"],
        ))

        # 16. Donut / Pie Chart
        self.register(UniversalComponentSchema(
            id="donut_chart",
            title="Donut / Pie Chart",
            category="visualization",
            family=ComponentFamily.VISUALIZATION,
            semantic_description="Radial circular chart illustrating proportional slice breakdowns with legend and percentage figures.",
            supported_intents=["donut_chart", "pie_chart"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["interact"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Distribution Breakdown"),
                "segments": UniversalPropContract(name="segments", expected_type="list", required=True, default=[]),
            },
            default_props={
                "title": "Expense Distribution",
                "segments": [
                    {"label": "Engineering", "value": 45, "color": "#6366f1"},
                    {"label": "Marketing", "value": 25, "color": "#10b981"},
                    {"label": "Operations", "value": 20, "color": "#f59e0b"},
                    {"label": "Admin", "value": 10, "color": "#ec4899"},
                ],
            },
            data_binding_shape="list_records",
            accessibility_role="region",
            example_queries=["Show pie chart of budget split", "Donut chart of portfolio distribution", "Cirkeldiagram van uitgaven"],
        ))

        # 17. Scatter Plot
        self.register(UniversalComponentSchema(
            id="scatter_plot",
            title="Scatter Plot",
            category="visualization",
            family=ComponentFamily.VISUALIZATION,
            semantic_description="Two-dimensional coordinate plot showing correlation clusters between two numeric variables.",
            supported_intents=["scatter_plot", "correlation"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=[],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Correlation Plot"),
                "x_label": UniversalPropContract(name="x_label", expected_type="str", default="Latency (ms)"),
                "y_label": UniversalPropContract(name="y_label", expected_type="str", default="Accuracy (%)"),
                "points": UniversalPropContract(name="points", expected_type="list", required=True, default=[]),
            },
            default_props={
                "title": "Pipeline Latency vs Semantic Accuracy",
                "x_label": "Latency (ms)",
                "y_label": "Accuracy (%)",
                "points": [
                    {"x": 0.32, "y": 100.0, "label": "CPU Fast-Path"},
                    {"x": 8.31, "y": 100.0, "label": "Adaptive B12"},
                    {"x": 159.5, "y": 98.5, "label": "Dense GPU"},
                    {"x": 4807.0, "y": 94.2, "label": "LLM Baseline"},
                ],
            },
            data_binding_shape="list_records",
            accessibility_role="region",
            example_queries=["Scatter plot of latency vs accuracy", "Correlation between price and conversions", "Spreidingsdiagram van prestaties"],
        ))

        # 18. Progress Indicator
        self.register(UniversalComponentSchema(
            id="progress_indicator",
            title="Progress Indicator",
            category="visualization",
            family=ComponentFamily.VISUALIZATION,
            semantic_description="Visual progress bar showing completion percentage, current vs target counts, and status label.",
            supported_intents=["progress_indicator", "progress", "completion_bar"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=[],
            props={
                "label": UniversalPropContract(name="label", expected_type="str", default="Task Completion"),
                "percent": UniversalPropContract(name="percent", expected_type="float", default=75.0),
                "current": UniversalPropContract(name="current", expected_type="float", default=75.0),
                "total": UniversalPropContract(name="total", expected_type="float", default=100.0),
                "status_text": UniversalPropContract(name="status_text", expected_type="str", default="75 of 100 finished"),
            },
            default_props={"label": "Sprint Velocity Target", "percent": 82.5, "current": 33.0, "total": 40.0, "status_text": "33 of 40 points delivered"},
            data_binding_shape="record",
            accessibility_role="progressbar",
            example_queries=["Show completion progress bar", "Progress of project delivery", "Voortgangsbalk van taken tonen"],
        ))

        # 19. Gauge Card
        self.register(UniversalComponentSchema(
            id="gauge_card",
            title="Gauge Card",
            category="visualization",
            family=ComponentFamily.VISUALIZATION,
            semantic_description="Radial semi-circular gauge displaying current resource utilization against green, warning, and critical zones.",
            supported_intents=["gauge_card", "gauge", "meter", "meter_card"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=[],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="CPU Utilization"),
                "value": UniversalPropContract(name="value", expected_type="float", default=42.0),
                "min_val": UniversalPropContract(name="min_val", expected_type="float", default=0.0),
                "max_val": UniversalPropContract(name="max_val", expected_type="float", default=100.0),
                "unit": UniversalPropContract(name="unit", expected_type="str", default="%"),
            },
            default_props={"title": "GPU VRAM Allocation", "value": 18.5, "min_val": 0.0, "max_val": 100.0, "unit": "%"},
            data_binding_shape="record",
            accessibility_role="meter",
            example_queries=["Show meter gauge for memory usage", "Display server health gauge", "Meter voor bezettingsgraad"],
        ))

        # 20. Data Table
        self.register(UniversalComponentSchema(
            id="data_table",
            title="Data Table",
            category="visualization",
            family=ComponentFamily.VISUALIZATION,
            semantic_description="Interactive data table featuring column sorting, search filtering, row selection, and pagination.",
            supported_intents=["data_table", "table", "grid"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["sort", "search", "select_row"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Records"),
                "columns": UniversalPropContract(name="columns", expected_type="list", required=True, default=[]),
                "rows": UniversalPropContract(name="rows", expected_type="list", required=True, default=[]),
            },
            default_props={
                "title": "Active Client Accounts",
                "columns": [
                    {"key": "name", "label": "Client Name"},
                    {"key": "tier", "label": "Plan Tier"},
                    {"key": "seats", "label": "Active Seats"},
                    {"key": "renewal", "label": "Next Renewal"},
                ],
                "rows": [
                    {"name": "Acme Global", "tier": "Enterprise", "seats": 120, "renewal": "2026-12-01"},
                    {"name": "Beta Labs", "tier": "Pro", "seats": 35, "renewal": "2026-11-15"},
                    {"name": "CyberTech", "tier": "Enterprise", "seats": 240, "renewal": "2027-01-20"},
                    {"name": "Delta Dynamics", "tier": "Starter", "seats": 10, "renewal": "2026-10-31"},
                ],
            },
            data_binding_shape="list_records",
            accessibility_role="table",
            example_queries=["Show table of clients and plans", "Display data grid with columns", "Toon een tabel met accounts"],
        ))

        # ═══════════════════════════════════════════════════════════════════
        # FAMILY C: FORMS & INPUT (10 Components)
        # ═══════════════════════════════════════════════════════════════════

        # 21. Text Input
        self.register(UniversalComponentSchema(
            id="text_input",
            title="Text Input Field",
            category="forms",
            family=ComponentFamily.FORMS,
            semantic_description="Single-line textual input field with label, placeholder, validation regex, and value binding.",
            supported_intents=["text_input", "input", "textfield"],
            supported_actions=[ActionMode.EDIT],
            supported_ui_actions=["submit"],
            props={
                "label": UniversalPropContract(name="label", expected_type="str", required=True, default="Full Name"),
                "value": UniversalPropContract(name="value", expected_type="str", default=""),
                "placeholder": UniversalPropContract(name="placeholder", expected_type="str", default="Enter value..."),
                "required": UniversalPropContract(name="required", expected_type="bool", default=False),
            },
            default_props={"label": "Project Title", "value": "", "placeholder": "e.g. Q4 Migration", "required": True},
            data_binding_shape="primitive",
            accessibility_role="form",
            example_queries=["Add input field for project title", "Text input for customer name", "Invoerveld voor naam"],
        ))

        # 22. Multiline Text Area
        self.register(UniversalComponentSchema(
            id="multiline_input",
            title="Multiline Text Area",
            category="forms",
            family=ComponentFamily.FORMS,
            semantic_description="Expandable multi-line textarea suitable for comments, descriptions, notes, and user feedback.",
            supported_intents=["multiline_input", "textarea", "multiline", "comments_input"],
            supported_actions=[ActionMode.EDIT],
            supported_ui_actions=[],
            props={
                "label": UniversalPropContract(name="label", expected_type="str", required=True, default="Description"),
                "value": UniversalPropContract(name="value", expected_type="str", default=""),
                "rows": UniversalPropContract(name="rows", expected_type="int", default=4),
                "placeholder": UniversalPropContract(name="placeholder", expected_type="str", default="Write notes here..."),
            },
            default_props={"label": "Meeting Notes", "value": "", "rows": 4, "placeholder": "Key takeaways and action items..."},
            data_binding_shape="primitive",
            accessibility_role="form",
            example_queries=["Textarea for notes", "Add description input box", "Groot tekstvak voor opmerkingen"],
        ))

        # 23. Number Input
        self.register(UniversalComponentSchema(
            id="number_input",
            title="Number Input",
            category="forms",
            family=ComponentFamily.FORMS,
            semantic_description="Numeric stepper input with minimum, maximum, step increments, and unit badge.",
            supported_intents=["number_input", "stepper_input", "numeric_field"],
            supported_actions=[ActionMode.EDIT],
            supported_ui_actions=[],
            props={
                "label": UniversalPropContract(name="label", expected_type="str", required=True, default="Quantity"),
                "value": UniversalPropContract(name="value", expected_type="float", default=1.0),
                "min": UniversalPropContract(name="min", expected_type="float", default=0.0),
                "max": UniversalPropContract(name="max", expected_type="float", default=100.0),
                "step": UniversalPropContract(name="step", expected_type="float", default=1.0),
                "unit": UniversalPropContract(name="unit", expected_type="str", default="units"),
            },
            default_props={"label": "Attendee Capacity", "value": 25.0, "min": 1.0, "max": 200.0, "step": 1.0, "unit": "people"},
            data_binding_shape="primitive",
            accessibility_role="form",
            example_queries=["Number input for quantity", "Set capacity limit", "Invoerveld voor aantal personen"],
        ))

        # 24. Date Picker
        self.register(UniversalComponentSchema(
            id="date_picker",
            title="Date Picker",
            category="forms",
            family=ComponentFamily.FORMS,
            semantic_description="Interactive calendar date selection input supporting ISO date formatting and range constraints.",
            supported_intents=["date_picker", "select_date"],
            supported_actions=[ActionMode.EDIT],
            supported_ui_actions=["select_date"],
            props={
                "label": UniversalPropContract(name="label", expected_type="str", required=True, default="Select Date"),
                "value": UniversalPropContract(name="value", expected_type="str", default="2026-10-16"),
                "min_date": UniversalPropContract(name="min_date", expected_type="str", default=""),
                "max_date": UniversalPropContract(name="max_date", expected_type="str", default=""),
            },
            default_props={"label": "Due Date", "value": "2026-10-16", "min_date": "2026-10-01", "max_date": "2027-10-01"},
            data_binding_shape="primitive",
            accessibility_role="form",
            example_queries=["Date picker for deadline", "Choose a start date", "Datumkiezer voor afspraak"],
        ))

        # 25. Time Picker
        self.register(UniversalComponentSchema(
            id="time_picker",
            title="Time Picker",
            category="forms",
            family=ComponentFamily.FORMS,
            semantic_description="Time selector supporting 24-hour and 12-hour AM/PM formats with minute step intervals.",
            supported_intents=["time_picker", "select_time"],
            supported_actions=[ActionMode.EDIT],
            supported_ui_actions=["select_time"],
            props={
                "label": UniversalPropContract(name="label", expected_type="str", required=True, default="Select Time"),
                "value": UniversalPropContract(name="value", expected_type="str", default="14:00"),
                "format": UniversalPropContract(name="format", expected_type="str", default="24h", allowed_values=["24h", "12h"]),
            },
            default_props={"label": "Meeting Time", "value": "14:00", "format": "24h"},
            data_binding_shape="primitive",
            accessibility_role="form",
            example_queries=["Time picker for 14:00", "Select meeting time", "Tijdkiezer voor het overleg"],
        ))

        # 26. Dropdown Select
        self.register(UniversalComponentSchema(
            id="dropdown_select",
            title="Dropdown Select",
            category="forms",
            family=ComponentFamily.FORMS,
            semantic_description="Single-selection dropdown menu with selectable option items and search filter.",
            supported_intents=["dropdown_select", "dropdown", "select"],
            supported_actions=[ActionMode.EDIT],
            supported_ui_actions=["select_option"],
            props={
                "label": UniversalPropContract(name="label", expected_type="str", required=True, default="Choose Option"),
                "options": UniversalPropContract(name="options", expected_type="list", required=True, default=[]),
                "selected_value": UniversalPropContract(name="selected_value", expected_type="str", default=""),
            },
            default_props={
                "label": "Deployment Environment",
                "options": [
                    {"label": "Production (EU-West)", "value": "prod-eu"},
                    {"label": "Staging (US-East)", "value": "staging-us"},
                    {"label": "Local Dev Sandbox", "value": "local-dev"},
                ],
                "selected_value": "prod-eu",
            },
            data_binding_shape="record",
            accessibility_role="form",
            example_queries=["Dropdown for environment", "Select an option from list", "Keuzemenu voor status"],
        ))

        # 27. Multi-Select
        self.register(UniversalComponentSchema(
            id="multi_select",
            title="Multi-Select Tag Input",
            category="forms",
            family=ComponentFamily.FORMS,
            semantic_description="Multiple item tag selection input allowing users to attach and detach tag badges.",
            supported_intents=["multi_select", "tags_input"],
            supported_actions=[ActionMode.EDIT],
            supported_ui_actions=["select_option"],
            props={
                "label": UniversalPropContract(name="label", expected_type="str", required=True, default="Select Tags"),
                "available_options": UniversalPropContract(name="available_options", expected_type="list", required=True, default=[]),
                "selected_values": UniversalPropContract(name="selected_values", expected_type="list", default=[]),
            },
            default_props={
                "label": "Assigned Roles",
                "available_options": ["Frontend", "Backend", "QA", "Design", "DevOps", "Product"],
                "selected_values": ["Frontend", "Design"],
            },
            data_binding_shape="list_records",
            accessibility_role="form",
            example_queries=["Multi-select for team roles", "Select multiple tags", "Meerdere opties selecteren"],
        ))

        # 28. Checkbox Group
        self.register(UniversalComponentSchema(
            id="checkbox_group",
            title="Checkbox Group",
            category="forms",
            family=ComponentFamily.FORMS,
            semantic_description="Group of related independent boolean checkboxes with label descriptions and master select-all.",
            supported_intents=["checkbox_group", "checkboxes"],
            supported_actions=[ActionMode.EDIT],
            supported_ui_actions=["toggle"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Permissions"),
                "options": UniversalPropContract(name="options", expected_type="list", required=True, default=[]),
            },
            default_props={
                "title": "Email Notification Preferences",
                "options": [
                    {"id": "opt_billing", "label": "Billing Invoices", "checked": True},
                    {"id": "opt_security", "label": "Security Alerts", "checked": True},
                    {"id": "opt_marketing", "label": "Product Announcements", "checked": False},
                ],
            },
            data_binding_shape="list_records",
            accessibility_role="form",
            example_queries=["Checkbox group for notifications", "Select notification options", "Vinkvakjes voor instellingen"],
        ))

        # 29. Radio Group
        self.register(UniversalComponentSchema(
            id="radio_group",
            title="Radio Group",
            category="forms",
            family=ComponentFamily.FORMS,
            semantic_description="Mutually exclusive single-choice radio button list with descriptions and orientation options.",
            supported_intents=["radio_group", "radio_buttons"],
            supported_actions=[ActionMode.EDIT],
            supported_ui_actions=["select_option"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Select Option"),
                "options": UniversalPropContract(name="options", expected_type="list", required=True, default=[]),
                "selected_id": UniversalPropContract(name="selected_id", expected_type="str", default=""),
            },
            default_props={
                "title": "Billing Cycle",
                "options": [
                    {"id": "cycle_monthly", "label": "Monthly Billing ($49/mo)", "description": "Billed each month, cancel anytime"},
                    {"id": "cycle_annual", "label": "Annual Billing ($39/mo)", "description": "Save 20% with yearly prepayment"},
                ],
                "selected_id": "cycle_annual",
            },
            data_binding_shape="record",
            accessibility_role="radiogroup",
            example_queries=["Radio buttons for billing cycle", "Choose subscription frequency", "Keuzerondjes voor betaalperiode"],
        ))

        # 30. Form Container
        self.register(UniversalComponentSchema(
            id="form_container",
            title="Form Container",
            category="forms",
            family=ComponentFamily.FORMS,
            semantic_description="Form wrapper containing multiple input fields, submit button, reset action, and validation summary.",
            supported_intents=["form_container", "form", "input_form"],
            supported_actions=[ActionMode.EDIT],
            supported_ui_actions=["submit", "reset"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", required=True, default="Submit Form"),
                "fields": UniversalPropContract(name="fields", expected_type="list", required=True, default=[]),
                "submit_label": UniversalPropContract(name="submit_label", expected_type="str", default="Save Changes"),
            },
            default_props={
                "title": "Create New Service Request",
                "fields": [
                    {"name": "subject", "label": "Subject", "type": "text", "value": ""},
                    {"name": "priority", "label": "Priority Level", "type": "select", "value": "medium"},
                    {"name": "notes", "label": "Details", "type": "textarea", "value": ""},
                ],
                "submit_label": "Submit Request",
            },
            data_binding_shape="list_records",
            accessibility_role="form",
            example_queries=["Create input form for support ticket", "Form container with submit button", "Formulier voor aanvraag"],
        ))

        # ═══════════════════════════════════════════════════════════════════
        # FAMILY D: PRODUCTIVITY (10 Components)
        # ═══════════════════════════════════════════════════════════════════

        # 31. Task List
        self.register(UniversalComponentSchema(
            id="task_list",
            title="Task List",
            category="productivity",
            family=ComponentFamily.PRODUCTIVITY,
            semantic_description="Actionable task list showing task items, due dates, assigned owners, priorities, and checkable completion.",
            supported_intents=["task_list", "tasks", "todo_list"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["toggle_item", "add_item"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Tasks for Today"),
                "items": UniversalPropContract(name="items", expected_type="list", required=True, default=[]),
            },
            default_props={
                "title": "Today's Priorities",
                "items": [
                    {"id": "t1", "title": "Review Q3 financial comparison", "completed": False, "priority": "high", "due": "14:00"},
                    {"id": "t2", "title": "Send weekly release update to team", "completed": True, "priority": "medium", "due": "11:30"},
                    {"id": "t3", "title": "Check server telemetry metrics", "completed": False, "priority": "low", "due": "17:00"},
                ],
            },
            data_binding_shape="list_records",
            accessibility_role="list",
            example_queries=["Show my tasks for today", "Display to-do list", "Laat mijn taken van vandaag zien"],
        ))

        # 32. Interactive Checklist
        self.register(UniversalComponentSchema(
            id="interactive_checklist",
            title="Interactive Checklist",
            category="productivity",
            family=ComponentFamily.PRODUCTIVITY,
            semantic_description="Checkable item checklist with live progress percentage counter and new item insertion.",
            supported_intents=["interactive_checklist", "checklist", "groceries_list"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["toggle_item", "add_item"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Checklist"),
                "items": UniversalPropContract(name="items", expected_type="list", required=True, default=[]),
            },
            default_props={
                "title": "Grocery Checklist",
                "items": [
                    {"id": "chk_1", "title": "Milk (Melk)", "completed": False},
                    {"id": "chk_2", "title": "Bread (Brood)", "completed": False},
                    {"id": "chk_3", "title": "Eggs (Eieren)", "completed": True},
                ],
            },
            data_binding_shape="list_records",
            accessibility_role="list",
            example_queries=["Maak een boodschappenlijst met melk, brood en eieren", "Create a checklist for deployment", "Boodschappenlijstje maken"],
        ))

        # 33. Calendar Month View
        self.register(UniversalComponentSchema(
            id="calendar_month_view",
            title="Calendar Month View",
            category="productivity",
            family=ComponentFamily.PRODUCTIVITY,
            semantic_description="Monthly calendar grid displaying days of the week, active day, and indicators for scheduled events.",
            supported_intents=["calendar_month_view", "calendar_month", "month_view"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["select_date"],
            props={
                "month": UniversalPropContract(name="month", expected_type="str", default="October 2026"),
                "active_day": UniversalPropContract(name="active_day", expected_type="int", default=15),
                "events_count": UniversalPropContract(name="events_count", expected_type="int", default=12),
            },
            default_props={"month": "October 2026", "active_day": 15, "events_count": 12},
            data_binding_shape="record",
            accessibility_role="region",
            example_queries=["Show month calendar view", "Display calendar for October", "Maandkalender tonen"],
        ))

        # 34. Calendar Day View
        self.register(UniversalComponentSchema(
            id="calendar_day_view",
            title="Calendar Day View",
            category="productivity",
            family=ComponentFamily.PRODUCTIVITY,
            semantic_description="Hourly daily schedule view showing scheduled agenda blocks, free intervals, and attendee indicators.",
            supported_intents=["calendar_day_view", "calendar_day", "day_view", "day_schedule", "daily_agenda", "calendar_preview"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["select_time"],
            props={
                "date": UniversalPropContract(name="date", expected_type="str", default="2026-10-16"),
                "day_label": UniversalPropContract(name="day_label", expected_type="str", default="Friday, October 16"),
                "slots": UniversalPropContract(name="slots", expected_type="list", required=True, default=[]),
            },
            default_props={
                "date": "2026-10-16",
                "day_label": "Friday, October 16",
                "slots": [
                    {"time": "09:00", "title": "Engineering Standup", "duration": "30m"},
                    {"time": "11:00", "title": "Client Review with Lisa", "duration": "45m"},
                    {"time": "14:00", "title": "Product Architecture Sync", "duration": "60m"},
                ],
            },
            data_binding_shape="list_records",
            accessibility_role="region",
            example_queries=["Show my calendar for tomorrow", "Display day agenda for Friday", "Laat mijn afspraken voor morgen zien"],
        ))

        # 35. Calendar Event Card
        self.register(UniversalComponentSchema(
            id="calendar_event_card",
            title="Calendar Event Card",
            category="productivity",
            family=ComponentFamily.PRODUCTIVITY,
            semantic_description="Detailed card previewing an upcoming meeting or appointment with date, start time, attendees, and location.",
            supported_intents=["calendar_event_card", "calendar_event", "event", "meeting", "appointment"],
            supported_actions=[ActionMode.PREVIEW, ActionMode.EDIT],
            supported_ui_actions=["confirm"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", required=True, default="Meeting"),
                "date": UniversalPropContract(name="date", expected_type="str", default="2026-10-16"),
                "time": UniversalPropContract(name="time", expected_type="str", default="14:00"),
                "person": UniversalPropContract(name="person", expected_type="str", default=""),
                "attendees": UniversalPropContract(name="attendees", expected_type="list", default=[]),
                "location": UniversalPropContract(name="location", expected_type="str", default="Conference Room A"),
            },
            default_props={"title": "Team Strategy Meeting", "date": "2026-10-16", "time": "14:00", "person": "Sarah", "attendees": ["Sarah", "David"], "location": "Room 4B"},
            data_binding_shape="record",
            accessibility_role="article",
            example_queries=["Schedule meeting with Sarah at 14:00 on Friday", "Plan afspraak met Lisa morgen om 10:00", "Réunion avec Jean à 14h00"],
        ))

        # 36. Reminder Card
        self.register(UniversalComponentSchema(
            id="reminder_card",
            title="Reminder Card",
            category="productivity",
            family=ComponentFamily.PRODUCTIVITY,
            semantic_description="Notification reminder showing relative offset trigger (e.g. 15 minutes before), target event, and snooze option.",
            supported_intents=["reminder_card", "reminder"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["snooze", "dismiss"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", required=True, default="Reminder"),
                "offset": UniversalPropContract(name="offset", expected_type="str", default="-PT15M"),
                "parent_event": UniversalPropContract(name="parent_event", expected_type="str", default=""),
                "time": UniversalPropContract(name="time", expected_type="str", default=""),
                "date": UniversalPropContract(name="date", expected_type="str", default=""),
            },
            default_props={"title": "Meeting Reminder", "offset": "-PT15M", "parent_event": "Strategy Session", "time": "13:45", "date": "2026-10-16"},
            data_binding_shape="record",
            accessibility_role="status",
            example_queries=["Remind me 15 minutes before the meeting", "Stel herinnering in voor morgenochtend", "Rappelle-moi 30 minutes avant"],
        ))

        # 37. Kanban Board
        self.register(UniversalComponentSchema(
            id="kanban_board",
            title="Kanban Board",
            category="productivity",
            family=ComponentFamily.PRODUCTIVITY,
            semantic_description="Agile Kanban board with multiple workflow columns (Backlog, In Progress, Done) containing movable cards.",
            supported_intents=["kanban_board", "kanban", "scrum_board", "board"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["move_card"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Project Sprint Board"),
                "columns": UniversalPropContract(name="columns", expected_type="list", required=True, default=[]),
            },
            default_props={
                "title": "Sprint 42",
                "columns": [
                    {"id": "c_todo", "title": "To Do", "cards": [{"id": "k1", "title": "Write unit tests", "tag": "Dev"}, {"id": "k2", "title": "Design dark theme", "tag": "UI"}]},
                    {"id": "c_progress", "title": "In Progress", "cards": [{"id": "k3", "title": "Integrate universal grounder", "tag": "Core"}]},
                    {"id": "c_done", "title": "Done", "cards": [{"id": "k4", "title": "Architecture freeze report", "tag": "Docs"}]},
                ],
            },
            data_binding_shape="list_records",
            accessibility_role="region",
            example_queries=["Show agile kanban board", "Display project task columns", "Kanban bord van het project tonen"],
        ))

        # 38. Notes Editor
        self.register(UniversalComponentSchema(
            id="notes_editor",
            title="Notes Editor",
            category="productivity",
            family=ComponentFamily.PRODUCTIVITY,
            semantic_description="Interactive rich scratchpad editor for draft notes with word count, auto-save status, and clear action.",
            supported_intents=["notes_editor", "notes", "scratchpad", "memo"],
            supported_actions=[ActionMode.EDIT],
            supported_ui_actions=["save"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Scratchpad"),
                "body": UniversalPropContract(name="body", expected_type="str", default=""),
            },
            default_props={"title": "Meeting Brainstorming", "body": "- Idea 1: Add dark mode toggle\n- Idea 2: Speed up embedding cache\n- Idea 3: Support 60 component schemas"},
            data_binding_shape="primitive",
            accessibility_role="region",
            example_queries=["Open notes editor", "Create a memo for meeting notes", "Kladblok voor aantekeningen"],
        ))

        # 39. Search Results
        self.register(UniversalComponentSchema(
            id="search_results",
            title="Search Results",
            category="productivity",
            family=ComponentFamily.PRODUCTIVITY,
            semantic_description="Structured search result listings displaying query string, matched item cards, relevance snippets, and URL links.",
            supported_intents=["search_results", "search", "query_results"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["interact"],
            props={
                "query": UniversalPropContract(name="query", expected_type="str", required=True, default=""),
                "total_results": UniversalPropContract(name="total_results", expected_type="int", default=0),
                "results": UniversalPropContract(name="results", expected_type="list", required=True, default=[]),
            },
            default_props={
                "query": "Generative UI Architecture",
                "total_results": 3,
                "results": [
                    {"id": "res_1", "title": "ACRE Phase 7 Final Validation", "snippet": "Certified 100% blind benchmark accuracy across 180 items.", "url": "#"},
                    {"id": "res_2", "title": "Zero-Parser Schema Grounding", "snippet": "Eliminating regex parsers through declarative contracts.", "url": "#"},
                    {"id": "res_3", "title": "Matryoshka 256d Embeddings", "snippet": "Optimal balance of retrieval quality and low memory footprint.", "url": "#"},
                ],
            },
            data_binding_shape="list_records",
            accessibility_role="list",
            example_queries=["Search results for 'generative UI'", "Show search outcome", "Zoekresultaten voor documentatie"],
        ))

        # 40. Filter Bar
        self.register(UniversalComponentSchema(
            id="filter_bar",
            title="Filter Bar",
            category="productivity",
            family=ComponentFamily.PRODUCTIVITY,
            semantic_description="Multi-facet filter bar featuring search input, categorical filter chips, active count, and reset button.",
            supported_intents=["filter_bar", "filter", "facets"],
            supported_actions=[ActionMode.EDIT],
            supported_ui_actions=["reset"],
            props={
                "categories": UniversalPropContract(name="categories", expected_type="list", required=True, default=[]),
                "active_category": UniversalPropContract(name="active_category", expected_type="str", default="All"),
                "search_query": UniversalPropContract(name="search_query", expected_type="str", default=""),
            },
            default_props={
                "categories": ["All", "Pending", "In Progress", "Completed", "Archived"],
                "active_category": "All",
                "search_query": "",
            },
            data_binding_shape="record",
            accessibility_role="region",
            example_queries=["Add filter bar with category pills", "Filter options for status", "Filterbalk voor lijst"],
        ))

        # ═══════════════════════════════════════════════════════════════════
        # FAMILY E: COMMERCE & FINANCE (8 Components)
        # ═══════════════════════════════════════════════════════════════════

        # 41. Product Card
        self.register(UniversalComponentSchema(
            id="product_card",
            title="Product Card",
            category="commerce",
            family=ComponentFamily.COMMERCE,
            semantic_description="E-commerce product presentation card with image thumbnail, title, price, star rating, and add-to-cart button.",
            supported_intents=["product_card", "product", "item_card"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["add_to_cart"],
            props={
                "name": UniversalPropContract(name="name", expected_type="str", required=True, default="Product Name"),
                "price": UniversalPropContract(name="price", expected_type="str", required=True, default="€ 99.00"),
                "rating": UniversalPropContract(name="rating", expected_type="float", default=4.8),
                "in_stock": UniversalPropContract(name="in_stock", expected_type="bool", default=True),
                "image_url": UniversalPropContract(name="image_url", expected_type="str", default=""),
            },
            default_props={"name": "Wireless Noise-Cancelling Headphones", "price": "€ 249.00", "rating": 4.9, "in_stock": True, "image_url": ""},
            data_binding_shape="record",
            accessibility_role="article",
            example_queries=["Show product card for wireless headphones", "Display item details with price", "Productkaart voor koptelefoon"],
        ))

        # 42. Product Comparison
        self.register(UniversalComponentSchema(
            id="product_comparison",
            title="Product Comparison",
            category="commerce",
            family=ComponentFamily.COMMERCE,
            semantic_description="Side-by-side feature and price comparison matrix contrasting multiple products or service plans.",
            supported_intents=["product_comparison", "compare_products"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["select_option"],
            props={
                "products": UniversalPropContract(name="products", expected_type="list", required=True, default=[]),
                "features": UniversalPropContract(name="features", expected_type="list", required=True, default=[]),
            },
            default_props={
                "products": [
                    {"id": "p1", "name": "Standard Edition", "price": "€ 29/mo"},
                    {"id": "p2", "name": "Pro Edition", "price": "€ 79/mo"},
                ],
                "features": [
                    {"name": "API Access", "p1": "10,000 req/mo", "p2": "Unlimited"},
                    {"name": "Support Level", "p1": "Community", "p2": "24/7 Dedicated"},
                    {"name": "Custom Schemas", "p1": "Up to 10", "p2": "Unlimited (60+)"},
                ],
            },
            data_binding_shape="list_records",
            accessibility_role="table",
            example_queries=["Compare standard and pro editions", "Product feature comparison", "Vergelijk twee modellen"],
        ))

        # 43. Shopping Cart
        self.register(UniversalComponentSchema(
            id="shopping_cart",
            title="Shopping Cart",
            category="commerce",
            family=ComponentFamily.COMMERCE,
            semantic_description="Interactive checkout shopping cart with line items, quantity steppers, subtotal, tax calculation, and checkout action.",
            supported_intents=["shopping_cart", "cart"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["edit_quantity", "checkout"],
            props={
                "items": UniversalPropContract(name="items", expected_type="list", required=True, default=[]),
                "subtotal": UniversalPropContract(name="subtotal", expected_type="str", default="€ 0.00"),
                "tax": UniversalPropContract(name="tax", expected_type="str", default="€ 0.00"),
                "total": UniversalPropContract(name="total", expected_type="str", default="€ 0.00"),
            },
            default_props={
                "items": [
                    {"id": "ci_1", "name": "Matryoshka Vector License", "price": "€ 150.00", "quantity": 1},
                    {"id": "ci_2", "name": "Dedicated Edge Appliance", "price": "€ 890.00", "quantity": 2},
                ],
                "subtotal": "€ 1,930.00",
                "tax": "€ 405.30",
                "total": "€ 2,335.30",
            },
            data_binding_shape="list_records",
            accessibility_role="region",
            example_queries=["Show my shopping cart", "Display cart items with total", "Winkelmandje bekijken"],
        ))

        # 44. Transaction List
        self.register(UniversalComponentSchema(
            id="transaction_list",
            title="Transaction List",
            category="finance",
            family=ComponentFamily.COMMERCE,
            semantic_description="Financial transaction ledger displaying dates, descriptions, merchant categories, amounts, and settlement status.",
            supported_intents=["transaction_list", "transactions", "bank_transactions"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=[],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Recent Transactions"),
                "transactions": UniversalPropContract(name="transactions", expected_type="list", required=True, default=[]),
            },
            default_props={
                "title": "Account Activity",
                "transactions": [
                    {"date": "2026-10-14", "merchant": "AWS Cloud Services", "amount": "-€ 420.50", "category": "Infrastructure", "status": "settled"},
                    {"date": "2026-10-12", "merchant": "Client Retainer Payment", "amount": "+€ 4,500.00", "category": "Income", "status": "settled"},
                    {"date": "2026-10-10", "merchant": "Office Equipment B.V.", "amount": "-€ 189.90", "category": "Supplies", "status": "settled"},
                ],
            },
            data_binding_shape="list_records",
            accessibility_role="table",
            example_queries=["Show my recent transactions", "Bank transaction history", "Transactieoverzicht tonen"],
        ))

        # 45. Expense Breakdown
        self.register(UniversalComponentSchema(
            id="expense_breakdown",
            title="Expense Breakdown",
            category="finance",
            family=ComponentFamily.COMMERCE,
            semantic_description="Comprehensive departmental expenditure breakdown with category subtotals and proportional percentage bars.",
            supported_intents=["expense_breakdown", "expenses", "expense_split"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=[],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Monthly Expense Breakdown"),
                "total_expense": UniversalPropContract(name="total_expense", expected_type="str", default="€ 14,850"),
                "categories": UniversalPropContract(name="categories", expected_type="list", required=True, default=[]),
            },
            default_props={
                "title": "October Operational Expenses",
                "total_expense": "€ 14,850",
                "categories": [
                    {"name": "Cloud Infrastructure", "amount": "€ 6,200", "percentage": 41.7},
                    {"name": "Team Payroll", "amount": "€ 5,500", "percentage": 37.0},
                    {"name": "Software Licenses", "amount": "€ 2,150", "percentage": 14.5},
                    {"name": "Office & Travel", "amount": "€ 1,000", "percentage": 6.8},
                ],
            },
            data_binding_shape="list_records",
            accessibility_role="region",
            example_queries=["Display a breakdown of my monthly expenses", "Expense breakdown by category", "Kostenverdeling van deze maand"],
        ))

        # 46. Budget Tracker
        self.register(UniversalComponentSchema(
            id="budget_tracker",
            title="Budget Tracker",
            category="finance",
            family=ComponentFamily.COMMERCE,
            semantic_description="Monthly budget monitor showing allocated allowance, actual spend to date, remaining buffer, and variance gauge.",
            supported_intents=["budget_tracker", "budget", "track_budget"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=[],
            props={
                "budget_name": UniversalPropContract(name="budget_name", expected_type="str", default="Q4 R&D Budget"),
                "allocated": UniversalPropContract(name="allocated", expected_type="float", default=50000.0),
                "spent": UniversalPropContract(name="spent", expected_type="float", default=34200.0),
                "currency": UniversalPropContract(name="currency", expected_type="str", default="EUR"),
            },
            default_props={"budget_name": "Cloud Research Budget", "allocated": 50000.0, "spent": 34200.0, "currency": "EUR"},
            data_binding_shape="record",
            accessibility_role="region",
            example_queries=["Show budget tracker for R&D", "Display remaining budget allowance", "Budgetbeheer van het kwartaal"],
        ))

        # 47. Invoice Preview
        self.register(UniversalComponentSchema(
            id="invoice_preview",
            title="Invoice Preview",
            category="finance",
            family=ComponentFamily.COMMERCE,
            semantic_description="Formal billing invoice preview with invoice number, client details, line item descriptions, VAT, and balance due.",
            supported_intents=["invoice_preview", "invoice", "bill_preview"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["download"],
            props={
                "invoice_number": UniversalPropContract(name="invoice_number", expected_type="str", required=True, default="INV-2026-0042"),
                "client_name": UniversalPropContract(name="client_name", expected_type="str", required=True, default="Enterprise Corp"),
                "due_date": UniversalPropContract(name="due_date", expected_type="str", default="2026-11-15"),
                "items": UniversalPropContract(name="items", expected_type="list", required=True, default=[]),
                "total": UniversalPropContract(name="total", expected_type="str", default="€ 4,235.00"),
            },
            default_props={
                "invoice_number": "INV-2026-0881",
                "client_name": "Nordic Solutions Ltd",
                "due_date": "2026-11-30",
                "items": [
                    {"description": "ACRE Architecture Consulting", "hours": 40, "rate": "€ 95.00", "amount": "€ 3,800.00"},
                    {"description": "Local Telemetry Certification", "hours": 10, "rate": "€ 95.00", "amount": "€ 950.00"},
                ],
                "total": "€ 5,747.50 (incl. 21% VAT)",
            },
            data_binding_shape="record",
            accessibility_role="article",
            example_queries=["Show invoice preview for Nordic Solutions", "Display billing invoice", "Factuurvoorbeeld tonen"],
        ))

        # 48. Pricing Comparison
        self.register(UniversalComponentSchema(
            id="pricing_comparison",
            title="Pricing Tier Comparison",
            category="commerce",
            family=ComponentFamily.COMMERCE,
            semantic_description="Tiered subscription pricing grid (Free, Starter, Pro, Enterprise) displaying feature checks and upgrade CTAs.",
            supported_intents=["pricing_comparison", "pricing", "pricing_plans", "subscription_plans"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["select_plan"],
            props={
                "tiers": UniversalPropContract(name="tiers", expected_type="list", required=True, default=[]),
                "billing_interval": UniversalPropContract(name="billing_interval", expected_type="str", default="monthly"),
            },
            default_props={
                "billing_interval": "monthly",
                "tiers": [
                    {"name": "Developer", "price": "Free", "features": ["Local CPU inference", "10 components", "Community support"], "is_featured": False},
                    {"name": "Team", "price": "€ 49/mo", "features": ["GPU acceleration", "50+ components", "Standard email support"], "is_featured": True},
                    {"name": "Enterprise", "price": "Custom", "features": ["Air-gapped deployment", "Unlimited custom schemas", "24/7 SLA"], "is_featured": False},
                ],
            },
            data_binding_shape="list_records",
            accessibility_role="region",
            example_queries=["Show pricing tiers", "Compare subscription plans", "Tarieven en abonnementen vergelijken"],
        ))

        # ═══════════════════════════════════════════════════════════════════
        # FAMILY F: WORKFLOW & UTILITY (12 Components)
        # ═══════════════════════════════════════════════════════════════════

        # 49. Confirmation Dialog
        self.register(UniversalComponentSchema(
            id="confirmation_dialog",
            title="Confirmation Dialog",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Modal or inline confirmation prompt safeguarding destructive operations with confirm and cancel buttons.",
            supported_intents=["confirmation_dialog", "confirm", "confirmation"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["confirm", "cancel"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", required=True, default="Confirm Action"),
                "message": UniversalPropContract(name="message", expected_type="str", required=True, default="Are you sure you want to proceed?"),
                "confirm_label": UniversalPropContract(name="confirm_label", expected_type="str", default="Confirm"),
                "cancel_label": UniversalPropContract(name="cancel_label", expected_type="str", default="Cancel"),
                "is_danger": UniversalPropContract(name="is_danger", expected_type="bool", default=False),
            },
            default_props={"title": "Delete Deployment Record", "message": "This action cannot be undone. Are you sure you wish to delete this cluster?", "confirm_label": "Delete", "cancel_label": "Cancel", "is_danger": True},
            data_binding_shape="record",
            accessibility_role="dialog",
            example_queries=["Show confirmation dialog before deletion", "Confirm action prompt", "Bevestigingsvenster voor verwijderen"],
        ))

        # 50. Action Menu
        self.register(UniversalComponentSchema(
            id="action_menu",
            title="Action Menu",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Contextual action menu exposing quick actions, keyboard shortcuts, and categorized command buttons.",
            supported_intents=["action_menu", "commands"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["dispatch_command"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Actions"),
                "actions": UniversalPropContract(name="actions", expected_type="list", required=True, default=[]),
            },
            default_props={
                "title": "Quick Commands",
                "actions": [
                    {"id": "cmd_export", "label": "Export SceneGraph JSON", "shortcut": "⌘E"},
                    {"id": "cmd_validate", "label": "Validate DAG Acyclicity", "shortcut": "⌘V"},
                    {"id": "cmd_reset", "label": "Reset Context Cache", "shortcut": "⌘R"},
                ],
            },
            data_binding_shape="list_records",
            accessibility_role="menu",
            example_queries=["Show contextual action menu", "Action menu with shortcuts", "Actiemenu voor snelle opdrachten"],
        ))

        # 51. Notification Center
        self.register(UniversalComponentSchema(
            id="notification_center",
            title="Notification Center",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Notification feed displaying recent alerts, unread counts, timestamps, and mark-all-read action.",
            supported_intents=["notification_center", "notifications"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["mark_read"],
            props={
                "notifications": UniversalPropContract(name="notifications", expected_type="list", required=True, default=[]),
                "unread_count": UniversalPropContract(name="unread_count", expected_type="int", default=0),
            },
            default_props={
                "unread_count": 2,
                "notifications": [
                    {"id": "n1", "title": "Model Checkpoint Saved", "time": "5m ago", "unread": True},
                    {"id": "n2", "title": "P95 Latency Threshold Normal", "time": "20m ago", "unread": True},
                    {"id": "n3", "title": "Benchmark Hash Verified", "time": "1h ago", "unread": False},
                ],
            },
            data_binding_shape="list_records",
            accessibility_role="status",
            example_queries=["Show notification center", "Display recent alerts and notifications", "Meldingencentrum openen"],
        ))

        # 52. File List
        self.register(UniversalComponentSchema(
            id="file_list",
            title="File List",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Document attachment listing showing file icons, filenames, byte sizes, upload timestamps, and download actions.",
            supported_intents=["file_list", "files", "attachments"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["download"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Project Files"),
                "files": UniversalPropContract(name="files", expected_type="list", required=True, default=[]),
            },
            default_props={
                "title": "Uploaded Documents",
                "files": [
                    {"name": "acre_v7_architecture_freeze.pdf", "size": "1.4 MB", "type": "pdf", "date": "2026-10-15"},
                    {"name": "benchmark_telemetry.csv", "size": "420 KB", "type": "csv", "date": "2026-10-15"},
                    {"name": "component_contracts.json", "size": "85 KB", "type": "json", "date": "2026-10-14"},
                ],
            },
            data_binding_shape="list_records",
            accessibility_role="list",
            example_queries=["Show file list for project", "Display attached documents", "Bestandenlijst tonen"],
        ))

        # 53. File Upload
        self.register(UniversalComponentSchema(
            id="file_upload",
            title="File Upload Zone",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Drag-and-drop file upload zone with allowed file extension tags, max file size, and upload progress bar.",
            supported_intents=["file_upload", "upload"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["upload"],
            props={
                "label": UniversalPropContract(name="label", expected_type="str", default="Upload Datasets or Documents"),
                "allowed_extensions": UniversalPropContract(name="allowed_extensions", expected_type="list", default=[".json", ".csv", ".pdf"]),
                "max_size_mb": UniversalPropContract(name="max_size_mb", expected_type="int", default=25),
            },
            default_props={"label": "Drag and drop benchmark datasets here", "allowed_extensions": [".json", ".csv", ".txt"], "max_size_mb": 50},
            data_binding_shape="record",
            accessibility_role="region",
            example_queries=["Add file upload zone", "File uploader for CSV data", "Bestandsupload toevoegen"],
        ))

        # 54. Activity Feed
        self.register(UniversalComponentSchema(
            id="activity_feed",
            title="Activity Feed",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Real-time audit log of team and system events showing actor avatar, action verb, target entity, and timestamp.",
            supported_intents=["activity_feed", "activity", "audit_log"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=[],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Recent Activity"),
                "activities": UniversalPropContract(name="activities", expected_type="list", required=True, default=[]),
            },
            default_props={
                "title": "System Audit Trail",
                "activities": [
                    {"actor": "Bernd", "action": "certified", "target": "Phase 7 Final Validation", "time": "10 minutes ago"},
                    {"actor": "ACRE Engine", "action": "passed", "target": "38/38 Regression Tests", "time": "25 minutes ago"},
                    {"actor": "Pipeline V6", "action": "benchmarked", "target": "180 Blind Benchmark Cases", "time": "1 hour ago"},
                ],
            },
            data_binding_shape="list_records",
            accessibility_role="feed",
            example_queries=["Show team activity feed", "Display audit trail of events", "Activiteitenoverzicht bekijken"],
        ))

        # 55. Status Monitor
        self.register(UniversalComponentSchema(
            id="status_monitor",
            title="Status Monitor",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="System operational health monitor displaying component statuses (Operational, Degraded, Down) and uptime percentage.",
            supported_intents=["status_monitor", "status", "health_check", "system_health", "uptime", "system_monitor"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=[],
            props={
                "overall_status": UniversalPropContract(name="overall_status", expected_type="str", default="operational", allowed_values=["operational", "degraded", "outage"]),
                "uptime": UniversalPropContract(name="uptime", expected_type="str", default="99.98%"),
                "services": UniversalPropContract(name="services", expected_type="list", required=True, default=[]),
            },
            default_props={
                "overall_status": "operational",
                "uptime": "99.99%",
                "services": [
                    {"name": "Neural Embedding Router", "status": "operational", "latency": "8.3 ms"},
                    {"name": "Canonical Graph Grounder", "status": "operational", "latency": "0.3 ms"},
                    {"name": "SceneGraph DAG Validator", "status": "operational", "latency": "0.1 ms"},
                ],
            },
            data_binding_shape="list_records",
            accessibility_role="status",
            example_queries=["Show system health monitor", "Display service uptime status", "Systeemstatus controleren"],
        ))

        # 56. Wizard / Multi-Step Form
        self.register(UniversalComponentSchema(
            id="wizard_form",
            title="Wizard Multi-Step Form",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Interactive configuration form wizard guiding users through sequential setup form panels with next, back, and finish actions.",
            supported_intents=["wizard_form", "wizard", "setup_wizard", "onboarding_wizard"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["step_forward", "step_back", "finish"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Setup Wizard"),
                "current_step": UniversalPropContract(name="current_step", expected_type="int", default=1),
                "total_steps": UniversalPropContract(name="total_steps", expected_type="int", default=3),
                "step_title": UniversalPropContract(name="step_title", expected_type="str", default="Step 1: Account Information"),
            },
            default_props={"title": "Client Onboarding Wizard", "current_step": 1, "total_steps": 3, "step_title": "Step 1: General Organization Details"},
            data_binding_shape="record",
            accessibility_role="form",
            example_queries=["Create setup wizard", "Multi-step onboarding form", "Stapsgewijs configuratieformulier"],
        ))

        # 57. Document Preview
        self.register(UniversalComponentSchema(
            id="document_preview",
            title="Document Preview",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="In-app document inspection viewer displaying document title, page counter, zoom controls, and export actions.",
            supported_intents=["document_preview", "document", "doc_preview", "pdf_viewer"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["zoom", "download"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", required=True, default="Document"),
                "pages": UniversalPropContract(name="pages", expected_type="int", default=1),
                "author": UniversalPropContract(name="author", expected_type="str", default=""),
                "snippet": UniversalPropContract(name="snippet", expected_type="str", default=""),
            },
            default_props={"title": "ACRE Architectural Freeze Agreement", "pages": 14, "author": "Google Deepmind Team", "snippet": "Formal baseline certification of the ACRE Generative UI architecture."},
            data_binding_shape="record",
            accessibility_role="region",
            example_queries=["Show document preview for report", "Preview the signed agreement", "Documentvoorbeeld bekijken"],
        ))

        # 58. Profile Card
        self.register(UniversalComponentSchema(
            id="profile_card",
            title="User Profile Card",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Personal user identity card displaying avatar, full name, role title, email, location, and status chip.",
            supported_intents=["profile_card", "profile", "user_card"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["contact"],
            props={
                "name": UniversalPropContract(name="name", expected_type="str", required=True, default="User Name"),
                "role": UniversalPropContract(name="role", expected_type="str", default="Staff Software Engineer"),
                "email": UniversalPropContract(name="email", expected_type="str", default="user@example.com"),
                "status": UniversalPropContract(name="status", expected_type="str", default="Available"),
            },
            default_props={"name": "Sarah Connor", "role": "Principal AI Architect", "email": "s.connor@example.com", "status": "Available"},
            data_binding_shape="record",
            accessibility_role="region",
            example_queries=["Show user profile card for Sarah", "Display my profile details", "Profielkaart van medewerker tonen"],
        ))

        # 59. Contact List
        self.register(UniversalComponentSchema(
            id="contact_list",
            title="Contact Directory List",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Directory listing of team contacts with avatars, phone numbers, department tags, and quick-action buttons.",
            supported_intents=["contact_list", "contacts", "directory"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["contact"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Team Contacts"),
                "contacts": UniversalPropContract(name="contacts", expected_type="list", required=True, default=[]),
            },
            default_props={
                "title": "Core Engineering Team",
                "contacts": [
                    {"name": "David Miller", "role": "Full-Stack Engineer", "email": "david@example.com", "dept": "Frontend"},
                    {"name": "Elena Rostova", "role": "Systems Lead", "email": "elena@example.com", "dept": "Platform"},
                    {"name": "Carlos Gomez", "role": "Research Scientist", "email": "carlos@example.com", "dept": "Semantics"},
                ],
            },
            data_binding_shape="list_records",
            accessibility_role="list",
            example_queries=["Show contact list of engineers", "Team directory with phone and email", "Contactenlijst van het team"],
        ))

        # 60. Schedule / Agenda Overview
        self.register(UniversalComponentSchema(
            id="schedule_agenda_overview",
            title="Schedule & Agenda Overview",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Comprehensive high-level composite schedule combining meetings, pending tasks, and time-block allocations.",
            supported_intents=["schedule_agenda_overview", "schedule", "agenda_overview", "daily_schedule"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=[],
            props={
                "date": UniversalPropContract(name="date", expected_type="str", default="Today"),
                "meetings_count": UniversalPropContract(name="meetings_count", expected_type="int", default=3),
                "tasks_count": UniversalPropContract(name="tasks_count", expected_type="int", default=5),
                "focus_hours": UniversalPropContract(name="focus_hours", expected_type="float", default=3.5),
            },
            default_props={"date": "Friday, October 16", "meetings_count": 3, "tasks_count": 5, "focus_hours": 4.0},
            data_binding_shape="record",
            accessibility_role="region",
            example_queries=["Show my complete agenda overview", "Daily schedule summary", "Overzicht van mijn dagplanning"],
        ))


# Singleton default registry
UNIVERSAL_COMPONENT_REGISTRY = UniversalComponentRegistry()
