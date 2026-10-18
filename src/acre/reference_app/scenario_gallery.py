"""Scenario Gallery for ACRE Generative UI Reference Application (v7.0-GA).

Curates 30 diverse, fully runnable end-to-end scenarios covering:
- Single component generation
- Multi-component composite screens
- Visualizations & data tables
- Productivity & task management
- E-commerce & financial ledgers
- Forms, inputs, and multi-step wizards
- Multilingual prompts (EN, NL, DE, FR, ZH)
- Conversational corrections
- Zero-parser unseen domain schemas
- Multi-instance SaaS dashboards and productivity workspaces
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ReferenceScenario:
    """A runnable scenario definition for the gallery."""
    id: str
    title: str
    category: str
    language: str
    prompt: str
    description: str
    expected_components: List[str]
    correction_prompt: Optional[str] = None
    expected_patched_components: Optional[List[str]] = None


REFERENCE_SCENARIOS: List[ReferenceScenario] = [
    ReferenceScenario(
        id="scen_task_single",
        title="Daily Tasks & Priorities",
        category="productivity",
        language="en",
        prompt="Show my tasks for today",
        description="Renders an interactive task checklist with priorities, due times, and item completion toggles.",
        expected_components=["task_list"],
    ),
    ReferenceScenario(
        id="scen_checklist_groceries",
        title="Grocery Checklist (Dutch)",
        category="productivity",
        language="nl",
        prompt="Maak een boodschappenlijst met melk, brood en eieren",
        description="Extracts checklist items and initializes an interactive grocery checklist.",
        expected_components=["interactive_checklist"],
    ),
    ReferenceScenario(
        id="scen_calendar_event",
        title="Schedule Meeting with Sarah",
        category="productivity",
        language="en",
        prompt="Schedule meeting with Sarah on Friday at 14:00",
        description="Binds meeting attendee, weekday, and time into a calendar event card.",
        expected_components=["calendar_event_card"],
    ),
    ReferenceScenario(
        id="scen_meeting_reminder",
        title="Meeting & Reminder (French)",
        category="productivity",
        language="fr",
        prompt="Réunion avec Jean à 14:00 et rappelle-moi 15 minutes avant",
        description="Binds both calendar event and relative offset reminder in French.",
        expected_components=["calendar_event_card", "reminder_card"],
    ),
    ReferenceScenario(
        id="scen_kpi_single",
        title="October Revenue Metric",
        category="analytics",
        language="en",
        prompt="Show my revenue for October",
        description="Displays revenue KPI with trend indicators and percentage delta.",
        expected_components=["kpi_card"],
    ),
    ReferenceScenario(
        id="scen_kpi_comparison",
        title="Turnover Comparison (Dutch)",
        category="analytics",
        language="nl",
        prompt="Toon mijn omzet van deze maand en vergelijk die met vorige maand",
        description="Composes a revenue KPI card and a reactive period comparison card linked by data flow.",
        expected_components=["kpi_card", "comparison_card"],
    ),
    ReferenceScenario(
        id="scen_multi_component_triad",
        title="Full Productivity & Finance Dashboard",
        category="composition",
        language="en",
        prompt="Show my tasks for today, add a calendar preview for tomorrow, and display a breakdown of my monthly expenses.",
        description="Composes a three-part multi-component layout grouping tasks, calendar, and expense breakdown.",
        expected_components=["task_list", "calendar_day_view", "expense_breakdown"],
    ),
    ReferenceScenario(
        id="scen_bar_chart",
        title="Cloud Infrastructure Spend Bar Chart",
        category="visualization",
        language="en",
        prompt="Bar chart of cloud spend by category",
        description="Renders a categorical bar chart comparing compute, storage, and networking costs.",
        expected_components=["bar_chart"],
    ),
    ReferenceScenario(
        id="scen_line_chart_trend",
        title="Weekly Active Users Trend Line",
        category="visualization",
        language="en",
        prompt="Show weekly active users as a trend line chart",
        description="Renders a continuous time-series line chart with interactive data points.",
        expected_components=["line_chart"],
    ),
    ReferenceScenario(
        id="scen_donut_chart",
        title="Departmental Expense Donut Chart",
        category="visualization",
        language="en",
        prompt="Donut chart of department expense distribution",
        description="Renders a proportional donut chart with segment percentages and legend.",
        expected_components=["donut_chart"],
    ),
    ReferenceScenario(
        id="scen_data_table",
        title="Client Accounts Data Table",
        category="visualization",
        language="en",
        prompt="Show data table of active client accounts",
        description="Renders a full data table supporting column sorting, search filtering, and pagination.",
        expected_components=["data_table"],
    ),
    ReferenceScenario(
        id="scen_budget_tracker",
        title="Quarterly R&D Budget Tracker",
        category="commerce",
        language="en",
        prompt="Track monthly R&D budget allowance",
        description="Renders a budget progress bar displaying allocated funds, spend to date, and remaining buffer.",
        expected_components=["budget_tracker"],
    ),
    ReferenceScenario(
        id="scen_invoice_preview",
        title="Client Invoice Preview",
        category="commerce",
        language="en",
        prompt="Show billing invoice preview for Enterprise Corp",
        description="Displays formal invoice preview with itemized consulting hours, rates, and total balance.",
        expected_components=["invoice_preview"],
    ),
    ReferenceScenario(
        id="scen_transactions",
        title="Recent Account Transactions",
        category="commerce",
        language="en",
        prompt="Display recent bank transactions and payments",
        description="Renders a ledger of merchant debit and credit transactions with settlement status.",
        expected_components=["transaction_list"],
    ),
    ReferenceScenario(
        id="scen_product_showcase",
        title="Product Presentation Card",
        category="commerce",
        language="en",
        prompt="Show product card for wireless headphones",
        description="Renders an e-commerce product card with price, star ratings, and add-to-cart action.",
        expected_components=["product_card"],
    ),
    ReferenceScenario(
        id="scen_shopping_cart",
        title="Interactive Shopping Cart",
        category="commerce",
        language="en",
        prompt="Show my shopping cart with checkout",
        description="Renders an interactive shopping cart with quantity adjustment steppers and live total recalculation.",
        expected_components=["shopping_cart"],
    ),
    ReferenceScenario(
        id="scen_pricing_comparison",
        title="Subscription Pricing Tiers",
        category="commerce",
        language="en",
        prompt="Compare subscription pricing plans",
        description="Renders tiered pricing cards (Free, Team, Enterprise) with feature matrices.",
        expected_components=["pricing_comparison"],
    ),
    ReferenceScenario(
        id="scen_input_form",
        title="Support Ticket Submission Form",
        category="forms",
        language="en",
        prompt="Create input form for support ticket",
        description="Renders a grouped input form container with subject, priority select, and comments area.",
        expected_components=["form_container"],
    ),
    ReferenceScenario(
        id="scen_kanban_board",
        title="Agile Sprint Kanban Board",
        category="productivity",
        language="en",
        prompt="Show agile sprint kanban board",
        description="Renders a multi-column Kanban board with To Do, In Progress, and Done lanes.",
        expected_components=["kanban_board"],
    ),
    ReferenceScenario(
        id="scen_timeline_roadmap",
        title="Release Roadmap Timeline",
        category="information",
        language="en",
        prompt="Show project timeline for release roadmap",
        description="Renders chronological milestone events with completion badges.",
        expected_components=["timeline_card"],
    ),
    ReferenceScenario(
        id="scen_stepper_workflow",
        title="Multi-Step Workflow Stepper",
        category="information",
        language="en",
        prompt="Show workflow steps for architecture certification",
        description="Renders an interactive stepper showing active and finished pipeline stages.",
        expected_components=["stepper_card"],
    ),
    ReferenceScenario(
        id="scen_onboarding_wizard",
        title="Client Onboarding Wizard",
        category="workflow",
        language="en",
        prompt="Create setup wizard for onboarding",
        description="Renders a multi-step guided wizard with Next and Back step navigation controls.",
        expected_components=["wizard_form"],
    ),
    ReferenceScenario(
        id="scen_status_monitor",
        title="System Health & Uptime Monitor",
        category="workflow",
        language="en",
        prompt="Show system health monitor and uptime",
        description="Displays real-time operational status for embedding router, grounder, and scene validator.",
        expected_components=["status_monitor"],
    ),
    ReferenceScenario(
        id="scen_multilingual_german",
        title="Schedule & Tasks (German)",
        category="multilingual",
        language="de",
        prompt="Zeige meine Aufgaben für heute und den Terminplan für morgen",
        description="Decomposes German multi-intent request into task list and calendar schedule.",
        expected_components=["task_list", "calendar_day_view"],
    ),
    ReferenceScenario(
        id="scen_multilingual_chinese",
        title="Tasks & Agenda (Chinese)",
        category="multilingual",
        language="zh",
        prompt="显示今天的待办任务和明天的日程安排",
        description="Extracts Chinese tasks and calendar agenda without language-specific parsers.",
        expected_components=["task_list", "calendar_day_view"],
    ),
    ReferenceScenario(
        id="scen_conversational_correction",
        title="Conversational Attendee Swap",
        category="conversation",
        language="en",
        prompt="Schedule meeting with Bob at 10:00 on Friday",
        description="Demonstrates non-destructive conversational slot modification via IncrementalGraphPatcher.",
        expected_components=["calendar_event_card"],
        correction_prompt="Actually change attendee from Bob to Alice",
        expected_patched_components=["calendar_event_card"],
    ),
    ReferenceScenario(
        id="scen_unseen_thermostat",
        title="Smart Thermostat (IoT Unseen Schema)",
        category="extensibility",
        language="en",
        prompt="Set thermostat to 21 degrees in living room",
        description="Demonstrates zero-parser extensibility on IoT climate control schema.",
        expected_components=["smart_thermostat_card"],
    ),
    ReferenceScenario(
        id="scen_unseen_car_rental",
        title="Car Rental Booking (Mobility Unseen Schema)",
        category="extensibility",
        language="en",
        prompt="Rent an SUV from Amsterdam for 3 days",
        description="Demonstrates zero-parser extensibility on vehicle hire booking schema.",
        expected_components=["car_rental_card"],
    ),
    ReferenceScenario(
        id="scen_saas_executive_dashboard",
        title="Executive SaaS Multi-Instance Dashboard",
        category="dashboard",
        language="en",
        prompt="Create an executive SaaS dashboard with 4 KPI cards (revenue, active users, new customers, sales), 3 charts (sales bar chart, traffic line chart, conversion donut chart), an orders data table, and a date range filter for the last 30 days",
        description="Generates a full SaaS dashboard with 4 distinct KPI instances, 3 visualization charts, data table, and reactive date range picker with DATA_FLOW_TO edges.",
        expected_components=["kpi_card", "bar_chart", "line_chart", "donut_chart", "data_table", "date_range_picker"],
        correction_prompt="Make the sales chart an area chart instead and remove the donut chart",
        expected_patched_components=["kpi_card", "area_chart", "line_chart", "data_table", "date_range_picker"],
    ),
    ReferenceScenario(
        id="scen_multi_timer_workspace",
        title="Multi-Timer Productivity Workspace",
        category="productivity",
        language="en",
        prompt="Set a 25 minute pomodoro focus timer, a 5 minute break timer, and a 10 minute sprint timer",
        description="Generates three independent countdown timer instances with isolated state, durations (1500s, 300s, 600s), and separate control lifecycles.",
        expected_components=["countdown_timer"],
    ),
    ReferenceScenario(
        id="scen_diagram_flowchart",
        title="Order Processing & Inventory Flowchart",
        category="visualization",
        language="en",
        prompt="Create a flowchart for order processing with inventory check and shipping",
        description="Compiles natural-language process steps, decisions, and outcomes into a clean deterministic Mermaid flowchart.",
        expected_components=["flowchart_diagram"],
        correction_prompt="Add quality inspection between inventory check and shipping",
        expected_patched_components=["flowchart_diagram"],
    ),
    ReferenceScenario(
        id="scen_diagram_sequence",
        title="OAuth2 Authentication Sequence Diagram",
        category="visualization",
        language="en",
        prompt="Sequence diagram for user authentication between Client, Auth Server and Database",
        description="Generates a sequence diagram modeling participants, synchronous requests, and asynchronous replies.",
        expected_components=["sequence_diagram"],
    ),
    ReferenceScenario(
        id="scen_diagram_state",
        title="Order Lifecycle State Machine",
        category="visualization",
        language="nl",
        prompt="Toestandsdiagram voor orderstatus van geplaatst naar betaald, verzonden en bezorgd",
        description="Multilingual state machine diagram generation modeling states, initial/terminal states, and transitions.",
        expected_components=["state_diagram"],
    ),
    ReferenceScenario(
        id="scen_diagram_editor",
        title="Interactive Graph Canvas & Flowchart Editor",
        category="workflow",
        language="en",
        prompt="Interactive diagram editor for data pipelines",
        description="Renders a visual interactive node-edge canvas editor allowing dragging, connecting, and editing diagram nodes with live Mermaid synchronization.",
        expected_components=["diagram_editor"],
    ),
]
