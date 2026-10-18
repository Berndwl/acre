# ACRE Generative UI — Universal Diagram Engine & Interactive Graph Architecture

## 1. Executive Overview

The **Universal Diagram Engine** extends the ACRE Generative UI platform (v7.0-GA) with end-to-end capabilities for natural-language diagram generation, deterministic AST compilation, visual interactive editing, and conversational modifications.

### Non-Negotiable Core Principles
1. **Zero Generative LLM Synthesis**: All Mermaid DSL code is produced via a purely deterministic AST compiler (`MermaidCompiler`) from strongly-typed intermediate representations. No non-deterministic generative models synthesize code directly.
2. **Language-Neutral Semantic Grounding**: Diagram requests across English, Dutch, German, French, Spanish, and Chinese are parsed using the frozen `StructuredSemanticsPipelineV6` and mapped to canonical semantic graph primitives (`PROCESS`, `DECISION`, `ACTOR`, `STATE`, `ENTITY`, `PRECEDES`, `BRANCHES_TO`, `TRANSITIONS_TO`, `SENDS_MESSAGE_TO`).
3. **Decoupled Graph Topology**:
   - **UI SceneGraph**: Validated strictly as an acyclic Directed Acyclic Graph (DAG) for layout rendering (`validate_dag() == True`).
   - **Diagram Graph Model (CDM)**: Allows intentional cycles and recurring loops (essential for algorithmic flowcharts, retry loops, and state machines).
4. **Interactive Co-existence**: Diagrams are first-class declarative components in the component registry (`diagram_viewer`, `diagram_editor`, `flowchart_diagram`, `sequence_diagram`, `state_diagram`, `er_diagram`), capable of living alongside KPI cards, data tables, and input forms.

---

## 2. End-to-End Processing Pipeline

```
                Natural Language Prompt
                          ↓
            StructuredSemanticsPipelineV6
                          ↓
               CanonicalSemanticGraph (CSG)
                          ↓
             Diagram Grounding Engine
                          ↓
             CanonicalDiagramModel (CDM)
                          ↓
                   DiagramValidator
              (Verifies references, allows cycles)
                          ↓
               MermaidCompiler (Deterministic)
                          ↓
            Grounded SceneNode (SceneGraph DAG)
                          ↓
              Frontend Renderers & Canvas
         ┌────────────────┴────────────────┐
         ▼                                 ▼
   Mermaid.js Renderer           Interactive Graph Canvas
 (Pan, Zoom, SVG, Source)        (Draggable Nodes, Connectors)
         │                                 │
         └────────────────┬────────────────┘
                          ↓
              User Action / Edit Event
                          ↓
              ReferenceInteractionEngine
                          ↓
          Incremental Diagram AST Mutation
```

---

## 3. Supported Diagram Paradigms

### Tier 1 (Mandatory Core Support)
- **Flowchart (`flowchart TD` / `flowchart LR`)**:
  - Process steps (`[label]`), Diamond decisions (`{label}`), Start/End pills (`([label])`), Databases (`[(label)]`), Subroutines (`[[label]]`).
  - Solid, dotted, and thick directed arrows with conditional branch labels (`-->|Yes|`, `-->|No|`).
  - Multi-level subgraphs and swimlanes.
- **Sequence Diagram (`sequenceDiagram`)**:
  - Declared actors and participants with custom labels (`actor`, `participant`).
  - Synchronous messages (`->>`), asynchronous messages (`-)`), replies (`-->>`), notes, and activation blocks.
- **State Machine Diagram (`stateDiagram-v2`)**:
  - Initial pseudo-states (`[*] --> State`), terminal states (`State --> [*]`), and event/guard labeled transitions (`StateA --> StateB: event [guard]`).
- **Entity-Relationship Diagram (`erDiagram`)**:
  - Entity attribute blocks with types, Primary Keys (`PK`), and Foreign Keys (`FK`).
  - Standard crow's foot cardinalities: One-to-One (`||--||`), One-to-Many (`||--o{`), Many-to-Many (`}o--o{`).

### Tier 2 (Practical Extensions)
- **Gantt Chart (`gantt`)**: Sections, start dates, durations, and task status milestones (`done`, `active`, `crit`).
- **Class Diagram (`classDiagram`)**: Classes with typed fields and methods, inheritance (`<|--`), and associations.
- **Mind Map (`mindmap`)**: Central topic roots and hierarchical branching trees.

---

## 4. Canonical Diagram Model (CDM) Specification

Defined in `src/acre/advanced_ui/diagram_model.py`:

```python
@dataclass
class DiagramNode:
    id: str
    label: str
    kind: NodeKind = NodeKind.PROCESS
    shape: Optional[str] = None
    group: Optional[str] = None
    properties: Dict[str, Any] = field(default_factory=dict)
    position: Optional[Dict[str, float]] = None

@dataclass
class DiagramEdge:
    id: str
    source: str
    target: str
    kind: EdgeKind = EdgeKind.DIRECTED
    label: Optional[str] = None
    condition: Optional[str] = None
    style: str = "solid"
    properties: Dict[str, Any] = field(default_factory=dict)

@dataclass
class CanonicalDiagramModel:
    diagram_type: DiagramType = DiagramType.FLOWCHART
    title: Optional[str] = None
    direction: str = "TD"
    nodes: List[DiagramNode] = field(default_factory=list)
    edges: List[DiagramEdge] = field(default_factory=list)
    subgraphs: List[DiagramSubgraph] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
```

### Graph Operations
- `add_node(node)` / `remove_node(node_id)` (automatically purges incident edges).
- `add_edge(edge)` / `remove_edge(edge_id)`.
- `insert_node_between(new_node, source_id, target_id, edge_label=None)`: Safely splits existing edges and rewires connections.

---

## 5. Security & Sanitization

To protect against script injection, delimiter breakage, and XSS attacks:
1. **Label Sanitization**: `MermaidCompiler.sanitize_label(text)`:
   - Strips all HTML/script tags (`<script>...</script>`).
   - Replaces literal quotes `"` with safe Mermaid quote entities `#quot;`.
   - Replaces pipe characters `|` with `&#124;` to prevent breaking edge label delimiters.
   - Cleans control characters and carriage returns.
2. **Identifier Sanitization**: `MermaidCompiler.sanitize_id(ident)` ensures node IDs contain only alphanumeric characters and underscores, prefixing numbers if necessary.
3. **Frontend Runtime**: Configured with `securityLevel: 'strict'` to prevent execution of arbitrary JavaScript inside Mermaid labels.

---

## 6. Verification & Test Coverage

All 48 tests pass across the GenUI test suites:
- `tests/test_genui_diagram_engine.py`: 28 tests (100% pass) verifying CDM operations, cycle tolerance, deterministic compilation, sanitization, grounding, conversational patching, and DAG integrity.
- `tests/test_genui_component_library.py`: 6 tests (100% pass).
- `tests/test_genui_multi_instance.py`: 6 tests (100% pass).
- `tests/test_genui_integration.py`: 8 tests (100% pass).
- `tests/test_phase6_structured_semantics.py` & `test_phase7_final_validation.py`: 18 tests (100% pass).
