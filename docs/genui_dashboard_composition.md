# ACRE Generative UI — SaaS Dashboard Composition & Reactive Layouts

## 1. Executive Summary

ACRE Generative UI supports declarative, zero-parser generation of complex multi-instance SaaS dashboards. Interfaces with dozens of components, multiple instances of identical types, hierarchical layout sections, and live reactive dependencies are synthesized entirely from natural-language instructions across multiple languages.

---

## 2. Responsive 12-Column Layout Engine

ACRE replaces rigid 1-to-3 column layouts with a responsive 12-column grid system (`grid grid-cols-1 md:grid-cols-12 gap-6`).

### Grid Allocation
Each component declares its responsive column footprint via `SceneNode.layout`:

```json
{
  "layout": {
    "section": "metrics_row",
    "col_span": 3,
    "min_height": 140
  }
}
```

### Breakpoint Mapping
| `col_span` | Desktop (`lg`) | Tablet (`md`) | Mobile (`sm`/default) | Common Use Cases |
|---|---|---|---|---|
| `3` | `lg:col-span-3` (4 per row) | `md:col-span-6` (2 per row) | `col-span-12` (1 per row) | KPI Cards, Stat Cards |
| `4` | `lg:col-span-4` (3 per row) | `md:col-span-6` (2 per row) | `col-span-12` (1 per row) | Charts, Timers, Widgets |
| `6` | `md:col-span-6` (2 per row) | `md:col-span-6` (2 per row) | `col-span-12` (1 per row) | Forms, Dual Comparisons |
| `8` | `lg:col-span-8` (2/3 width) | `col-span-12` (full width) | `col-span-12` (full width) | Primary Data Tables, Code Editors |
| `12` | `col-span-12` (full width) | `col-span-12` (full width) | `col-span-12` (full width) | Top Navbar, Date Filter, Timeline |

---

## 3. SaaS Dashboard Structure Pattern

When generating an executive dashboard (e.g. prompt: *"Create an executive SaaS dashboard with 4 KPI cards (revenue, active users, new customers, sales), 3 charts (sales bar chart, traffic line chart, conversion donut chart), an orders data table, and a date range filter for the last 30 days"*), ACRE structures the scene hierarchically:

```mermaid
graph TD
    Root["Root Scene Container"]
    Nav["Sidebar / Top Shell<br/>(col_span: 12)"]
    Filter["Date Range Filter<br/>(col_span: 12)"]
    
    subgraph MetricsRow ["Metrics Row (12 Cols)"]
        KPI1["KPI 1: Revenue<br/>(col_span: 3)"]
        KPI2["KPI 2: Active Users<br/>(col_span: 3)"]
        KPI3["KPI 3: New Customers<br/>(col_span: 3)"]
        KPI4["KPI 4: Sales Volume<br/>(col_span: 3)"]
    end
    
    subgraph ChartsRow ["Analytics Row (12 Cols)"]
        Chart1["Sales Bar Chart<br/>(col_span: 4)"]
        Chart2["Traffic Line Chart<br/>(col_span: 4)"]
        Chart3["Conversion Donut Chart<br/>(col_span: 4)"]
    end
    
    subgraph OperationsRow ["Operations Row (12 Cols)"]
        Table["Recent Orders Table<br/>(col_span: 8)"]
        Feed["Audit Activity Stream<br/>(col_span: 4)"]
    end

    Root --> Nav
    Root --> Filter
    Root --> MetricsRow
    Root --> ChartsRow
    Root --> OperationsRow

    Filter -.->|"DATA_FLOW_TO"| KPI1
    Filter -.->|"DATA_FLOW_TO"| KPI2
    Filter -.->|"DATA_FLOW_TO"| KPI3
    Filter -.->|"DATA_FLOW_TO"| KPI4
    Filter -.->|"DATA_FLOW_TO"| Chart1
    Filter -.->|"DATA_FLOW_TO"| Chart2
    Filter -.->|"DATA_FLOW_TO"| Chart3
    Filter -.->|"DATA_FLOW_TO"| Table
```

---

## 4. Reactive Event Flow (`DATA_FLOW_TO`)

The SceneGraph models reactive dependencies via directed `DATA_FLOW_TO` edges:

1. **User Interaction**: User clicks `"Last 7 Days"` preset on the Date Range Picker.
2. **Action Dispatch**: The client dispatches a typed action event:
   ```json
   {
     "componentId": "filter_date_range",
     "action": "select_range",
     "payload": { "range": "Last 7 Days" }
   }
   ```
3. **Graph Traversal**: The interaction engine identifies all downstream nodes linked via `DATA_FLOW_TO` edges:
   - Updates `kpi_revenue.properties["period"] = "Last 7 Days"`
   - Updates `kpi_active_users.properties["period"] = "Last 7 Days"`
   - Updates `chart_sales_breakdown.properties["subtitle"] = "Filtered by Last 7 Days"`
   - Updates `chart_revenue_trend.properties["subtitle"] = "Filtered by Last 7 Days"`
   - Updates `chart_channel_distribution.properties["subtitle"] = "Filtered by Last 7 Days"`
   - Updates `table_orders.properties["subtitle"] = "Filtered by Last 7 Days"`
4. **Targeted Re-render**: Only affected DOM nodes are updated with smooth transitions.

---

## 5. Non-Destructive Conversational Modifications

Users can converse with the running dashboard to modify components without state resets:

- **Chart Swapping**: `"Make the sales chart an area chart instead"`
  - Engine locates the node with qualifier `sales` and `chart`.
  - Replaces `component_id` with `area_chart`.
  - Preserves categories, historical data points, and `DATA_FLOW_TO` edges.
- **Component Removal**: `"Remove the donut chart"`
  - Engine parses selective exclusion without touching the other 2 charts or 4 KPIs.
  - Cleans up orphan edges while maintaining DAG integrity.
