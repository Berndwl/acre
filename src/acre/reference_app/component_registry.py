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

        # ═══════════════════════════════════════════════════════════════════
        # FAMILY D (EXTENDED): TIME & PLANNING (Components 61 - 66)
        # ═══════════════════════════════════════════════════════════════════

        # 61. Countdown Timer
        self.register(UniversalComponentSchema(
            id="countdown_timer",
            title="Countdown Timer",
            category="productivity",
            family=ComponentFamily.PRODUCTIVITY,
            semantic_description="Precision countdown timer with target timestamp calculation, sound alerts, pause/resume, and reset controls.",
            supported_intents=["countdown_timer", "timer", "countdown", "timer_card", "pomodoro_timer"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["start_timer", "pause_timer", "reset_timer", "adjust_duration"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Countdown Timer"),
                "total_seconds": UniversalPropContract(name="total_seconds", expected_type="int", default=900),
                "duration_minutes": UniversalPropContract(name="duration_minutes", expected_type="int", default=15),
                "remaining_seconds": UniversalPropContract(name="remaining_seconds", expected_type="int", default=900),
                "is_running": UniversalPropContract(name="is_running", expected_type="bool", default=False),
                "sound_alert": UniversalPropContract(name="sound_alert", expected_type="bool", default=True),
            },
            default_props={"title": "15-Minute Focus Timer", "total_seconds": 900, "duration_minutes": 15, "remaining_seconds": 900, "is_running": False, "sound_alert": True},
            data_binding_shape="record",
            accessibility_role="status",
            example_queries=["Set a 15-minute timer", "Create a 35-minute oven countdown", "Meeting countdown 50 minutes"],
        ))

        # 62. Stopwatch
        self.register(UniversalComponentSchema(
            id="stopwatch",
            title="Digital Stopwatch",
            category="productivity",
            family=ComponentFamily.PRODUCTIVITY,
            semantic_description="Monotonic high-precision stopwatch with elapsed millisecond tracking, start/pause, and lap recording.",
            supported_intents=["stopwatch", "stopwatch_timer", "lap_timer", "chronometer"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["start_stopwatch", "pause_stopwatch", "record_lap", "reset_stopwatch"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Stopwatch"),
                "elapsed_ms": UniversalPropContract(name="elapsed_ms", expected_type="int", default=0),
                "is_running": UniversalPropContract(name="is_running", expected_type="bool", default=False),
                "laps": UniversalPropContract(name="laps", expected_type="list", default=[]),
            },
            default_props={"title": "Benchmarking Stopwatch", "elapsed_ms": 0, "is_running": False, "laps": []},
            data_binding_shape="record",
            accessibility_role="status",
            example_queries=["Start a stopwatch", "Precision lap timer", "Digital chronometer"],
        ))

        # 63. Pomodoro Timer
        self.register(UniversalComponentSchema(
            id="pomodoro_timer",
            title="Pomodoro Productivity Clock",
            category="productivity",
            family=ComponentFamily.PRODUCTIVITY,
            semantic_description="Structured interval timer alternating between focused work blocks, short rests, and long breaks with session tallies.",
            supported_intents=["pomodoro_timer", "pomodoro", "focus_clock", "productivity_timer"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["start_phase", "skip_phase", "reset_session"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Pomodoro Focus"),
                "work_minutes": UniversalPropContract(name="work_minutes", expected_type="int", default=25),
                "break_minutes": UniversalPropContract(name="break_minutes", expected_type="int", default=5),
                "long_break_minutes": UniversalPropContract(name="long_break_minutes", expected_type="int", default=15),
                "session_count": UniversalPropContract(name="session_count", expected_type="int", default=1),
                "current_phase": UniversalPropContract(name="current_phase", expected_type="str", default="work", allowed_values=["work", "short_break", "long_break"]),
            },
            default_props={"title": "Sprint Focus Clock", "work_minutes": 25, "break_minutes": 5, "long_break_minutes": 15, "session_count": 2, "current_phase": "work"},
            data_binding_shape="record",
            accessibility_role="status",
            example_queries=["Start a pomodoro timer", "25 minute work interval with 5 min break", "Focus productivity clock"],
        ))

        # 64. Timezone Multi-Clock
        self.register(UniversalComponentSchema(
            id="timezone_clock",
            title="World Timezone Multi-Clock",
            category="productivity",
            family=ComponentFamily.PRODUCTIVITY,
            semantic_description="Multi-city international clock display calculating wall-clock times, active working hours, and UTC offsets.",
            supported_intents=["timezone_clock", "world_clock", "timezones", "international_time"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["add_timezone", "remove_timezone"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Global Team Timezones"),
                "clocks": UniversalPropContract(name="clocks", expected_type="list", default=[]),
            },
            default_props={
                "title": "Global Engineering Hubs",
                "clocks": [
                    {"city": "Amsterdam", "timezone": "Europe/Amsterdam", "time": "17:30", "utc_offset": "+02:00", "is_primary": True},
                    {"city": "San Francisco", "timezone": "America/Los_Angeles", "time": "08:30", "utc_offset": "-07:00", "is_primary": False},
                    {"city": "Tokyo", "timezone": "Asia/Tokyo", "time": "00:30", "utc_offset": "+09:00", "is_primary": False},
                    {"city": "London", "timezone": "Europe/London", "time": "16:30", "utc_offset": "+01:00", "is_primary": False},
                ]
            },
            data_binding_shape="list_records",
            accessibility_role="region",
            example_queries=["Show world clock for team", "Compare time in Amsterdam, London and Tokyo", "Timezone clock"],
        ))

        # 65. Date Range Picker
        self.register(UniversalComponentSchema(
            id="date_range_picker",
            title="Date Range Filter",
            category="productivity",
            family=ComponentFamily.PRODUCTIVITY,
            semantic_description="Interactive dual calendar date-range selector with quick presets (Today, Last 7 Days, Month to Date) for filtering dashboards.",
            supported_intents=["date_range_picker", "date_range", "date_filter", "time_window"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["select_range", "apply_preset"],
            props={
                "start_date": UniversalPropContract(name="start_date", expected_type="str", default="2026-10-01"),
                "end_date": UniversalPropContract(name="end_date", expected_type="str", default="2026-10-17"),
                "selected_preset": UniversalPropContract(name="selected_preset", expected_type="str", default="Month to Date"),
                "presets": UniversalPropContract(name="presets", expected_type="list", default=["Today", "Last 7 Days", "Last 30 Days", "Month to Date", "Year to Date"]),
            },
            default_props={"start_date": "2026-10-01", "end_date": "2026-10-17", "selected_preset": "Month to Date", "presets": ["Today", "Last 7 Days", "Last 30 Days", "Month to Date", "Year to Date"]},
            data_binding_shape="record",
            accessibility_role="region",
            example_queries=["Filter by date range", "Select last 30 days", "Date range selector for report"],
        ))

        # 66. Time Tracking Sheet
        self.register(UniversalComponentSchema(
            id="time_tracking_sheet",
            title="Time Tracking Ledger",
            category="productivity",
            family=ComponentFamily.PRODUCTIVITY,
            semantic_description="Tabular time-tracking sheet recording project task durations, billable statuses, hourly rates, and summary totals.",
            supported_intents=["time_tracking_sheet", "timesheet", "time_tracking", "log_hours"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["add_entry", "toggle_billable"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Weekly Timesheet"),
                "total_hours": UniversalPropContract(name="total_hours", expected_type="float", default=38.5),
                "entries": UniversalPropContract(name="entries", expected_type="list", default=[]),
            },
            default_props={
                "title": "October Sprint Time Log",
                "total_hours": 34.5,
                "entries": [
                    {"task": "ACRE Generative UI Multi-Instance Engine", "project": "ACRE Core", "hours": 14.5, "billable": True, "date": "Oct 16"},
                    {"task": "Component Registry 100-Schema Expansion", "project": "ACRE Core", "hours": 12.0, "billable": True, "date": "Oct 17"},
                    {"task": "Playwright Headless Browser Testing", "project": "QA & Test", "hours": 8.0, "billable": True, "date": "Oct 17"},
                ]
            },
            data_binding_shape="list_records",
            accessibility_role="table",
            example_queries=["Show my weekly timesheet", "Log hours for project", "Time tracking overview"],
        ))

        # ═══════════════════════════════════════════════════════════════════
        # FAMILY F (EXTENDED): SAAS LAYOUT & NAVIGATION (Components 67 - 72)
        # ═══════════════════════════════════════════════════════════════════

        # 67. Sidebar Navigation
        self.register(UniversalComponentSchema(
            id="sidebar_navigation",
            title="SaaS Sidebar Navigation",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Vertical application navigation sidebar with brand header, categorized menu items, icon glyphs, badge indicators, and active route states.",
            supported_intents=["sidebar_navigation", "sidebar", "nav_menu", "app_sidebar", "sidebar_nav"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["navigate_route"],
            props={
                "brand_name": UniversalPropContract(name="brand_name", expected_type="str", default="ACRE Platform"),
                "brand_logo": UniversalPropContract(name="brand_logo", expected_type="str", default="⚡"),
                "items": UniversalPropContract(name="items", expected_type="list", default=[]),
                "account_pages": UniversalPropContract(name="account_pages", expected_type="list", default=[]),
            },
            default_props={
                "brand_name": "ACRE Dashboard",
                "brand_logo": "⚡",
                "items": [
                    {"id": "nav_dash", "label": "Dashboard", "icon": "layout-dashboard", "href": "/dashboard", "active": True},
                    {"id": "nav_tables", "label": "Tables & Records", "icon": "table", "href": "/tables", "active": False},
                    {"id": "nav_billing", "label": "Billing & Plans", "icon": "credit-card", "href": "/billing", "active": False},
                    {"id": "nav_analytics", "label": "Analytics", "icon": "bar-chart", "href": "/analytics", "active": False, "badge": "New"},
                    {"id": "nav_notifications", "label": "Notifications", "icon": "bell", "href": "/notifications", "active": False, "badge": "4"},
                ],
                "account_pages": [
                    {"id": "nav_profile", "label": "User Profile", "icon": "user", "href": "/profile"},
                    {"id": "nav_settings", "label": "Settings", "icon": "settings", "href": "/settings"},
                ]
            },
            data_binding_shape="record",
            accessibility_role="navigation",
            example_queries=["Add a sidebar navigation menu", "SaaS admin dashboard layout with navigation", "Linker navigatiemenu"],
        ))

        # 68. Top Navigation Header
        self.register(UniversalComponentSchema(
            id="top_navigation",
            title="Top Navigation Header",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Horizontal application header bar providing hierarchical breadcrumb trails, global search input, quick action icons, and notification alerts.",
            supported_intents=["top_navigation", "navbar", "header_nav", "app_header"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["search_global", "toggle_notifications"],
            props={
                "page_title": UniversalPropContract(name="page_title", expected_type="str", default="Dashboard"),
                "breadcrumbs": UniversalPropContract(name="breadcrumbs", expected_type="list", default=[]),
                "search_placeholder": UniversalPropContract(name="search_placeholder", expected_type="str", default="Type here to search..."),
                "user_name": UniversalPropContract(name="user_name", expected_type="str", default="Admin"),
                "notifications_count": UniversalPropContract(name="notifications_count", expected_type="int", default=3),
            },
            default_props={
                "page_title": "Overview Dashboard",
                "breadcrumbs": [{"label": "Pages", "href": "#"}, {"label": "Dashboard", "href": "#"}],
                "search_placeholder": "Search metrics, users, transactions...",
                "user_name": "Bernd",
                "notifications_count": 3
            },
            data_binding_shape="record",
            accessibility_role="banner",
            example_queries=["Add top navbar with breadcrumbs", "Application header with search bar", "Navigatie header bovenin"],
        ))

        # 69. Command Palette
        self.register(UniversalComponentSchema(
            id="command_palette",
            title="Command Palette (Cmd+K)",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Spotlight search and fast-action command palette modal with keyboard navigation, shortcuts, and grouped recommendations.",
            supported_intents=["command_palette", "quick_search", "spotlight", "command_k"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["execute_command"],
            props={
                "placeholder": UniversalPropContract(name="placeholder", expected_type="str", default="Type a command or search..."),
                "recent_commands": UniversalPropContract(name="recent_commands", expected_type="list", default=[]),
                "is_open": UniversalPropContract(name="is_open", expected_type="bool", default=True),
            },
            default_props={
                "placeholder": "What would you like to do?",
                "recent_commands": [
                    {"title": "Create New Task", "category": "Productivity", "shortcut": "⌘N"},
                    {"title": "Export Monthly Revenue Report", "category": "Finance", "shortcut": "⌘E"},
                    {"title": "Toggle Dark Mode", "category": "Preferences", "shortcut": "⌘D"},
                    {"title": "Open Server Health Monitor", "category": "System", "shortcut": "⌘H"},
                ],
                "is_open": True
            },
            data_binding_shape="record",
            accessibility_role="dialog",
            example_queries=["Show command palette", "Cmd+K search modal", "Snelzoekvenster met shortcuts"],
        ))

        # 70. User Account Menu
        self.register(UniversalComponentSchema(
            id="user_account_menu",
            title="User Account & Profile Menu",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Compact user account widget with avatar, status badge, organization role, and quick settings menu items.",
            supported_intents=["user_account_menu", "account_menu", "user_dropdown", "profile_menu"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["select_menu_item"],
            props={
                "user_name": UniversalPropContract(name="user_name", expected_type="str", default="David Miller"),
                "user_email": UniversalPropContract(name="user_email", expected_type="str", default="david@example.com"),
                "avatar_url": UniversalPropContract(name="avatar_url", expected_type="str", default=""),
                "role": UniversalPropContract(name="role", expected_type="str", default="Administrator"),
                "menu_items": UniversalPropContract(name="menu_items", expected_type="list", default=[]),
            },
            default_props={
                "user_name": "Elena Rostova",
                "user_email": "elena.rostova@enterprise.com",
                "role": "Lead Architect (Admin)",
                "menu_items": [
                    {"label": "Account Settings", "icon": "user"},
                    {"label": "API Keys & Security", "icon": "key"},
                    {"label": "Billing & Invoices", "icon": "credit-card"},
                    {"label": "Sign Out", "icon": "log-out", "danger": True},
                ]
            },
            data_binding_shape="record",
            accessibility_role="region",
            example_queries=["User account menu widget", "Profile dropdown with settings", "Gebruikersmenu met rol en avatar"],
        ))

        # 71. Split Pane
        self.register(UniversalComponentSchema(
            id="split_pane",
            title="Split Pane Layout Container",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Two-pane resizable layout container dividing workspace area horizontally or vertically with adjustable ratios.",
            supported_intents=["split_pane", "split_view", "two_pane", "dual_pane"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["adjust_split"],
            props={
                "orientation": UniversalPropContract(name="orientation", expected_type="str", default="horizontal", allowed_values=["horizontal", "vertical"]),
                "split_ratio": UniversalPropContract(name="split_ratio", expected_type="float", default=0.5),
                "left_title": UniversalPropContract(name="left_title", expected_type="str", default="Primary View"),
                "right_title": UniversalPropContract(name="right_title", expected_type="str", default="Secondary View"),
            },
            default_props={"orientation": "horizontal", "split_ratio": 0.5, "left_title": "Source Document", "right_title": "Generated SceneGraph"},
            data_binding_shape="record",
            accessibility_role="region",
            example_queries=["Split screen workspace", "Dual pane comparison view", "Horizontaal gesplitst scherm"],
        ))

        # 72. Resizable Grid
        self.register(UniversalComponentSchema(
            id="resizable_grid",
            title="Dynamic Dashboard Grid",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Configurable multi-column dashboard grid supporting responsive breakpoints, drag-and-drop tiles, and custom row heights.",
            supported_intents=["resizable_grid", "dashboard_grid", "layout_grid", "flexible_grid"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["reorder_tiles"],
            props={
                "columns": UniversalPropContract(name="columns", expected_type="int", default=4),
                "gap": UniversalPropContract(name="gap", expected_type="int", default=6),
                "panels": UniversalPropContract(name="panels", expected_type="list", default=[]),
            },
            default_props={
                "columns": 4,
                "gap": 6,
                "panels": [
                    {"id": "p1", "title": "Revenue Stats", "col_span": 2},
                    {"id": "p2", "title": "Active Users", "col_span": 2},
                    {"id": "p3", "title": "Conversion Funnel", "col_span": 4},
                ]
            },
            data_binding_shape="record",
            accessibility_role="region",
            example_queries=["Flexible dashboard grid", "4-column analytics layout", "Dynamisch grid voor widgets"],
        ))

        # ═══════════════════════════════════════════════════════════════════
        # FAMILY B (EXTENDED): ADVANCED DATA & ANALYTICS (Components 73 - 79)
        # ═══════════════════════════════════════════════════════════════════

        # 73. Heatmap Chart
        self.register(UniversalComponentSchema(
            id="heatmap_chart",
            title="Activity Heatmap Matrix",
            category="visualization",
            family=ComponentFamily.VISUALIZATION,
            semantic_description="Two-dimensional matrix intensity map visualizing activity density across days of the week and hours of the day.",
            supported_intents=["heatmap_chart", "heatmap", "activity_matrix", "density_map"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["hover_cell"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="User Activity Heatmap"),
                "x_labels": UniversalPropContract(name="x_labels", expected_type="list", default=[]),
                "y_labels": UniversalPropContract(name="y_labels", expected_type="list", default=[]),
                "matrix_data": UniversalPropContract(name="matrix_data", expected_type="list", default=[]),
                "color_scale": UniversalPropContract(name="color_scale", expected_type="str", default="indigo"),
            },
            default_props={
                "title": "Hourly Traffic Density",
                "x_labels": ["00:00", "04:00", "08:00", "12:00", "16:00", "20:00"],
                "y_labels": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
                "matrix_data": [
                    [12, 5, 45, 92, 85, 34],
                    [15, 8, 52, 98, 91, 40],
                    [10, 6, 48, 95, 88, 38],
                    [14, 7, 50, 96, 89, 42],
                    [18, 9, 60, 105, 95, 55],
                    [25, 12, 35, 68, 75, 60],
                    [20, 10, 30, 62, 70, 50],
                ],
                "color_scale": "emerald"
            },
            data_binding_shape="matrix",
            accessibility_role="table",
            example_queries=["Show activity heatmap by hour", "Traffic density heatmap", "Uurlijkse heatmap van activiteit"],
        ))

        # 74. Radar Chart
        self.register(UniversalComponentSchema(
            id="radar_chart",
            title="Radar / Spider Chart",
            category="visualization",
            family=ComponentFamily.VISUALIZATION,
            semantic_description="Multi-axis polar spider chart comparing multi-dimensional capability scores or performance metrics against benchmarks.",
            supported_intents=["radar_chart", "spider_chart", "polar_chart", "multivariate_chart"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=[],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Skill & Performance Radar"),
                "categories": UniversalPropContract(name="categories", expected_type="list", default=[]),
                "series": UniversalPropContract(name="series", expected_type="list", default=[]),
            },
            default_props={
                "title": "System Architecture Capabilities",
                "categories": ["Throughput", "Latency", "Reasoning", "Robustness", "Scalability", "Security"],
                "series": [
                    {"name": "ACRE v7.0", "values": [95, 98, 92, 96, 90, 94]},
                    {"name": "Baseline Model", "values": [65, 70, 60, 75, 70, 80]},
                ]
            },
            data_binding_shape="record",
            accessibility_role="region",
            example_queries=["Show radar chart of capabilities", "Spider diagram comparing performance", "Radargrafiek van vaardigheden"],
        ))

        # 75. Treemap Chart
        self.register(UniversalComponentSchema(
            id="treemap_chart",
            title="Hierarchical Treemap",
            category="visualization",
            family=ComponentFamily.VISUALIZATION,
            semantic_description="Proportional area tile map displaying hierarchical category spending, disk allocations, or market capitalization sizes.",
            supported_intents=["treemap_chart", "treemap", "tile_map", "proportional_area"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["drilldown_tile"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Resource Allocation Treemap"),
                "categories": UniversalPropContract(name="categories", expected_type="list", default=[]),
            },
            default_props={
                "title": "Cloud Infrastructure Cost Breakdown",
                "categories": [
                    {"name": "Compute (EC2)", "value": 14500, "percentage": "45%", "color": "bg-indigo-600"},
                    {"name": "Storage (S3)", "value": 7200, "percentage": "22%", "color": "bg-sky-500"},
                    {"name": "Databases (RDS)", "value": 5400, "percentage": "17%", "color": "bg-emerald-500"},
                    {"name": "Networking (CDN)", "value": 3200, "percentage": "10%", "color": "bg-amber-500"},
                    {"name": "Security & WAF", "value": 1900, "percentage": "6%", "color": "bg-rose-500"},
                ]
            },
            data_binding_shape="list_records",
            accessibility_role="region",
            example_queries=["Show treemap of budget distribution", "Hierarchical cost treemap", "Treemap van kostenverdeling"],
        ))

        # 76. Cohort Retention Table
        self.register(UniversalComponentSchema(
            id="cohort_table",
            title="User Retention Cohort Table",
            category="visualization",
            family=ComponentFamily.VISUALIZATION,
            semantic_description="SaaS retention grid tracking user retention percentages across sequential months for onboarding cohorts.",
            supported_intents=["cohort_table", "retention_table", "cohort_analysis", "retention_matrix"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=[],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Monthly Retention Cohorts"),
                "cohorts": UniversalPropContract(name="cohorts", expected_type="list", default=[]),
            },
            default_props={
                "title": "SaaS Subscription Cohorts (2026)",
                "cohorts": [
                    {"cohort": "May 2026", "users": 1200, "m0": 100, "m1": 78, "m2": 65, "m3": 58, "m4": 54},
                    {"cohort": "Jun 2026", "users": 1450, "m0": 100, "m1": 82, "m2": 70, "m3": 62, "m4": None},
                    {"cohort": "Jul 2026", "users": 1600, "m0": 100, "m1": 85, "m2": 74, "m3": None, "m4": None},
                    {"cohort": "Aug 2026", "users": 1820, "m0": 100, "m1": 88, "m2": None, "m3": None, "m4": None},
                    {"cohort": "Sep 2026", "users": 2100, "m0": 100, "m1": None, "m2": None, "m3": None, "m4": None},
                ]
            },
            data_binding_shape="list_records",
            accessibility_role="table",
            example_queries=["Show cohort retention table", "Customer retention matrix", "Cohortentabel van gebruikersbehoud"],
        ))

        # 77. Pivot Table
        self.register(UniversalComponentSchema(
            id="pivot_table",
            title="Multi-Dimensional Pivot Table",
            category="visualization",
            family=ComponentFamily.VISUALIZATION,
            semantic_description="Interactive cross-tabulation pivot table summarizing multi-dimensional categorical data with row/column totals.",
            supported_intents=["pivot_table", "cross_tab", "summary_matrix", "pivot_grid"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["switch_dimension"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Sales by Region and Product"),
                "row_dimension": UniversalPropContract(name="row_dimension", expected_type="str", default="Region"),
                "col_dimension": UniversalPropContract(name="col_dimension", expected_type="str", default="Category"),
                "rows": UniversalPropContract(name="rows", expected_type="list", default=[]),
            },
            default_props={
                "title": "Regional Revenue by Product Family",
                "row_dimension": "Region",
                "col_dimension": "Quarter",
                "rows": [
                    {"label": "North America", "q1": "$42,000", "q2": "$48,500", "q3": "$54,200", "total": "$144,700"},
                    {"label": "Europe (EMEA)", "q1": "$36,500", "q2": "$39,200", "q3": "$44,800", "total": "$120,500"},
                    {"label": "Asia-Pacific", "q1": "$28,000", "q2": "$32,400", "q3": "$38,100", "total": "$98,500"},
                ]
            },
            data_binding_shape="list_records",
            accessibility_role="table",
            example_queries=["Show pivot table of sales", "Cross-tabulation by region and quarter", "Draaitabel van omzet"],
        ))

        # 78. Metric Trend Grid
        self.register(UniversalComponentSchema(
            id="metric_trend_grid",
            title="Metric Trend Grid with Sparklines",
            category="visualization",
            family=ComponentFamily.VISUALIZATION,
            semantic_description="Compact dashboard multi-card grid presenting key performance indicators alongside micro SVG sparkline trends.",
            supported_intents=["metric_trend_grid", "sparkline_grid", "kpi_trends", "stats_grid"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=[],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Key SaaS Metrics"),
                "metrics": UniversalPropContract(name="metrics", expected_type="list", default=[]),
            },
            default_props={
                "title": "Platform Vital Signs",
                "metrics": [
                    {"title": "MRR", "value": "$84,250", "change": "+8.4%", "is_positive": True, "points": [50, 55, 62, 68, 74, 84]},
                    {"title": "Active Users", "value": "12,450", "change": "+14.2%", "is_positive": True, "points": [8, 9, 10, 11, 12, 12.4]},
                    {"title": "API Error Rate", "value": "0.04%", "change": "-0.02%", "is_positive": True, "points": [0.12, 0.09, 0.08, 0.06, 0.05, 0.04]},
                    {"title": "Avg Response Time", "value": "42 ms", "change": "-18%", "is_positive": True, "points": [65, 58, 52, 48, 45, 42]},
                ]
            },
            data_binding_shape="list_records",
            accessibility_role="region",
            example_queries=["Show metric grid with sparklines", "SaaS KPI trends overview", "Statistieken raster met trendlijnen"],
        ))

        # 79. Conversion Funnel Chart
        self.register(UniversalComponentSchema(
            id="funnel_chart",
            title="Conversion Funnel Chart",
            category="visualization",
            family=ComponentFamily.VISUALIZATION,
            semantic_description="Stepped pipeline conversion funnel displaying visitor volume, qualification rates, and stage drop-off percentages.",
            supported_intents=["funnel_chart", "funnel", "conversion_funnel", "sales_funnel"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=[],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Sign-up Conversion Funnel"),
                "stages": UniversalPropContract(name="stages", expected_type="list", default=[]),
            },
            default_props={
                "title": "Marketing to Customer Funnel",
                "stages": [
                    {"name": "Website Visitors", "count": 25000, "conversion_pct": "100%", "dropoff_pct": "0%"},
                    {"name": "Sign-ups (Free Trial)", "count": 4200, "conversion_pct": "16.8%", "dropoff_pct": "-83.2%"},
                    {"name": "Activated Workspaces", "count": 2800, "conversion_pct": "11.2%", "dropoff_pct": "-33.3%"},
                    {"name": "Paid Subscriptions", "count": 950, "conversion_pct": "3.8%", "dropoff_pct": "-66.1%"},
                ]
            },
            data_binding_shape="list_records",
            accessibility_role="region",
            example_queries=["Show marketing conversion funnel", "Sales pipeline funnel chart", "Conversietrechter grafiek"],
        ))

        # ═══════════════════════════════════════════════════════════════════
        # FAMILY A & D (EXTENDED): FILES, MEDIA & EDITORS (Components 80 - 85)
        # ═══════════════════════════════════════════════════════════════════

        # 80. File Tree
        self.register(UniversalComponentSchema(
            id="file_tree",
            title="Hierarchical File Tree",
            category="information",
            family=ComponentFamily.INFORMATION,
            semantic_description="Collapsible nested directory tree representing project folder structures, file types, and sizes with selection state.",
            supported_intents=["file_tree", "directory_tree", "folder_view", "project_tree"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["toggle_folder", "select_file"],
            props={
                "root_name": UniversalPropContract(name="root_name", expected_type="str", default="project-root"),
                "nodes": UniversalPropContract(name="nodes", expected_type="list", default=[]),
            },
            default_props={
                "root_name": "acre-generative-ui",
                "nodes": [
                    {"name": "src", "type": "folder", "is_expanded": True, "children": [
                        {"name": "universal_grounder.py", "type": "file", "size": "34 KB"},
                        {"name": "component_registry.py", "type": "file", "size": "108 KB"},
                        {"name": "scene_graph.py", "type": "file", "size": "12 KB"},
                    ]},
                    {"name": "tests", "type": "folder", "is_expanded": False, "children": [
                        {"name": "test_genui_browser_e2e.py", "type": "file", "size": "8 KB"},
                    ]},
                    {"name": "package.json", "type": "file", "size": "1.2 KB"},
                    {"name": "README.md", "type": "file", "size": "4.8 KB"},
                ]
            },
            data_binding_shape="record",
            accessibility_role="tree",
            example_queries=["Show project file tree", "Directory structure view", "Mappenstructuur en bestandenboom"],
        ))

        # 81. Image Gallery
        self.register(UniversalComponentSchema(
            id="image_gallery",
            title="Image Asset Gallery",
            category="information",
            family=ComponentFamily.INFORMATION,
            semantic_description="Responsive multi-image thumbnail grid with lightbox preview, aspect-ratio clipping, and caption tags.",
            supported_intents=["image_gallery", "gallery", "photo_grid", "media_gallery"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["select_image"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Project Image Gallery"),
                "images": UniversalPropContract(name="images", expected_type="list", default=[]),
                "selected_index": UniversalPropContract(name="selected_index", expected_type="int", default=0),
            },
            default_props={
                "title": "UI Design Concepts & Screenshots",
                "selected_index": 0,
                "images": [
                    {"url": "https://images.unsplash.com/photo-1551288049-bebda4e38f71?w=500&auto=format&fit=crop&q=60", "caption": "Executive SaaS Dashboard", "tag": "Dashboard"},
                    {"url": "https://images.unsplash.com/photo-1460925895917-afdab827c52f?w=500&auto=format&fit=crop&q=60", "caption": "Financial Performance Charts", "tag": "Analytics"},
                    {"url": "https://images.unsplash.com/photo-1507238691740-187a5b1d37b8?w=500&auto=format&fit=crop&q=60", "caption": "Modern Workspace Layout", "tag": "Workspace"},
                ]
            },
            data_binding_shape="list_records",
            accessibility_role="region",
            example_queries=["Show image gallery of designs", "Photo thumbnail grid", "Afbeeldingengalerij van concepten"],
        ))

        # 82. Audio Player Bar
        self.register(UniversalComponentSchema(
            id="audio_player",
            title="Audio Player Bar",
            category="information",
            family=ComponentFamily.INFORMATION,
            semantic_description="Compact media audio player with scrub timeline, waveform preview, play/pause, volume control, and track metadata.",
            supported_intents=["audio_player", "audio", "sound_player", "podcast_player"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["play_audio", "pause_audio", "seek_audio"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Audio Recording"),
                "artist": UniversalPropContract(name="artist", expected_type="str", default="ACRE Media"),
                "duration_seconds": UniversalPropContract(name="duration_seconds", expected_type="int", default=184),
                "current_time": UniversalPropContract(name="current_time", expected_type="int", default=42),
                "is_playing": UniversalPropContract(name="is_playing", expected_type="bool", default=False),
            },
            default_props={"title": "Client Debrief - Sprint 42", "artist": "Elena & Bernd", "duration_seconds": 210, "current_time": 45, "is_playing": False},
            data_binding_shape="record",
            accessibility_role="region",
            example_queries=["Audio player for meeting recording", "Play audio memo", "Audiospeler voor vergaderopname"],
        ))

        # 83. Video Player
        self.register(UniversalComponentSchema(
            id="video_player",
            title="Responsive Video Player",
            category="information",
            family=ComponentFamily.INFORMATION,
            semantic_description="Responsive video playback frame supporting play/pause, progress timeline, fullscreen, and resolution selectors.",
            supported_intents=["video_player", "video", "media_player", "video_embed"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["toggle_play", "toggle_fullscreen"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Video Stream"),
                "source_url": UniversalPropContract(name="source_url", expected_type="str", default=""),
                "duration": UniversalPropContract(name="duration", expected_type="str", default="04:15"),
                "is_playing": UniversalPropContract(name="is_playing", expected_type="bool", default=False),
                "resolution": UniversalPropContract(name="resolution", expected_type="str", default="1080p"),
            },
            default_props={"title": "ACRE Generative UI Demonstration", "source_url": "", "duration": "03:45", "is_playing": False, "resolution": "1080p 60fps"},
            data_binding_shape="record",
            accessibility_role="region",
            example_queries=["Show video player with demo", "Video walkthrough player", "Videospeler voor demo"],
        ))

        # 84. Code Editor Box
        self.register(UniversalComponentSchema(
            id="code_editor",
            title="Monospace Code Editor Box",
            category="information",
            family=ComponentFamily.INFORMATION,
            semantic_description="Monospace code viewer/editor with syntax language pills, line numbering, copy button, and editable code buffer.",
            supported_intents=["code_editor", "code_snippet", "code_box", "code_viewer"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["copy_code", "edit_code"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Source Code"),
                "language": UniversalPropContract(name="language", expected_type="str", default="python"),
                "code": UniversalPropContract(name="code", expected_type="str", default=""),
                "line_numbers": UniversalPropContract(name="line_numbers", expected_type="bool", default=True),
                "read_only": UniversalPropContract(name="read_only", expected_type="bool", default=True),
            },
            default_props={
                "title": "universal_grounder.py",
                "language": "python",
                "line_numbers": True,
                "read_only": True,
                "code": "def ground_instances(graph, registry):\n    \"\"\"Multi-instance semantic grounding.\"\"\"\n    instances = []\n    for metric in graph.get_metrics():\n        instances.append(create_kpi_card(metric))\n    return instances"
            },
            data_binding_shape="record",
            accessibility_role="region",
            example_queries=["Show code snippet in python", "Code editor box with line numbers", "Codeblok met kopieerknop"],
        ))

        # 85. Markdown Document Editor
        self.register(UniversalComponentSchema(
            id="markdown_editor",
            title="Markdown Document Editor",
            category="information",
            family=ComponentFamily.INFORMATION,
            semantic_description="Dual-pane or split prose Markdown editor with live formatting preview, word count counter, and toolbar actions.",
            supported_intents=["markdown_editor", "markdown_viewer", "document_editor", "prose_editor"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["switch_mode", "update_content"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Documentation Editor"),
                "content": UniversalPropContract(name="content", expected_type="str", default=""),
                "mode": UniversalPropContract(name="mode", expected_type="str", default="split", allowed_values=["split", "edit", "preview"]),
                "word_count": UniversalPropContract(name="word_count", expected_type="int", default=120),
            },
            default_props={
                "title": "Release Notes (v7.0-GA)",
                "mode": "split",
                "word_count": 85,
                "content": "# ACRE Generative UI v7.0\n\n- Support for **100 declarative components**\n- Multi-instance **SaaS dashboard** composition\n- Zero language-specific heuristics"
            },
            data_binding_shape="record",
            accessibility_role="region",
            example_queries=["Markdown document editor", "Write release notes in markdown", "Markdown editor met live preview"],
        ))

        # ═══════════════════════════════════════════════════════════════════
        # FAMILY C (EXTENDED): INTERACTIVE CONTROLS (Components 86 - 92)
        # ═══════════════════════════════════════════════════════════════════

        # 86. Color Picker
        self.register(UniversalComponentSchema(
            id="color_picker",
            title="Color Palette Picker",
            category="forms",
            family=ComponentFamily.FORMS,
            semantic_description="Hex and RGB color palette selector providing preset theme swatches, custom hex input, and live color previews.",
            supported_intents=["color_picker", "color_select", "theme_color", "palette"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["select_color"],
            props={
                "label": UniversalPropContract(name="label", expected_type="str", default="Brand Accent Color"),
                "selected_color": UniversalPropContract(name="selected_color", expected_type="str", default="#9d7bf5"),
                "palette_presets": UniversalPropContract(name="palette_presets", expected_type="list", default=[]),
                "format": UniversalPropContract(name="format", expected_type="str", default="hex"),
            },
            default_props={
                "label": "Primary Accent Color",
                "selected_color": "#9d7bf5",
                "format": "hex",
                "palette_presets": ["#9d7bf5", "#5b8def", "#9ab8db", "#f2c46d", "#e5484d", "#171717", "#262626", "#333333", "#ffffff"]
            },
            data_binding_shape="record",
            accessibility_role="region",
            example_queries=["Select brand color", "Color picker widget", "Kleurkiezer voor thema"],
        ))

        # 87. Rating Input
        self.register(UniversalComponentSchema(
            id="rating_input",
            title="Star Rating Control",
            category="forms",
            family=ComponentFamily.FORMS,
            semantic_description="Interactive 5-star customer review rating input with half-star precision, score label, and total review count.",
            supported_intents=["rating_input", "star_rating", "rating", "review_stars"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["set_rating"],
            props={
                "label": UniversalPropContract(name="label", expected_type="str", default="Customer Satisfaction Rating"),
                "value": UniversalPropContract(name="value", expected_type="float", default=4.5),
                "max_stars": UniversalPropContract(name="max_stars", expected_type="int", default=5),
                "allow_half": UniversalPropContract(name="allow_half", expected_type="bool", default=True),
                "review_count": UniversalPropContract(name="review_count", expected_type="int", default=128),
            },
            default_props={"label": "Platform Satisfaction Score", "value": 4.8, "max_stars": 5, "allow_half": True, "review_count": 256},
            data_binding_shape="record",
            accessibility_role="region",
            example_queries=["Customer star rating input", "Rate satisfaction out of 5 stars", "Beoordelingssterren invoer"],
        ))

        # 88. Tag Input Chips
        self.register(UniversalComponentSchema(
            id="tag_input",
            title="Tag Input Chips",
            category="forms",
            family=ComponentFamily.FORMS,
            semantic_description="Interactive chip badge tag editor supporting dynamic addition on Enter, individual chip removal, and maximum count limits.",
            supported_intents=["tag_input", "tags", "chip_input", "badge_input"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["add_tag", "remove_tag"],
            props={
                "label": UniversalPropContract(name="label", expected_type="str", default="Tags & Categories"),
                "tags": UniversalPropContract(name="tags", expected_type="list", default=[]),
                "placeholder": UniversalPropContract(name="placeholder", expected_type="str", default="Add a tag and press Enter..."),
                "max_tags": UniversalPropContract(name="max_tags", expected_type="int", default=10),
            },
            default_props={
                "label": "Article Categories",
                "placeholder": "Add tag...",
                "max_tags": 8,
                "tags": ["Engineering", "SaaS", "GenerativeUI", "Architecture"]
            },
            data_binding_shape="list_records",
            accessibility_role="region",
            example_queries=["Tag input field", "Add tags to project", "Labels en tags toevoegen"],
        ))

        # 89. Segmented Control Switcher
        self.register(UniversalComponentSchema(
            id="segmented_control",
            title="Segmented Pill Control",
            category="forms",
            family=ComponentFamily.FORMS,
            semantic_description="Modern segmented pill button switch enabling mutual exclusion choice between 2 to 5 options with instant state transitions.",
            supported_intents=["segmented_control", "pill_switch", "view_toggle", "mode_selector"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["select_segment"],
            props={
                "label": UniversalPropContract(name="label", expected_type="str", default="View Mode"),
                "options": UniversalPropContract(name="options", expected_type="list", default=[]),
                "selected_id": UniversalPropContract(name="selected_id", expected_type="str", default="monthly"),
            },
            default_props={
                "label": "Aggregation Period",
                "selected_id": "monthly",
                "options": [
                    {"id": "daily", "label": "Daily"},
                    {"id": "weekly", "label": "Weekly"},
                    {"id": "monthly", "label": "Monthly"},
                    {"id": "quarterly", "label": "Quarterly"},
                ]
            },
            data_binding_shape="record",
            accessibility_role="radiogroup",
            example_queries=["Segmented pill control for period", "Switch between daily weekly monthly", "Pill schakelaar voor weergave"],
        ))

        # 90. Range Slider
        self.register(UniversalComponentSchema(
            id="range_slider",
            title="Numeric Range Slider",
            category="forms",
            family=ComponentFamily.FORMS,
            semantic_description="Dual-thumb or single-thumb slider control selecting bounded numeric values across a continuous range with units.",
            supported_intents=["range_slider", "slider", "interval_slider", "numeric_range"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["update_slider_value"],
            props={
                "label": UniversalPropContract(name="label", expected_type="str", default="Price Range Filter"),
                "min_val": UniversalPropContract(name="min_val", expected_type="float", default=0.0),
                "max_val": UniversalPropContract(name="max_val", expected_type="float", default=1000.0),
                "step": UniversalPropContract(name="step", expected_type="float", default=10.0),
                "current_min": UniversalPropContract(name="current_min", expected_type="float", default=50.0),
                "current_max": UniversalPropContract(name="current_max", expected_type="float", default=650.0),
                "unit": UniversalPropContract(name="unit", expected_type="str", default="€"),
            },
            default_props={"label": "Monthly Budget Allowance", "min_val": 0.0, "max_val": 5000.0, "step": 50.0, "current_min": 500.0, "current_max": 3500.0, "unit": "€"},
            data_binding_shape="record",
            accessibility_role="slider",
            example_queries=["Budget range slider", "Slider from 0 to 1000 euro", "Bereik schuifregelaar"],
        ))

        # 91. Combobox Autocomplete
        self.register(UniversalComponentSchema(
            id="combobox_autocomplete",
            title="Typeahead Combobox Select",
            category="forms",
            family=ComponentFamily.FORMS,
            semantic_description="Searchable select input with typeahead dropdown autocomplete, keyboard arrow navigation, and subtitle pills.",
            supported_intents=["combobox_autocomplete", "autocomplete", "combobox", "search_select"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["select_combobox_item"],
            props={
                "label": UniversalPropContract(name="label", expected_type="str", default="Assignee"),
                "placeholder": UniversalPropContract(name="placeholder", expected_type="str", default="Search team member..."),
                "selected_id": UniversalPropContract(name="selected_id", expected_type="str", default=""),
                "items": UniversalPropContract(name="items", expected_type="list", default=[]),
            },
            default_props={
                "label": "Project Lead Selection",
                "placeholder": "Type name or department...",
                "selected_id": "usr_2",
                "items": [
                    {"id": "usr_1", "label": "David Miller", "subtext": "Frontend Lead (david@example.com)"},
                    {"id": "usr_2", "label": "Elena Rostova", "subtext": "Systems Architect (elena@example.com)"},
                    {"id": "usr_3", "label": "Carlos Gomez", "subtext": "Semantics Engineer (carlos@example.com)"},
                ]
            },
            data_binding_shape="record",
            accessibility_role="combobox",
            example_queries=["Autocomplete search dropdown", "Typeahead selector for contacts", "Zoekbare selectiebox"],
        ))

        # 92. Reorderable Priority List
        self.register(UniversalComponentSchema(
            id="reorderable_list",
            title="Reorderable Priority List",
            category="forms",
            family=ComponentFamily.FORMS,
            semantic_description="Interactive reorderable list allowing items to be shifted up, down, or dragged to adjust priority hierarchy.",
            supported_intents=["reorderable_list", "sortable_list", "priority_order", "rank_items"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["move_item_up", "move_item_down"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Sprint Priority Ranking"),
                "items": UniversalPropContract(name="items", expected_type="list", default=[]),
            },
            default_props={
                "title": "Release Roadmap Priorities",
                "items": [
                    {"id": "it_1", "text": "Multi-Instance Grounding Engine", "badge": "P0", "order": 1},
                    {"id": "it_2", "text": "100-Component Universal Registry", "badge": "P0", "order": 2},
                    {"id": "it_3", "text": "Playwright Headless Browser Test Suite", "badge": "P1", "order": 3},
                    {"id": "it_4", "text": "Documentation & Performance Benchmarks", "badge": "P2", "order": 4},
                ]
            },
            data_binding_shape="list_records",
            accessibility_role="list",
            example_queries=["Reorderable priority list", "Rank tasks by priority", "Rangschikbare prioriteitenlijst"],
        ))

        # ═══════════════════════════════════════════════════════════════════
        # FAMILY F (EXTENDED): SAAS WORKFLOWS & GOVERNANCE (Components 93 - 100)
        # ═══════════════════════════════════════════════════════════════════

        # 93. Audit Log
        self.register(UniversalComponentSchema(
            id="audit_log",
            title="Security & System Audit Log",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Chronological security audit trail recording system events, authenticated user actions, IP addresses, and outcome status.",
            supported_intents=["audit_log", "security_log", "activity_audit", "system_log"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["filter_logs", "export_logs"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Security Audit Trail"),
                "logs": UniversalPropContract(name="logs", expected_type="list", default=[]),
            },
            default_props={
                "title": "Enterprise System Audit Trail",
                "logs": [
                    {"timestamp": "2026-10-17 15:42:01", "user": "admin@acre.internal", "action": "API Key Generated", "resource": "Production Key", "ip": "192.168.1.10", "status": "success"},
                    {"timestamp": "2026-10-17 14:10:22", "user": "david@acre.internal", "action": "Role Updated", "resource": "Elena -> Systems Lead", "ip": "192.168.1.15", "status": "success"},
                    {"timestamp": "2026-10-17 12:05:49", "user": "system_worker", "action": "Schema Sync", "resource": "100 Component Registry", "ip": "127.0.0.1", "status": "success"},
                    {"timestamp": "2026-10-17 09:30:14", "user": "unknown", "action": "Failed Login Attempt", "resource": "Auth Gateway", "ip": "45.33.32.156", "status": "danger"},
                ]
            },
            data_binding_shape="list_records",
            accessibility_role="table",
            example_queries=["Show security audit log", "System audit trail", "Beveiligingslogboek van acties"],
        ))

        # 94. Permissions Matrix
        self.register(UniversalComponentSchema(
            id="permissions_matrix",
            title="Role-Based Permissions Matrix (RBAC)",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Role-based access control matrix displaying read, write, delete, and admin permissions across user roles and system resources.",
            supported_intents=["permissions_matrix", "rbac_matrix", "roles_permissions", "access_control"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["toggle_permission"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Role & Permission Matrix"),
                "roles": UniversalPropContract(name="roles", expected_type="list", default=[]),
                "resources": UniversalPropContract(name="resources", expected_type="list", default=[]),
            },
            default_props={
                "title": "Access Control Configuration",
                "roles": ["Admin", "Editor", "Viewer"],
                "resources": [
                    {"resource": "SceneGraph Generation", "Admin": True, "Editor": True, "Viewer": True},
                    {"resource": "Component Schema Editing", "Admin": True, "Editor": True, "Viewer": False},
                    {"resource": "API Key Management", "Admin": True, "Editor": False, "Viewer": False},
                    {"resource": "User Billing & Plans", "Admin": True, "Editor": False, "Viewer": False},
                ]
            },
            data_binding_shape="list_records",
            accessibility_role="table",
            example_queries=["Show permissions matrix", "RBAC role permissions table", "Toegangsrechten matrix"],
        ))

        # 95. Bulk Action Toolbar
        self.register(UniversalComponentSchema(
            id="bulk_action_toolbar",
            title="Bulk Action Floating Toolbar",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Contextual floating action bar activated when multiple items are selected in tables or lists to perform batch actions.",
            supported_intents=["bulk_action_toolbar", "bulk_actions", "batch_actions", "selection_bar"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["execute_bulk_action", "clear_selection"],
            props={
                "selected_count": UniversalPropContract(name="selected_count", expected_type="int", default=4),
                "is_visible": UniversalPropContract(name="is_visible", expected_type="bool", default=True),
                "actions": UniversalPropContract(name="actions", expected_type="list", default=[]),
            },
            default_props={
                "selected_count": 4,
                "is_visible": True,
                "actions": [
                    {"id": "act_export", "label": "Export CSV", "icon": "download", "variant": "secondary"},
                    {"id": "act_tag", "label": "Add Tag", "icon": "tag", "variant": "secondary"},
                    {"id": "act_archive", "label": "Archive", "icon": "archive", "variant": "secondary"},
                    {"id": "act_delete", "label": "Delete Selected", "icon": "trash", "variant": "danger"},
                ]
            },
            data_binding_shape="record",
            accessibility_role="toolbar",
            example_queries=["Bulk action toolbar for table", "Batch operations bar", "Bulk actiebalk voor selecties"],
        ))

        # 96. Collaborative Comment Thread
        self.register(UniversalComponentSchema(
            id="comment_thread",
            title="Collaborative Comment Thread",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Collaborative team discussion thread with threaded replies, author avatars, timestamps, and reaction likes.",
            supported_intents=["comment_thread", "comments", "discussion", "team_notes"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["post_comment", "like_comment"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Project Discussion"),
                "comments": UniversalPropContract(name="comments", expected_type="list", default=[]),
            },
            default_props={
                "title": "Design Feedback Thread",
                "comments": [
                    {"id": "c1", "author": "David Miller", "avatar": "DM", "timestamp": "2 hours ago", "message": "The multi-instance grid layout looks great! All 4 KPI cards fit perfectly on desktop.", "likes": 3},
                    {"id": "c2", "author": "Elena Rostova", "avatar": "ER", "timestamp": "45 mins ago", "message": "Verified responsive breakpoint behavior. On tablets it transitions to a clean 2x2 grid.", "likes": 2},
                ]
            },
            data_binding_shape="list_records",
            accessibility_role="region",
            example_queries=["Show comment thread", "Discussion comments feed", "Opmerkingen en discussiedraad"],
        ))

        # 97. Approval Workflow Queue
        self.register(UniversalComponentSchema(
            id="approval_queue",
            title="Approval Workflow Queue",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Workflow approval queue displaying pending requests with one-click Approve and Reject buttons, requester info, and status tags.",
            supported_intents=["approval_queue", "approvals", "pending_requests", "workflow_queue"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["approve_request", "reject_request"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Pending Approval Queue"),
                "requests": UniversalPropContract(name="requests", expected_type="list", default=[]),
            },
            default_props={
                "title": "Expense & Budget Approvals",
                "requests": [
                    {"id": "req_1", "requester": "Carlos Gomez", "type": "GPU Cloud Compute Allowance", "date": "Oct 16", "amount": "$1,450.00", "status": "pending"},
                    {"id": "req_2", "requester": "Lisa Chen", "type": "Software License Renewal", "date": "Oct 15", "amount": "$420.00", "status": "pending"},
                    {"id": "req_3", "requester": "Sarah Connor", "type": "Hardware Lab Equipment", "date": "Oct 14", "amount": "$2,890.00", "status": "approved"},
                ]
            },
            data_binding_shape="list_records",
            accessibility_role="table",
            example_queries=["Show approval queue", "Pending expense approvals", "Goedkeuringswachtrij voor aanvragen"],
        ))

        # 98. Inline Editable Table
        self.register(UniversalComponentSchema(
            id="inline_editable_table",
            title="Inline Editable Data Table",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Interactive spreadsheet-style data table supporting direct inline cell editing with real-time value validation and save actions.",
            supported_intents=["inline_editable_table", "editable_table", "spreadsheet_grid", "live_table"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["edit_cell", "save_cell"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Editable Record Table"),
                "columns": UniversalPropContract(name="columns", expected_type="list", default=[]),
                "rows": UniversalPropContract(name="rows", expected_type="list", default=[]),
            },
            default_props={
                "title": "Inventory Price & Stock Ledger",
                "columns": [
                    {"key": "sku", "label": "SKU", "editable": False},
                    {"key": "product", "label": "Product Name", "editable": True},
                    {"key": "stock", "label": "Stock Qty", "editable": True},
                    {"key": "unit_price", "label": "Unit Price", "editable": True},
                ],
                "rows": [
                    {"id": "r1", "sku": "SKU-101", "product": "Noise-Cancelling Headphones", "stock": 45, "unit_price": "€ 249.00"},
                    {"id": "r2", "sku": "SKU-102", "product": "Mechanical Keyboard", "stock": 80, "unit_price": "€ 149.00"},
                    {"id": "r3", "sku": "SKU-103", "product": "Ultra-Wide Monitor", "stock": 12, "unit_price": "€ 599.00"},
                ]
            },
            data_binding_shape="list_records",
            accessibility_role="table",
            example_queries=["Editable data table", "Spreadsheet table with inline editing", "Bewerkbare tabel"],
        ))

        # 99. API Key Manager
        self.register(UniversalComponentSchema(
            id="api_key_manager",
            title="SaaS API Key & Secret Manager",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Developer credentials manager displaying masked API keys, creation timestamps, scope permissions, and token revocation actions.",
            supported_intents=["api_key_manager", "api_keys", "developer_tokens", "api_credentials"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["generate_key", "revoke_key", "copy_key"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="API Keys & Access Tokens"),
                "keys": UniversalPropContract(name="keys", expected_type="list", default=[]),
            },
            default_props={
                "title": "Production & Staging API Keys",
                "keys": [
                    {"name": "Production Server Key", "prefix": "acre_live_9a8f...", "created": "2026-08-12", "last_used": "2 mins ago", "scopes": "Read / Write"},
                    {"name": "Staging Sandbox Token", "prefix": "acre_test_4b2c...", "created": "2026-10-01", "last_used": "1 hour ago", "scopes": "Read Only"},
                    {"name": "CI/CD Test Runner", "prefix": "acre_ci_1e0d...", "created": "2026-10-15", "last_used": "Just now", "scopes": "Full Admin"},
                ]
            },
            data_binding_shape="list_records",
            accessibility_role="table",
            example_queries=["Show API keys manager", "Manage developer access tokens", "API sleutel beheer"],
        ))

        # 100. Feature Flag Manager
        self.register(UniversalComponentSchema(
            id="feature_flag_manager",
            title="Feature Flag & Rollout Toggles",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Feature flag management console controlling progressive rollouts, percentage sliders, environment scoping, and instant kill-switches.",
            supported_intents=["feature_flag_manager", "feature_flags", "rollout_toggles", "feature_toggles"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["toggle_flag", "update_rollout"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Feature Toggles"),
                "flags": UniversalPropContract(name="flags", expected_type="list", default=[]),
            },
            default_props={
                "title": "Production Feature Flags",
                "flags": [
                    {"key": "genui_multi_instance", "name": "Multi-Instance SceneGraph", "enabled": True, "rollout_pct": 100, "env": "Production"},
                    {"key": "gemma2_embedding_cache", "name": "Gemma Embedding 2 Vector Cache", "enabled": True, "rollout_pct": 100, "env": "Production"},
                    {"key": "saas_dashboard_layout", "name": "Responsive SaaS Dashboard Grid", "enabled": True, "rollout_pct": 100, "env": "Production"},
                    {"key": "experimental_gdc_repair", "name": "Neural GDC Autonomous Scene Repair", "enabled": False, "rollout_pct": 15, "env": "Staging"},
                ]
            },
            data_binding_shape="list_records",
            accessibility_role="region",
            example_queries=["Feature flags management console", "Toggle feature rollouts", "Feature flags en uitrol schakelaars"],
        ))

        # ═══════════════════════════════════════════════════════════════════
        # UNIVERSAL DIAGRAM ENGINE COMPONENTS (Tier 1 & Tier 2)
        # ═══════════════════════════════════════════════════════════════════

        # 101. Diagram Viewer
        self.register(UniversalComponentSchema(
            id="diagram_viewer",
            title="Diagram Viewer",
            category="visualization",
            family=ComponentFamily.VISUALIZATION,
            semantic_description="Renders declarative Mermaid diagrams (flowcharts, sequence, state, ER, class, Gantt) with pan/zoom and source copying.",
            supported_intents=["diagram_viewer", "diagram", "mermaid_diagram", "architecture_diagram", "system_diagram", "render_diagram"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["copy_code", "zoom_in", "zoom_out", "reset_zoom", "toggle_view"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Workflow & Architecture Diagram"),
                "diagram_type": UniversalPropContract(name="diagram_type", expected_type="str", default="flowchart", allowed_values=["flowchart", "sequence", "state", "er", "gantt", "class", "mindmap"]),
                "mermaid_code": UniversalPropContract(name="mermaid_code", expected_type="str", default="flowchart TD\n    start([Start]) --> step1[Process]\n    step1 --> finish([Finish])"),
                "diagram_model": UniversalPropContract(name="diagram_model", expected_type="dict", default={}),
                "direction": UniversalPropContract(name="direction", expected_type="str", default="TD"),
                "interactive": UniversalPropContract(name="interactive", expected_type="bool", default=True),
            },
            default_props={
                "title": "Workflow & Architecture Diagram",
                "diagram_type": "flowchart",
                "mermaid_code": "flowchart TD\n    start([Start]) --> step1[Process Request]\n    step1 --> dec{Check Valid?}\n    dec -->|Yes| approved[Approved & Processed]\n    dec -->|No| rejected[Rejected / Retry]\n    approved --> finish([Finish])\n    rejected --> finish",
                "diagram_model": {
                    "diagram_type": "flowchart",
                    "direction": "TD",
                    "nodes": [
                        {"id": "start", "label": "Start", "kind": "start", "position": {"x": 250, "y": 30}},
                        {"id": "step1", "label": "Process Request", "kind": "process", "position": {"x": 250, "y": 110}},
                        {"id": "dec", "label": "Check Valid?", "kind": "decision", "position": {"x": 250, "y": 190}},
                        {"id": "approved", "label": "Approved & Processed", "kind": "process", "position": {"x": 120, "y": 280}},
                        {"id": "rejected", "label": "Rejected / Retry", "kind": "process", "position": {"x": 380, "y": 280}},
                        {"id": "finish", "label": "Finish", "kind": "end", "position": {"x": 250, "y": 370}},
                    ],
                    "edges": [
                        {"id": "e1", "source": "start", "target": "step1", "kind": "directed"},
                        {"id": "e2", "source": "step1", "target": "dec", "kind": "directed"},
                        {"id": "e3", "source": "dec", "target": "approved", "kind": "conditional_true", "label": "Yes"},
                        {"id": "e4", "source": "dec", "target": "rejected", "kind": "conditional_false", "label": "No"},
                        {"id": "e5", "source": "approved", "target": "finish", "kind": "directed"},
                        {"id": "e6", "source": "rejected", "target": "finish", "kind": "directed"},
                    ]
                },
                "direction": "TD",
                "interactive": True,
            },
            data_binding_shape="record",
            responsive_behavior="full-width",
            accessibility_role="region",
            example_queries=["Show workflow diagram", "Visualize architecture diagram", "Mermaid stroomdiagram tonen"],
        ))

        # 102. Diagram Editor
        self.register(UniversalComponentSchema(
            id="diagram_editor",
            title="Interactive Diagram Editor",
            category="workflow",
            family=ComponentFamily.WORKFLOW,
            semantic_description="Visual interactive node-edge canvas editor allowing dragging, connecting, and editing diagram nodes with live Mermaid synchronization.",
            supported_intents=["diagram_editor", "edit_diagram", "interactive_graph", "flowchart_editor", "graph_editor"],
            supported_actions=[ActionMode.VIEW, ActionMode.EDIT],
            supported_ui_actions=["add_node", "remove_node", "update_node", "connect_nodes", "disconnect_nodes", "switch_view", "export_code"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Interactive Diagram Editor"),
                "diagram_type": UniversalPropContract(name="diagram_type", expected_type="str", default="flowchart"),
                "diagram_model": UniversalPropContract(name="diagram_model", expected_type="dict", default={}),
                "mermaid_code": UniversalPropContract(name="mermaid_code", expected_type="str", default=""),
                "read_only": UniversalPropContract(name="read_only", expected_type="bool", default=False),
            },
            default_props={
                "title": "Interactive Diagram Editor",
                "diagram_type": "flowchart",
                "diagram_model": {
                    "diagram_type": "flowchart",
                    "direction": "TD",
                    "nodes": [
                        {"id": "start", "label": "Input Data", "kind": "start", "position": {"x": 200, "y": 40}},
                        {"id": "validate", "label": "Validate Schema", "kind": "decision", "position": {"x": 200, "y": 130}},
                        {"id": "save", "label": "Save to DB", "kind": "database", "position": {"x": 200, "y": 230}},
                    ],
                    "edges": [
                        {"id": "e1", "source": "start", "target": "validate", "kind": "directed"},
                        {"id": "e2", "source": "validate", "target": "save", "kind": "conditional_true", "label": "Valid"},
                    ]
                },
                "mermaid_code": "flowchart TD\n    start([Input Data]) --> validate{Validate Schema}\n    validate -->|Valid| save[(Save to DB)]",
                "read_only": False,
            },
            data_binding_shape="record",
            responsive_behavior="full-width",
            accessibility_role="application",
            example_queries=["Edit diagram interactively", "Interactive node graph editor", "Bewerk diagram visueel"],
        ))

        # 103. Flowchart Diagram
        self.register(UniversalComponentSchema(
            id="flowchart_diagram",
            title="Flowchart Diagram",
            category="visualization",
            family=ComponentFamily.VISUALIZATION,
            semantic_description="Specialized flowchart visualization supporting decision logic, algorithmic paths, process steps, and branch loops.",
            supported_intents=["flowchart_diagram", "flowchart", "process_flow", "workflow_diagram", "stroomdiagram", "flow_diagram"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["copy_code", "zoom_in", "zoom_out", "reset_zoom"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Process Flowchart"),
                "mermaid_code": UniversalPropContract(name="mermaid_code", expected_type="str", default="flowchart TD\n    A[Step 1] --> B[Step 2]"),
                "diagram_model": UniversalPropContract(name="diagram_model", expected_type="dict", default={}),
                "direction": UniversalPropContract(name="direction", expected_type="str", default="TD"),
            },
            default_props={
                "title": "Process Flowchart",
                "mermaid_code": "flowchart TD\n    start([Start]) --> check{Inventory Check}\n    check -->|In Stock| ship[Ship Package]\n    check -->|Out of Stock| reorder[Notify Supplier]\n    ship --> finish([Done])\n    reorder --> finish",
                "diagram_model": {},
                "direction": "TD",
            },
            data_binding_shape="record",
            responsive_behavior="full-width",
            accessibility_role="region",
            example_queries=["Create flowchart for order processing", "Workflow steps with decisions", "Stroomdiagram voor bestellingen"],
        ))

        # 104. Sequence Diagram
        self.register(UniversalComponentSchema(
            id="sequence_diagram",
            title="Sequence Diagram",
            category="visualization",
            family=ComponentFamily.VISUALIZATION,
            semantic_description="Actor and service sequence diagram visualizing message passing, asynchronous events, and API request-response lifecycles.",
            supported_intents=["sequence_diagram", "sequence", "message_flow", "api_sequence", "actor_interaction", "sequencediagram"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["copy_code", "zoom_in", "zoom_out"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Service Sequence Diagram"),
                "mermaid_code": UniversalPropContract(name="mermaid_code", expected_type="str", default="sequenceDiagram\n    Alice->>Bob: Hello"),
                "diagram_model": UniversalPropContract(name="diagram_model", expected_type="dict", default={}),
            },
            default_props={
                "title": "Authentication Sequence",
                "mermaid_code": "sequenceDiagram\n    autonumber\n    actor Client as \"User / Client\"\n    participant Auth as \"Auth Gateway\"\n    participant DB as \"User Database\"\n    Client->>Auth: POST /login (credentials)\n    Auth->>DB: Query user hash\n    DB-->>Auth: Record match\n    Auth-->>Client: 200 OK (JWT Token)",
                "diagram_model": {},
            },
            data_binding_shape="record",
            responsive_behavior="full-width",
            accessibility_role="region",
            example_queries=["Sequence diagram of authentication", "Show message flow between client and server", "Sequenzdiagramm für API"],
        ))

        # 105. State Diagram
        self.register(UniversalComponentSchema(
            id="state_diagram",
            title="State Machine Diagram",
            category="visualization",
            family=ComponentFamily.VISUALIZATION,
            semantic_description="State machine and lifecycle diagram depicting states, transitions, guard conditions, and terminal states.",
            supported_intents=["state_diagram", "state_machine", "status_transitions", "lifecycle_diagram", "toestandsdiagram"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["copy_code", "zoom_in", "zoom_out"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="State Machine Lifecycle"),
                "mermaid_code": UniversalPropContract(name="mermaid_code", expected_type="str", default="stateDiagram-v2\n    [*] --> Active\n    Active --> [*]"),
                "diagram_model": UniversalPropContract(name="diagram_model", expected_type="dict", default={}),
            },
            default_props={
                "title": "Order Lifecycle State Machine",
                "mermaid_code": "stateDiagram-v2\n    [*] --> Placed\n    Placed --> Paid: payment_received\n    Placed --> Cancelled: customer_cancel\n    Paid --> Shipped: dispatch\n    Shipped --> Delivered: carrier_confirm\n    Delivered --> [*]\n    Cancelled --> [*]",
                "diagram_model": {},
            },
            data_binding_shape="record",
            responsive_behavior="full-width",
            accessibility_role="region",
            example_queries=["State machine for order status", "Lifecycle transitions diagram", "Toestandsdiagram voor levenscyclus"],
        ))

        # 106. Entity-Relationship Diagram (ERD)
        self.register(UniversalComponentSchema(
            id="er_diagram",
            title="Entity-Relationship Diagram",
            category="visualization",
            family=ComponentFamily.VISUALIZATION,
            semantic_description="Relational data model diagram showing entities, attributes, primary/foreign keys, and 1:1, 1:N, N:M cardinalities.",
            supported_intents=["er_diagram", "entity_relationship", "database_schema", "data_model", "entiteit_relatie", "erd"],
            supported_actions=[ActionMode.VIEW],
            supported_ui_actions=["copy_code", "zoom_in", "zoom_out"],
            props={
                "title": UniversalPropContract(name="title", expected_type="str", default="Database Entity-Relationship"),
                "mermaid_code": UniversalPropContract(name="mermaid_code", expected_type="str", default="erDiagram\n    USER ||--o{ ORDER : places"),
                "diagram_model": UniversalPropContract(name="diagram_model", expected_type="dict", default={}),
            },
            default_props={
                "title": "E-Commerce Database Schema",
                "mermaid_code": "erDiagram\n    CUSTOMER ||--o{ ORDER : places\n    ORDER ||--|{ LINE_ITEM : contains\n    PRODUCT ||--o{ LINE_ITEM : includes\n    CUSTOMER {\n        string id PK\n        string name\n        string email\n    }\n    ORDER {\n        string order_id PK\n        string customer_id FK\n        float total\n    }",
                "diagram_model": {},
            },
            data_binding_shape="record",
            responsive_behavior="full-width",
            accessibility_role="region",
            example_queries=["Entity relationship diagram for database", "ERD of customers and orders", "Database schema relaties visualiseren"],
        ))

UNIVERSAL_COMPONENT_REGISTRY = UniversalComponentRegistry()
