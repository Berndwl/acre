# GenUI live audit: expected vs actual

Server: http://127.0.0.1:8000; UTC: 2026-10-20T08:20:34.947557+00:00

Gallery checks only measure exact component selection; acceptance checks also measure explicit content. No aggregate claim of general accuracy.

```json
{
  "acceptance": {
    "total": 30,
    "selection_pass": 6,
    "required_components_present": 30,
    "all_pass": 3,
    "content_pass": 6,
    "content_total": 29
  },
  "catalog_selection_only": {
    "total": 106,
    "selection_pass": 49,
    "required_components_present": 65,
    "all_pass": 49,
    "content_pass": 0,
    "content_total": 0
  },
  "gallery_selection_only": {
    "total": 34,
    "selection_pass": 27,
    "required_components_present": 34,
    "all_pass": 27,
    "content_pass": 0,
    "content_total": 0
  },
  "patch": {
    "total": 2,
    "selection_pass": 2,
    "required_components_present": 2,
    "all_pass": 0,
    "content_pass": 0,
    "content_total": 2
  }
}
```

Changing bezorgd to vermist changes diagram nodes/edges: **False**.

| ID | Prompt | Expected | Actual | Selection | Content |
|---|---|---|---|---|---|
| state_nl_delivered | Maak een Toestandsdiagram voor orderstatus van geplaatst naar betaald, verzonden en bezorgd | ['state_diagram']; ['geplaatst', 'betaald', 'verzonden', 'bezorgd'] | ['progress_indicator', 'inventory_reorder_card', 'notification_center', 'state_diagram'] | FAIL | exact_labels_in_order: FAIL |
| state_nl_lost | Maak een Toestandsdiagram voor orderstatus van geplaatst naar betaald, verzonden en vermist | ['state_diagram']; ['geplaatst', 'betaald', 'verzonden', 'vermist'] | ['progress_indicator', 'inventory_reorder_card', 'state_diagram'] | FAIL | exact_labels_in_order: FAIL |
| state_en_lost | Create a state diagram for order status from placed to paid, shipped and lost | ['state_diagram']; ['placed', 'paid', 'shipped', 'lost'] | ['inventory_reorder_card', 'state_diagram'] | FAIL | exact_labels_in_order: FAIL |
| state_commas | State diagram: placed, paid, shipped, lost | ['state_diagram']; ['placed', 'paid', 'shipped', 'lost'] | ['inventory_reorder_card', 'state_diagram'] | FAIL | exact_labels_in_order: FAIL |
| state_arrows | State diagram: placed -> paid -> shipped -> lost | ['state_diagram']; ['placed', 'paid', 'shipped', 'lost'] | ['state_diagram'] | PASS | exact_labels_in_order: FAIL |
| state_two | State diagram: open, closed | ['state_diagram']; ['open', 'closed'] | ['stepper_card', 'state_diagram'] | FAIL | exact_labels_in_order: FAIL |
| state_six | State diagram: alpha, beta, gamma, delta, epsilon, zeta | ['state_diagram']; ['alpha', 'beta', 'gamma', 'delta', 'epsilon', 'zeta'] | ['gauge_card', 'state_diagram'] | FAIL | exact_labels_in_order: FAIL |
| state_seven | State diagram: alpha, beta, gamma, delta, epsilon, zeta, eta | ['state_diagram']; ['alpha', 'beta', 'gamma', 'delta', 'epsilon', 'zeta', 'eta'] | ['gauge_card', 'state_diagram'] | FAIL | exact_labels_in_order: FAIL |
| state_unseen | Toestandsdiagram voor een raket: assemblage, inspectie, lancering, baanvlucht, terugkeer | ['state_diagram']; ['assemblage', 'inspectie', 'lancering', 'baanvlucht', 'terugkeer'] | ['document_preview', 'rich_text', 'inventory_reorder_card', 'state_diagram'] | FAIL | exact_labels_in_order: FAIL |
| state_de | Erstelle ein Zustandsdiagramm: bestellt, bezahlt, versendet, verloren | ['state_diagram']; ['bestellt', 'bezahlt', 'versendet', 'verloren'] | ['stepper_card', 'inventory_reorder_card', 'state_diagram'] | FAIL | exact_labels_in_order: FAIL |
| state_explicit | State diagram with states alpha, beta, gamma, omega | ['state_diagram']; ['alpha', 'beta', 'gamma', 'omega'] | ['gauge_card', 'state_diagram'] | FAIL | exact_labels_in_order: FAIL |
| state_branch | State diagram: New -> Paid; Paid -> Shipped; Shipped -> Delivered; Shipped -> Lost | ['state_diagram']; ['new', 'paid', 'shipped', 'delivered', 'lost'] | ['state_diagram'] | PASS | exact_labels_in_order: FAIL |
| state_cycle | State diagram: Idle -> Running; Running -> Failed; Failed -> Running | ['state_diagram']; ['idle', 'running', 'failed'] | ['state_diagram'] | PASS | exact_labels_in_order: FAIL |
| sequence_two | Sequence diagram between Alice and Bob | ['sequence_diagram']; ['alice', 'bob'] | ['calendar_event_card', 'text_input', 'sequence_diagram'] | FAIL | exact_labels_in_order: PASS |
| sequence_three | Sequence diagram between Webshop, Payment Gateway and Warehouse | ['sequence_diagram']; ['webshop', 'payment gateway', 'warehouse'] | ['inventory_reorder_card', 'sequence_diagram'] | FAIL | exact_labels_in_order: FAIL |
| sequence_messages | Sequence diagram between Alice and Bob: Alice sends Ping to Bob, Bob replies Pong to Alice | ['sequence_diagram']; ['Ping', 'Pong'] | ['calendar_event_card', 'sequence_diagram'] | FAIL | explicit_values_bound: FAIL |
| er_unseen | ER diagram for Library, Book and Borrower; Library has many Books; Borrower borrows Books | ['er_diagram']; ['library', 'book', 'borrower'] | ['data_table', 'key_value_details', 'er_diagram'] | FAIL | exact_labels_in_order: FAIL |
| flow_steps | Create a flowchart for onboarding: register, verify email, activate account | ['flowchart_diagram']; ['register', 'verify email', 'activate account'] | ['wizard_form', 'flowchart_diagram'] | FAIL | exact_labels_in_order: FAIL |
| bar_nl | Maak een staafdiagram met omzet: Noord 10, Zuid 20, West 30 | ['bar_chart']; ['Noord', 'Zuid', 'West', 10, 20, 30] | ['kpi_card', 'line_chart', 'bar_chart', 'donut_chart'] | FAIL | explicit_values_bound: FAIL |
| bar_en | Bar chart with revenue: North 10, South 20, West 30 | ['bar_chart']; ['North', 'South', 'West', 10, 20, 30] | ['kpi_card', 'line_chart', 'bar_chart', 'donut_chart'] | FAIL | explicit_values_bound: FAIL |
| line_custom | Line chart of temperature: Monday 12, Tuesday 18, Wednesday 9 | ['line_chart']; ['Monday', 'Tuesday', 'Wednesday', 12, 18, 9] | ['kpi_card', 'line_chart', 'bar_chart', 'calendar_day_view', 'donut_chart'] | FAIL | explicit_values_bound: FAIL |
| kpi_value | Toon een KPI met omzet 12345 euro | ['kpi_card']; [12345] | ['kpi_card'] | PASS | explicit_values_bound: PASS |
| tasks_nl | Maak een takenlijst met bel klant, stuur factuur en controleer voorraad | ['task_list']; ['bel klant', 'stuur factuur', 'controleer voorraad'] | ['task_list', 'invoice_preview', 'inventory_reorder_card'] | FAIL | explicit_values_bound: PASS |
| tasks_en | Create a task list: call customer, send invoice, check stock | ['task_list']; ['call customer', 'send invoice', 'check stock'] | ['task_list', 'invoice_preview', 'inventory_reorder_card'] | FAIL | explicit_values_bound: PASS |
| checklist | Maak een boodschappen checklist met appels, peren en rijst | ['interactive_checklist']; ['appels', 'peren', 'rijst'] | ['interactive_checklist', 'pricing_comparison'] | FAIL | explicit_values_bound: PASS |
| kanban | Create a kanban board with columns Backlog, Doing and Released | ['kanban_board']; ['Backlog', 'Doing', 'Released'] | ['kanban_board', 'action_menu', 'rich_text'] | FAIL | explicit_values_bound: FAIL |
| table | Maak een datatabel met kolommen naam en score: Ada 7, Bob 9 | ['data_table']; ['Ada', 'Bob', 7, 9] | ['calendar_event_card', 'data_table'] | FAIL | explicit_values_bound: FAIL |
| timers_two | Maak twee timers: thee 3 minuten en oven 20 minuten | ['countdown_timer']; [180, 1200] | ['countdown_timer', 'countdown_timer'] | PASS | explicit_values_bound: PASS, instance_count: PASS |
| multi_explicit | Show a bar chart and a task list | ['bar_chart', 'task_list']; selection only | ['task_list', 'bar_chart'] | PASS | not tested |
| chart_collision | Maak een cirkeldiagram voor uitgaven: huur 700, eten 200, vervoer 100 | ['donut_chart']; ['huur', 'eten', 'vervoer', 700, 200, 100] | ['budget_tracker', 'donut_chart', 'number_input', 'diagram_viewer'] | FAIL | explicit_values_bound: FAIL |
| gallery_scen_task_single | Show my tasks for today | ['task_list']; selection only | ['task_list'] | PASS | not tested |
| gallery_scen_checklist_groceries | Maak een boodschappenlijst met melk, brood en eieren | ['interactive_checklist']; selection only | ['interactive_checklist'] | PASS | not tested |
| gallery_scen_calendar_event | Schedule meeting with Sarah on Friday at 14:00 | ['calendar_event_card']; selection only | ['calendar_event_card'] | PASS | not tested |
| gallery_scen_meeting_reminder | Réunion avec Jean à 14:00 et rappelle-moi 15 minutes avant | ['calendar_event_card', 'reminder_card']; selection only | ['calendar_event_card', 'reminder_card'] | PASS | not tested |
| gallery_scen_kpi_single | Show my revenue for October | ['kpi_card']; selection only | ['kpi_card'] | PASS | not tested |
| gallery_scen_kpi_comparison | Toon mijn omzet van deze maand en vergelijk die met vorige maand | ['kpi_card', 'comparison_card']; selection only | ['comparison_card', 'kpi_card'] | PASS | not tested |
| gallery_scen_multi_component_triad | Show my tasks for today, add a calendar preview for tomorrow, and display a breakdown of my monthly expenses. | ['task_list', 'calendar_day_view', 'expense_breakdown']; selection only | ['task_list', 'expense_breakdown', 'calendar_day_view'] | PASS | not tested |
| gallery_scen_bar_chart | Bar chart of cloud spend by category | ['bar_chart']; selection only | ['bar_chart'] | PASS | not tested |
| gallery_scen_line_chart_trend | Show weekly active users as a trend line chart | ['line_chart']; selection only | ['kpi_card', 'line_chart', 'bar_chart', 'donut_chart'] | FAIL | not tested |
| gallery_scen_donut_chart | Donut chart of department expense distribution | ['donut_chart']; selection only | ['donut_chart'] | PASS | not tested |
| gallery_scen_data_table | Show data table of active client accounts | ['data_table']; selection only | ['data_table'] | PASS | not tested |
| gallery_scen_budget_tracker | Track monthly R&D budget allowance | ['budget_tracker']; selection only | ['budget_tracker'] | PASS | not tested |
| gallery_scen_invoice_preview | Show billing invoice preview for Enterprise Corp | ['invoice_preview']; selection only | ['invoice_preview'] | PASS | not tested |
| gallery_scen_transactions | Display recent bank transactions and payments | ['transaction_list']; selection only | ['transaction_list'] | PASS | not tested |
| gallery_scen_product_showcase | Show product card for wireless headphones | ['product_card']; selection only | ['product_card'] | PASS | not tested |
| gallery_scen_shopping_cart | Show my shopping cart with checkout | ['shopping_cart']; selection only | ['shopping_cart'] | PASS | not tested |
| gallery_scen_pricing_comparison | Compare subscription pricing plans | ['pricing_comparison']; selection only | ['pricing_comparison'] | PASS | not tested |
| gallery_scen_input_form | Create input form for support ticket | ['form_container']; selection only | ['kpi_card', 'form_container'] | FAIL | not tested |
| gallery_scen_kanban_board | Show agile sprint kanban board | ['kanban_board']; selection only | ['kanban_board'] | PASS | not tested |
| gallery_scen_timeline_roadmap | Show project timeline for release roadmap | ['timeline_card']; selection only | ['timeline_card'] | PASS | not tested |
| gallery_scen_stepper_workflow | Show workflow steps for architecture certification | ['stepper_card']; selection only | ['stepper_card'] | PASS | not tested |
| gallery_scen_onboarding_wizard | Create setup wizard for onboarding | ['wizard_form']; selection only | ['wizard_form'] | PASS | not tested |
| gallery_scen_status_monitor | Show system health monitor and uptime | ['status_monitor']; selection only | ['status_monitor'] | PASS | not tested |
| gallery_scen_multilingual_german | Zeige meine Aufgaben für heute und den Terminplan für morgen | ['task_list', 'calendar_day_view']; selection only | ['task_list', 'calendar_day_view'] | PASS | not tested |
| gallery_scen_multilingual_chinese | 显示今天的待办任务和明天的日程安排 | ['task_list', 'calendar_day_view']; selection only | ['task_list', 'calendar_day_view'] | PASS | not tested |
| gallery_scen_conversational_correction | Schedule meeting with Bob at 10:00 on Friday | ['calendar_event_card']; selection only | ['calendar_event_card'] | PASS | not tested |
| gallery_scen_unseen_thermostat | Set thermostat to 21 degrees in living room | ['smart_thermostat_card']; selection only | ['smart_thermostat_card'] | PASS | not tested |
| gallery_scen_unseen_car_rental | Rent an SUV from Amsterdam for 3 days | ['car_rental_card']; selection only | ['car_rental_card'] | PASS | not tested |
| gallery_scen_saas_executive_dashboard | Create an executive SaaS dashboard with 4 KPI cards (revenue, active users, new customers, sales), 3 charts (sales bar chart, traffic line chart, conversion donut chart), an orders data table, and a date range filter for the last 30 days | ['kpi_card', 'bar_chart', 'line_chart', 'donut_chart', 'data_table', 'date_range_picker']; selection only | ['sidebar_navigation', 'date_range_picker', 'kpi_card', 'kpi_card', 'kpi_card', 'kpi_card', 'bar_chart', 'line_chart', 'donut_chart', 'data_table', 'activity_feed'] | FAIL | not tested |
| gallery_scen_multi_timer_workspace | Set a 25 minute pomodoro focus timer, a 5 minute break timer, and a 10 minute sprint timer | ['countdown_timer']; selection only | ['countdown_timer', 'countdown_timer', 'countdown_timer'] | PASS | not tested |
| gallery_scen_diagram_flowchart | Create a flowchart for order processing with inventory check and shipping | ['flowchart_diagram']; selection only | ['inventory_reorder_card', 'flowchart_diagram'] | FAIL | not tested |
| gallery_scen_diagram_sequence | Sequence diagram for user authentication between Client, Auth Server and Database | ['sequence_diagram']; selection only | ['data_table', 'sequence_diagram'] | FAIL | not tested |
| gallery_scen_diagram_state | Toestandsdiagram voor orderstatus van geplaatst naar betaald, verzonden en bezorgd | ['state_diagram']; selection only | ['inventory_reorder_card', 'notification_center', 'state_diagram'] | FAIL | not tested |
| gallery_scen_diagram_editor | Interactive diagram editor for data pipelines | ['diagram_editor']; selection only | ['data_table', 'diagram_editor'] | FAIL | not tested |
| catalog_text_block | Show descriptive text | ['text_block']; selection only | ['text_block'] | PASS | not tested |
| catalog_rich_text | Show the formatted release notes in markdown | ['rich_text']; selection only | ['rich_text'] | PASS | not tested |
| catalog_heading_card | Add heading 'Executive Summary' | ['heading_card']; selection only | ['heading_card'] | PASS | not tested |
| catalog_callout_card | Show warning banner about network maintenance | ['callout_card']; selection only | ['callout_card'] | PASS | not tested |
| catalog_info_card | Show card for security policy | ['info_card']; selection only | ['info_card'] | PASS | not tested |
| catalog_accordion_card | Show FAQ accordion | ['accordion_card']; selection only | ['accordion_card'] | PASS | not tested |
| catalog_tabs_card | Show tabbed view with Overview, Metrics and Logs | ['tabs_card']; selection only | ['tabs_card', 'kpi_card', 'transaction_list'] | FAIL | not tested |
| catalog_timeline_card | Show project timeline | ['timeline_card']; selection only | ['timeline_card'] | PASS | not tested |
| catalog_stepper_card | Show workflow steps | ['stepper_card']; selection only | ['stepper_card'] | PASS | not tested |
| catalog_key_value_details | Show system details and properties | ['key_value_details']; selection only | ['key_value_details'] | PASS | not tested |
| catalog_kpi_card | Show my revenue for October | ['kpi_card']; selection only | ['kpi_card'] | PASS | not tested |
| catalog_comparison_card | Compare Q3 revenue with Q2 | ['comparison_card']; selection only | ['kpi_card', 'comparison_card'] | FAIL | not tested |
| catalog_line_chart | Show user trend line chart | ['line_chart']; selection only | ['line_chart'] | PASS | not tested |
| catalog_bar_chart | Bar chart of expenses by category | ['bar_chart']; selection only | ['bar_chart'] | PASS | not tested |
| catalog_area_chart | Show area chart of API traffic | ['area_chart']; selection only | ['kpi_card', 'line_chart', 'bar_chart', 'area_chart', 'donut_chart'] | FAIL | not tested |
| catalog_donut_chart | Show pie chart of budget split | ['donut_chart']; selection only | ['budget_tracker', 'donut_chart'] | FAIL | not tested |
| catalog_scatter_plot | Scatter plot of latency vs accuracy | ['scatter_plot']; selection only | ['scatter_plot'] | PASS | not tested |
| catalog_progress_indicator | Show completion progress bar | ['progress_indicator']; selection only | ['progress_indicator'] | PASS | not tested |
| catalog_gauge_card | Show meter gauge for memory usage | ['gauge_card']; selection only | ['gauge_card'] | PASS | not tested |
| catalog_data_table | Show table of clients and plans | ['data_table']; selection only | ['kpi_card', 'data_table', 'pricing_comparison'] | FAIL | not tested |
| catalog_text_input | Add input field for project title | ['text_input']; selection only | ['text_input'] | PASS | not tested |
| catalog_multiline_input | Textarea for notes | ['multiline_input']; selection only | ['task_list', 'multiline_input'] | FAIL | not tested |
| catalog_number_input | Number input for quantity | ['number_input']; selection only | ['number_input'] | PASS | not tested |
| catalog_date_picker | Date picker for deadline | ['date_picker']; selection only | ['date_picker'] | PASS | not tested |
| catalog_time_picker | Time picker for 14:00 | ['time_picker']; selection only | ['time_picker'] | PASS | not tested |
| catalog_dropdown_select | Dropdown for environment | ['dropdown_select']; selection only | ['dropdown_select'] | PASS | not tested |
| catalog_multi_select | Multi-select for team roles | ['multi_select']; selection only | ['multi_select'] | PASS | not tested |
| catalog_checkbox_group | Checkbox group for notifications | ['checkbox_group']; selection only | ['checkbox_group'] | PASS | not tested |
| catalog_radio_group | Radio buttons for billing cycle | ['radio_group']; selection only | ['radio_group'] | PASS | not tested |
| catalog_form_container | Create input form for support ticket | ['form_container']; selection only | ['kpi_card', 'form_container'] | FAIL | not tested |
| catalog_task_list | Show my tasks for today | ['task_list']; selection only | ['task_list'] | PASS | not tested |
| catalog_interactive_checklist | Maak een boodschappenlijst met melk, brood en eieren | ['interactive_checklist']; selection only | ['interactive_checklist'] | PASS | not tested |
| catalog_calendar_month_view | Show month calendar view | ['calendar_month_view']; selection only | ['calendar_event_card', 'calendar_month_view'] | FAIL | not tested |
| catalog_calendar_day_view | Show my calendar for tomorrow | ['calendar_day_view']; selection only | ['calendar_day_view'] | PASS | not tested |
| catalog_calendar_event_card | Schedule meeting with Sarah at 14:00 on Friday | ['calendar_event_card']; selection only | ['calendar_event_card'] | PASS | not tested |
| catalog_reminder_card | Remind me 15 minutes before the meeting | ['reminder_card']; selection only | ['calendar_event_card', 'reminder_card'] | FAIL | not tested |
| catalog_kanban_board | Show agile kanban board | ['kanban_board']; selection only | ['kanban_board'] | PASS | not tested |
| catalog_notes_editor | Open notes editor | ['notes_editor']; selection only | ['notes_editor'] | PASS | not tested |
| catalog_search_results | Search results for 'generative UI' | ['search_results']; selection only | ['search_results'] | PASS | not tested |
| catalog_filter_bar | Add filter bar with category pills | ['filter_bar']; selection only | ['filter_bar'] | PASS | not tested |
| catalog_product_card | Show product card for wireless headphones | ['product_card']; selection only | ['product_card'] | PASS | not tested |
| catalog_product_comparison | Compare standard and pro editions | ['product_comparison']; selection only | ['comparison_card', 'product_comparison'] | FAIL | not tested |
| catalog_shopping_cart | Show my shopping cart | ['shopping_cart']; selection only | ['shopping_cart'] | PASS | not tested |
| catalog_transaction_list | Show my recent transactions | ['transaction_list']; selection only | ['transaction_list'] | PASS | not tested |
| catalog_expense_breakdown | Display a breakdown of my monthly expenses | ['expense_breakdown']; selection only | ['expense_breakdown'] | PASS | not tested |
| catalog_budget_tracker | Show budget tracker for R&D | ['budget_tracker']; selection only | ['budget_tracker'] | PASS | not tested |
| catalog_invoice_preview | Show invoice preview for Nordic Solutions | ['invoice_preview']; selection only | ['invoice_preview'] | PASS | not tested |
| catalog_pricing_comparison | Show pricing tiers | ['pricing_comparison']; selection only | ['pricing_comparison'] | PASS | not tested |
| catalog_confirmation_dialog | Show confirmation dialog before deletion | ['confirmation_dialog']; selection only | ['confirmation_dialog'] | PASS | not tested |
| catalog_action_menu | Show contextual action menu | ['action_menu']; selection only | ['action_menu'] | PASS | not tested |
| catalog_notification_center | Show notification center | ['notification_center']; selection only | ['notification_center'] | PASS | not tested |
| catalog_file_list | Show file list for project | ['file_list']; selection only | ['file_list'] | PASS | not tested |
| catalog_file_upload | Add file upload zone | ['file_upload']; selection only | ['file_list', 'file_upload'] | FAIL | not tested |
| catalog_activity_feed | Show team activity feed | ['activity_feed']; selection only | ['activity_feed'] | PASS | not tested |
| catalog_status_monitor | Show system health monitor | ['status_monitor']; selection only | ['status_monitor'] | PASS | not tested |
| catalog_wizard_form | Create setup wizard | ['wizard_form']; selection only | ['wizard_form'] | PASS | not tested |
| catalog_document_preview | Show document preview for report | ['document_preview']; selection only | ['document_preview'] | PASS | not tested |
| catalog_profile_card | Show user profile card for Sarah | ['profile_card']; selection only | ['file_list', 'calendar_event_card', 'profile_card'] | FAIL | not tested |
| catalog_contact_list | Show contact list of engineers | ['contact_list']; selection only | ['contact_list', 'calendar_event_card'] | FAIL | not tested |
| catalog_schedule_agenda_overview | Show my complete agenda overview | ['schedule_agenda_overview']; selection only | ['calendar_event_card', 'schedule_agenda_overview'] | FAIL | not tested |
| catalog_countdown_timer | Set a 15-minute timer | ['countdown_timer']; selection only | ['countdown_timer'] | PASS | not tested |
| catalog_stopwatch | Start a stopwatch | ['stopwatch']; selection only | ['countdown_timer'] | FAIL | not tested |
| catalog_pomodoro_timer | Start a pomodoro timer | ['pomodoro_timer']; selection only | ['countdown_timer'] | FAIL | not tested |
| catalog_timezone_clock | Show world clock for team | ['timezone_clock']; selection only | ['activity_feed'] | FAIL | not tested |
| catalog_date_range_picker | Filter by date range | ['date_range_picker']; selection only | ['date_picker'] | FAIL | not tested |
| catalog_time_tracking_sheet | Show my weekly timesheet | ['time_tracking_sheet']; selection only | ['schedule_agenda_overview'] | FAIL | not tested |
| catalog_sidebar_navigation | Add a sidebar navigation menu | ['sidebar_navigation']; selection only | ['tabs_card'] | FAIL | not tested |
| catalog_top_navigation | Add top navbar with breadcrumbs | ['top_navigation']; selection only | ['info_card'] | FAIL | not tested |
| catalog_command_palette | Show command palette | ['command_palette']; selection only | ['action_menu'] | FAIL | not tested |
| catalog_user_account_menu | User account menu widget | ['user_account_menu']; selection only | ['action_menu'] | FAIL | not tested |
| catalog_split_pane | Split screen workspace | ['split_pane']; selection only | ['tabs_card'] | FAIL | not tested |
| catalog_resizable_grid | Flexible dashboard grid | ['resizable_grid']; selection only | ['kpi_card', 'data_table', 'bar_chart', 'line_chart', 'donut_chart', 'date_range_picker', 'activity_feed'] | FAIL | not tested |
| catalog_heatmap_chart | Show activity heatmap by hour | ['heatmap_chart']; selection only | ['area_chart'] | FAIL | not tested |
| catalog_radar_chart | Show radar chart of capabilities | ['radar_chart']; selection only | ['gauge_card'] | FAIL | not tested |
| catalog_treemap_chart | Show treemap of budget distribution | ['treemap_chart']; selection only | ['budget_tracker', 'donut_chart'] | FAIL | not tested |
| catalog_cohort_table | Show cohort retention table | ['cohort_table']; selection only | ['data_table'] | FAIL | not tested |
| catalog_pivot_table | Show pivot table of sales | ['pivot_table']; selection only | ['kpi_card', 'data_table'] | FAIL | not tested |
| catalog_metric_trend_grid | Show metric grid with sparklines | ['metric_trend_grid']; selection only | ['kpi_card'] | FAIL | not tested |
| catalog_funnel_chart | Show marketing conversion funnel | ['funnel_chart']; selection only | ['pricing_comparison'] | FAIL | not tested |
| catalog_file_tree | Show project file tree | ['file_tree']; selection only | ['file_list'] | FAIL | not tested |
| catalog_image_gallery | Show image gallery of designs | ['image_gallery']; selection only | ['info_card'] | FAIL | not tested |
| catalog_audio_player | Audio player for meeting recording | ['audio_player']; selection only | ['calendar_event_card'] | FAIL | not tested |
| catalog_video_player | Show video player with demo | ['video_player']; selection only | ['info_card'] | FAIL | not tested |
| catalog_code_editor | Show code snippet in python | ['code_editor']; selection only | ['progress_indicator'] | FAIL | not tested |
| catalog_markdown_editor | Markdown document editor | ['markdown_editor']; selection only | ['rich_text'] | FAIL | not tested |
| catalog_color_picker | Select brand color | ['color_picker']; selection only | ['radio_group'] | FAIL | not tested |
| catalog_rating_input | Customer star rating input | ['rating_input']; selection only | ['text_input'] | FAIL | not tested |
| catalog_tag_input | Tag input field | ['tag_input']; selection only | ['multi_select'] | FAIL | not tested |
| catalog_segmented_control | Segmented pill control for period | ['segmented_control']; selection only | ['info_card'] | FAIL | not tested |
| catalog_range_slider | Budget range slider | ['range_slider']; selection only | ['budget_tracker'] | FAIL | not tested |
| catalog_combobox_autocomplete | Autocomplete search dropdown | ['combobox_autocomplete']; selection only | ['dropdown_select'] | FAIL | not tested |
| catalog_reorderable_list | Reorderable priority list | ['reorderable_list']; selection only | ['task_list', 'inventory_reorder_card'] | FAIL | not tested |
| catalog_audit_log | Show security audit log | ['audit_log']; selection only | ['activity_feed'] | FAIL | not tested |
| catalog_permissions_matrix | Show permissions matrix | ['permissions_matrix']; selection only | ['data_table'] | FAIL | not tested |
| catalog_bulk_action_toolbar | Bulk action toolbar for table | ['bulk_action_toolbar']; selection only | ['action_menu'] | FAIL | not tested |
| catalog_comment_thread | Show comment thread | ['comment_thread']; selection only | ['notification_center'] | FAIL | not tested |
| catalog_approval_queue | Show approval queue | ['approval_queue']; selection only | ['notification_center'] | FAIL | not tested |
| catalog_inline_editable_table | Editable data table | ['inline_editable_table']; selection only | ['data_table'] | FAIL | not tested |
| catalog_api_key_manager | Show API keys manager | ['api_key_manager']; selection only | ['info_card'] | FAIL | not tested |
| catalog_feature_flag_manager | Feature flags management console | ['feature_flag_manager']; selection only | ['filter_bar'] | FAIL | not tested |
| catalog_diagram_viewer | Show workflow diagram | ['diagram_viewer']; selection only | ['stepper_card', 'flowchart_diagram'] | FAIL | not tested |
| catalog_diagram_editor | Edit diagram interactively | ['diagram_editor']; selection only | ['data_table', 'diagram_editor'] | FAIL | not tested |
| catalog_flowchart_diagram | Create flowchart for order processing | ['flowchart_diagram']; selection only | ['flowchart_diagram'] | PASS | not tested |
| catalog_sequence_diagram | Sequence diagram of authentication | ['sequence_diagram']; selection only | ['sequence_diagram'] | PASS | not tested |
| catalog_state_diagram | State machine for order status | ['state_diagram']; selection only | ['info_card'] | FAIL | not tested |
| catalog_er_diagram | Entity relationship diagram for database | ['er_diagram']; selection only | ['data_table', 'er_diagram'] | FAIL | not tested |
| patch_nl_replace | Vervang bezorgd door vermist | ['progress_indicator', 'inventory_reorder_card', 'notification_center', 'state_diagram']; ['geplaatst', 'betaald', 'verzonden', 'vermist'] | ['progress_indicator', 'inventory_reorder_card', 'notification_center', 'state_diagram'] | PASS | exact_labels_in_order: FAIL, unaffected_component_props_preserved: PASS, scene_metadata_preserved: FAIL, instance_ids_preserved: PASS |
| patch_en_rename | Rename Delivered to Lost | ['progress_indicator', 'inventory_reorder_card', 'notification_center', 'state_diagram']; ['placed', 'processing', 'dispatched', 'lost'] | ['progress_indicator', 'inventory_reorder_card', 'notification_center', 'state_diagram'] | PASS | exact_labels_in_order: PASS, unaffected_component_props_preserved: PASS, scene_metadata_preserved: FAIL, instance_ids_preserved: PASS |

## Actual bound data

### state_nl_delivered

labels=["placed", "processing", "dispatched", "delivered"]

### state_nl_lost

labels=["placed", "processing", "dispatched", "delivered"]

### state_en_lost

labels=["placed", "processing", "dispatched", "delivered"]

### state_commas

labels=["paid", "shipped", "lost"]

### state_arrows

labels=["placed", "processing", "dispatched", "delivered"]

### state_two

labels=["placed", "processing", "dispatched", "delivered"]

### state_six

labels=["beta", "gamma", "delta", "epsilon", "zeta"]

### state_seven

labels=["beta", "gamma", "delta", "epsilon", "zeta"]

### state_unseen

labels=["inspectie", "lancering", "baanvlucht", "terugkeer"]

### state_de

labels=["bezahlt", "versendet", "verloren"]

### state_explicit

labels=["beta", "gamma", "omega"]

### state_branch

labels=["paid -> shipped", "shipped -> delivered", "shipped -> lost"]

### state_cycle

labels=["placed", "processing", "dispatched", "delivered"]

### sequence_two

labels=["alice", "bob"]

### sequence_three

labels=["client", "auth server", "database"]

### sequence_messages

data=[{"mermaid_code": "sequenceDiagram\n    autonumber\n    actor alice as \"Alice\"\n    participant bob_alice_s as \"Bob: Alice S\"\n    participant ds_ping_to_bob as \"Ds Ping To Bob\"\n    alice->>bob_alice_s: 1. Initiate Call\n    bob_alice_s->>ds_ping_to_bob: 2. Query Data Record\n    ds_ping_to_bob-->>bob_alice_s: 3. Return Result\n    bob_alice_s-->>alice: 4. Return Verified Token", "diagram_model": {"diagram_type": "sequence", "title": "System Diagram", "direction": "TD", "nodes": [{"id": "alice", "label": "Alice", "kind": "actor", "shape": null, "group": null, "properties": {}, "position": {"x": 100, "y": 40}}, {"id": "bob_alice_s", "label": "Bob: Alice S", "kind": "participant", "shape": null, "group": null, "properties": {}, "position": {"x": 280, "y": 40}}, {"id": "ds_ping_to_bob", "label": "Ds Ping To Bob", "kind": "participant", "shape": null, "group": null, "properties": {}, "position": {"x": 460, "y": 40}}], "edges": [{"id": "seq_1", "source": "alice", "target": "bob_alice_s", "kind": "sync_message", "label": "1. Initiate Call", "condition": null, "style": "solid", "properties": {}}, {"id": "seq_2", "source": "bob_alice_s", "target": "ds_ping_to_bob", "kind": "sync_message", "label": "2. Query Data Record", "condition": null, "style": "solid", "properties": {}}, {"id": "seq_3", "source": "ds_ping_to_bob", "target": "bob_alice_s", "kind": "reply", "label": "3. Return Result", "condition": null, "style": "solid", "properties": {}}, {"id": "seq_4", "source": "bob_alice_s", "target": "alice", "kind": "reply", "label": "4. Return Verified Token", "condition": null, "style": "solid", "properties": {}}], "subgraphs": [], "metadata": {}}, "diagram_type": "sequence", "direction": "TD"}]

### er_unseen

labels=["customer", "order", "product"]

### flow_steps

labels=["start", "onboarding: register", "verify email", "activate account", "done"]

### bar_nl

data=[{"categories": ["Compute", "Storage", "Database", "Networking", "AI Inference"], "values": [4200, 1850, 2900, 1200, 3100], "orientation": "vertical"}]

### bar_en

data=[{"categories": ["Compute", "Storage", "Database", "Networking", "AI Inference"], "values": [4200, 1850, 2900, 1200, 3100], "orientation": "vertical"}]

### line_custom

data=[{"labels": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], "series": [{"name": "Active Users", "data": [1200, 1450, 1680, 1620, 1890, 2100, 2350], "color": "#6366f1"}]}]

### kpi_value

data=[{"metric": "Revenue", "value": "€ 12345.0", "delta": "+8.2%", "trend": "up", "period": "October 2026"}]

### tasks_nl

data=[{"items": [{"id": "item_1", "title": "Bel klant", "completed": false, "priority": "medium"}, {"id": "item_2", "title": "Stuur factuur", "completed": false, "priority": "medium"}, {"id": "item_3", "title": "Controleer voorraad", "completed": false, "priority": "medium"}]}]

### tasks_en

data=[{"items": [{"id": "item_1", "title": "Call customer", "completed": false, "priority": "medium"}, {"id": "item_2", "title": "Send invoice", "completed": false, "priority": "medium"}, {"id": "item_3", "title": "Check stock", "completed": false, "priority": "medium"}]}]

### checklist

data=[{"items": [{"id": "item_1", "title": "Appels", "completed": false, "priority": "medium"}, {"id": "item_2", "title": "Peren", "completed": false, "priority": "medium"}, {"id": "item_3", "title": "Rijst", "completed": false, "priority": "medium"}]}]

### kanban

data=[{"columns": [{"id": "c_todo", "title": "To Do", "cards": [{"id": "k1", "title": "Write unit tests", "tag": "Dev"}, {"id": "k2", "title": "Design dark theme", "tag": "UI"}]}, {"id": "c_progress", "title": "In Progress", "cards": [{"id": "k3", "title": "Integrate universal grounder", "tag": "Core"}]}, {"id": "c_done", "title": "Done", "cards": [{"id": "k4", "title": "Architecture freeze report", "tag": "Docs"}]}]}]

### table

data=[{"columns": [{"key": "name", "label": "Client Name"}, {"key": "tier", "label": "Plan Tier"}, {"key": "seats", "label": "Active Seats"}, {"key": "renewal", "label": "Next Renewal"}], "rows": [{"name": "Acme Global", "tier": "Enterprise", "seats": 120, "renewal": "2026-12-01"}, {"name": "Beta Labs", "tier": "Pro", "seats": 35, "renewal": "2026-11-15"}, {"name": "CyberTech", "tier": "Enterprise", "seats": 240, "renewal": "2027-01-20"}, {"name": "Delta Dynamics", "tier": "Starter", "seats": 10, "renewal": "2026-10-31"}]}]

### timers_two

data=[{"total_seconds": 180, "duration_seconds": 180, "duration_minutes": 3, "remaining_seconds": 180, "is_running": false, "sound_alert": true}, {"total_seconds": 1200, "duration_seconds": 1200, "duration_minutes": 20, "remaining_seconds": 1200, "is_running": false, "sound_alert": true}]; instances=2

### multi_explicit

['task_list', 'bar_chart']

### chart_collision

data=[{"segments": [{"label": "Engineering", "value": 45, "color": "#6366f1"}, {"label": "Marketing", "value": 25, "color": "#10b981"}, {"label": "Operations", "value": 20, "color": "#f59e0b"}, {"label": "Admin", "value": 10, "color": "#ec4899"}]}]

### patch_nl_replace

labels=["placed", "processing", "dispatched", "delivered"]

### patch_en_rename

labels=["placed", "processing", "dispatched", "lost"]
