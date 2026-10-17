# ACRE Generative UI — Multi-Instance Semantic Grounding & Graph Architecture

## 1. Overview & Architectural Philosophy

The ACRE Generative UI system generates fully functional, stateful, and interactive user interfaces from natural-language instructions across multiple languages (English, Dutch, German, French, Chinese, and others). 

Prior implementations represented component properties using type-keyed dictionaries (`Dict[component_id, props]`), which fundamentally restricted the UI generation to at most one instance per component type. Complex SaaS dashboards and multi-timer productivity workspaces, however, require:
- Multiple instances of identical component schemas (e.g., 4 KPI cards for Revenue, Users, Customers, and Sales).
- Distinct data bindings, semantic provenance, and localized UI states.
- Reactive inter-component dataflow (e.g., a top-level date range filter dynamically driving metrics, charts, and tables).
- Non-destructive conversational modifications that preserve unrelated components and their state.

ACRE solves this by strictly decoupling **renderer schema definitions** from **runtime scene instance identities**, governed by a directed acyclic graph (**SceneGraph DAG**).

---

## 2. Multi-Instance Scene Node Model

In `src/acre/advanced_ui/scene_graph.py`, `SceneNode` separates schema type from instance identity:

```python
@dataclass
class SceneNode:
    id: str                                  # Unique instance ID in the scene (e.g. "kpi_revenue")
    node_type: str                           # "COMPONENT", "CONTAINER", "SLOT", "ACTION"
    label: str                               # Display title
    component_id: Optional[str] = None       # Declarative schema ID (e.g. "kpi_card")
    data: Dict[str, Any] = field(default_factory=dict)
    readiness: float = 1.0                   # Completeness metric [0.0 - 1.0]
    parent_id: Optional[str] = None          # Layout parent
    properties: Dict[str, Any] = field(default_factory=dict)
    instance_id: Optional[str] = None        # Stable unique instance identifier
    semantic_entity_ref: Optional[str] = None # Provenance link to Canonical Semantic Graph node
    data_binding: Dict[str, Any] = field(default_factory=dict) # Source data feed
    layout: Dict[str, Any] = field(default_factory=dict)       # Responsive layout constraints
```

### Identity Contract
| Field | Purpose | Example |
|---|---|---|
| `component_id` | Declares which registered UI contract and renderer to execute | `"kpi_card"` |
| `instance_id` | Unique identifier distinguishing instances of the same schema | `"kpi_active_users"` |
| `semantic_entity_ref` | ID of the Canonical Semantic Graph node that produced this instance | `"metric_active_users_8420"` |
| `data_binding` | Declares dataset provider, endpoint, and dynamic field | `{"provider": "mock", "field": "active_users"}` |
| `layout` | Dictates responsive 12-column span and section placement | `{"col_span": 3, "section": "metrics_grid"}` |

---

## 3. Canonical Semantic Graph (CSG) Extensions

To support multi-instance grounding without language-specific regex or heuristics, the Canonical Semantic Graph (`src/acre/structured_semantics/canonical_graph.py`) includes dedicated semantic relations:

- **`CONTAINS_METRIC`**: Links an executive dashboard container to distinct metric entities (e.g. `container_dashboard -> metric_revenue`).
- **`CONTAINS_CHART`**: Explicitly links visualization queries to chart entities (e.g. `container_dashboard -> chart_sales_breakdown`).
- **`CONTAINS_TIMER`**: Links duration spans to timer nodes (e.g. `container_timers -> duration_25m`).

These relations are extracted language-neutrally via `StructuredSemanticsPipelineV6`, preserving provenance, exact numeric values, and temporal units.

---

## 4. Instance-Aware Universal Grounding

`UniversalSchemaGrounder` (`src/acre/reference_app/universal_grounder.py`) maps the extracted CSG relations into typed component instances:

```mermaid
flowchart TD
    UserPrompt["Natural Language Prompt"] --> CSG["Canonical Semantic Graph (V6)"]
    CSG --> Grounder["UniversalSchemaGrounder._ground_instances()"]
    
    subgraph Instances ["Grounded Component Instances"]
        Filter["Instance: filter_date_range<br/>Type: date_range_picker"]
        KPI1["Instance: kpi_revenue<br/>Type: kpi_card"]
        KPI2["Instance: kpi_active_users<br/>Type: kpi_card"]
        Chart1["Instance: chart_sales_breakdown<br/>Type: bar_chart"]
        Chart2["Instance: chart_traffic_trend<br/>Type: line_chart"]
        Table1["Instance: table_orders<br/>Type: data_table"]
    end
    
    Grounder --> Filter
    Grounder --> KPI1
    Grounder --> KPI2
    Grounder --> Chart1
    Grounder --> Chart2
    Grounder --> Table1

    Filter -->|"DATA_FLOW_TO"| KPI1
    Filter -->|"DATA_FLOW_TO"| KPI2
    Filter -->|"DATA_FLOW_TO"| Chart1
    Filter -->|"DATA_FLOW_TO"| Chart2
    Filter -->|"DATA_FLOW_TO"| Table1
```

### Directed Acyclic Graph (DAG) Integrity
The composed `SceneGraph` is verified via Depth-First Search cycle detection (`validate_dag()`):
1. **0 Circular References**: Root containers form trees with child nodes (`PARENT_OF`).
2. **Directed Data Flow**: Cross-component reactive edges (`DATA_FLOW_TO`) flow strictly downstream from providers (filters/pickers) to consumers (KPIs, charts, tables).
3. **No Unreachable Nodes**: Every component connects to the root container or a layout section.

---

## 5. Local State Isolation & Reactive Dataflow

In `src/acre/reference_app/interaction_engine.py`, actions dispatched by users are isolated to the specific instance:

```python
# Event targeting exact instance_id
event = InteractionEvent(
    component_id="countdown_timer_1",
    action="start_timer",
    payload={}
)
```

1. **Instance Match Precedence**: The engine matches `node.id == event.component_id` or `node.instance_id == event.component_id` before falling back to schema ID.
2. **State Isolation**: When `countdown_timer_1` starts running, `countdown_timer_2` and `countdown_timer_3` remain paused. Duration modifications on timer 2 do not mutate timers 1 or 3.
3. **Reactive Propagation**: When an action is dispatched to a provider (such as `date_range_picker` receiving `select_range: "Last 7 Days"`), the engine traverses downstream `DATA_FLOW_TO` edges:
   - Updates `kpi_card.properties["period"] = "Last 7 Days"`
   - Updates `chart.properties["subtitle"] = "Filtered by Last 7 Days"`
   - Updates `data_table.properties["subtitle"] = "Filtered by Last 7 Days"`

---

## 6. Conversational Scene Mutation Architecture

Conversational modifications are handled non-destructively through `IncrementalGraphPatcher`:
- **Selective Exclusion / Removal**: Prompts like `"Remove the donut chart"` target exact schema identifiers or distinctive words (`donut`) while preserving other visualizations (`bar_chart`, `line_chart`).
- **Component Replacement**: Prompts like `"Make the sales chart an area chart instead"` look up the target instance by domain qualifier (`sales`), update its `component_id` and schema properties, and retain layout position and data connections.
- **Slot Patching**: Graph attribute modifications update only affected components, keeping unaffected instances completely untouched.
