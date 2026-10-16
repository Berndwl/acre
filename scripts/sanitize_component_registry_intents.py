"""Sanitizes all supported_intents in component_registry.py to pure canonical ASCII snake_case tokens.

Completely strips foreign-language translations (German, Dutch, French, Spanish, Chinese)
from the schema definitions.
"""

from __future__ import annotations

import re

CANONICAL_INTENTS_MAP = {
    "text_block": ["text_block", "text", "paragraph", "description", "note_text"],
    "rich_text": ["rich_text", "markdown", "formatted_text", "article", "document_text"],
    "heading_card": ["heading_card", "heading", "title", "section_header", "headline"],
    "callout_card": ["callout_card", "callout", "alert", "banner", "notice"],
    "info_card": ["info_card", "card", "feature_card"],
    "accordion_card": ["accordion_card", "accordion", "collapsible", "faq", "expandable"],
    "tabs_card": ["tabs_card", "tabs", "tab_panel", "tabbed_view"],
    "timeline_card": ["timeline_card", "timeline", "milestones", "history", "chronology"],
    "stepper_card": ["stepper_card", "stepper", "workflow_steps", "steps"],
    "key_value_details": ["key_value_details", "key_value", "details", "attributes", "specs"],
    "kpi_card": ["kpi_card", "kpi", "metric", "revenue", "sales", "churn"],
    "comparison_card": ["comparison_card", "compare", "comparison"],
    "line_chart": ["line_chart", "trend_line", "time_series_chart"],
    "bar_chart": ["bar_chart", "column_chart", "histogram"],
    "area_chart": ["area_chart", "shaded_chart", "cumulative_trend"],
    "donut_chart": ["donut_chart", "pie_chart"],
    "scatter_plot": ["scatter_plot", "correlation"],
    "progress_indicator": ["progress_indicator", "progress", "completion_bar"],
    "gauge_card": ["gauge_card", "gauge", "meter", "meter_card"],
    "data_table": ["data_table", "table", "grid"],
    "text_input": ["text_input", "input", "textfield"],
    "multiline_input": ["multiline_input", "textarea", "multiline", "comments_input"],
    "number_input": ["number_input", "stepper_input", "numeric_field"],
    "date_picker": ["date_picker", "select_date"],
    "time_picker": ["time_picker", "select_time"],
    "dropdown_select": ["dropdown_select", "dropdown", "select"],
    "multi_select": ["multi_select", "tags_input"],
    "checkbox_group": ["checkbox_group", "checkboxes"],
    "radio_group": ["radio_group", "radio_buttons"],
    "form_container": ["form_container", "form", "input_form"],
    "task_list": ["task_list", "tasks", "todo_list"],
    "interactive_checklist": ["interactive_checklist", "checklist", "groceries_list"],
    "calendar_month_view": ["calendar_month_view", "calendar_month", "month_view"],
    "calendar_day_view": ["calendar_day_view", "calendar_day", "day_view", "day_schedule", "daily_agenda", "calendar_preview"],
    "calendar_event_card": ["calendar_event_card", "calendar_event", "event", "meeting", "appointment"],
    "reminder_card": ["reminder_card", "reminder"],
    "kanban_board": ["kanban_board", "kanban", "scrum_board", "board"],
    "notes_editor": ["notes_editor", "notes", "scratchpad", "memo"],
    "search_results": ["search_results", "search", "query_results"],
    "filter_bar": ["filter_bar", "filter", "facets"],
    "product_card": ["product_card", "product", "item_card"],
    "product_comparison": ["product_comparison", "compare_products"],
    "shopping_cart": ["shopping_cart", "cart"],
    "transaction_list": ["transaction_list", "transactions", "bank_transactions"],
    "expense_breakdown": ["expense_breakdown", "expenses", "expense_split"],
    "budget_tracker": ["budget_tracker", "budget", "track_budget"],
    "invoice_preview": ["invoice_preview", "invoice", "bill_preview"],
    "pricing_comparison": ["pricing_comparison", "pricing", "pricing_plans", "subscription_plans"],
    "confirmation_dialog": ["confirmation_dialog", "confirm", "confirmation"],
    "action_menu": ["action_menu", "commands"],
    "notification_center": ["notification_center", "notifications"],
    "file_list": ["file_list", "files", "attachments"],
    "file_upload": ["file_upload", "upload"],
    "activity_feed": ["activity_feed", "activity", "audit_log"],
    "status_monitor": ["status_monitor", "status", "health_check", "system_health", "uptime", "system_monitor"],
    "wizard_form": ["wizard_form", "wizard", "multi_step", "onboarding_wizard"],
    "document_preview": ["document_preview", "document", "doc_preview", "pdf_viewer"],
    "profile_card": ["profile_card", "profile", "user_card"],
    "contact_list": ["contact_list", "contacts", "directory"],
    "schedule_agenda_overview": ["schedule_agenda_overview", "schedule", "agenda_overview", "daily_schedule"],
}


def main():
    file_path = "src/acre/reference_app/component_registry.py"
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Pattern to find each schema instantiation:
    # id="...", ... supported_intents=[...]
    # We replace supported_intents=[...] for each schema
    pattern = re.compile(r'(id="([^"]+)",[\s\S]*?supported_intents=\[)([^\]]+)(\])')

    def replace_intents(match):
        prefix = match.group(1)
        schema_id = match.group(2)
        suffix = match.group(4)
        if schema_id in CANONICAL_INTENTS_MAP:
            clean_list = CANONICAL_INTENTS_MAP[schema_id]
            clean_str = ", ".join(f'"{token}"' for token in clean_list)
            return f"{prefix}{clean_str}{suffix}"
        return match.group(0)

    new_content, count = pattern.subn(replace_intents, content)
    print(f"Substituted supported_intents across {count} schemas in {file_path}")

    with open(file_path, "w", encoding="utf-8") as f:
        f.write(new_content)

    print("Successfully wrote sanitized component_registry.py!")


if __name__ == "__main__":
    main()
