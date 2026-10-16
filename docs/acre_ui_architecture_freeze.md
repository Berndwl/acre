# ACRE Generative UI Architecture Freeze & Data Contracts Specification

**Status:** ARCHITECTURE FROZEN  
**Release Target:** v7.0-GA (Production Architecture Baseline)  
**Standard Compliance:** Strict Typed Schemas, Zero-Parser Extensibility, DAG Acyclicity  
**Target Hardware:** Universal Local Workstation / Laptop with optional GPU Acceleration  

---

## 1. Architectural Freeze Statement & Principles

As of the conclusion of ACRE Research Phase 7, the core data contracts, internal representation graphs, execution policies, and public pipeline APIs are **formally frozen**.

Future development must adhere to the following architectural invariants:

1. **No Language-Specific Parsers:** Components, schemas, and pipelines must never introduce per-component regex parsers or handcrafted synonym lookup tables. All linguistic grounding is driven exclusively by declarative schemas conditioned on the `CanonicalSemanticGraph`.
2. **Deterministic Acyclic Scene Graphs:** Every rendered UI composition must form a valid Directed Acyclic Graph (DAG) verified via cycle detection (`SceneGraph.validate_dag() == True`).
3. **Non-Destructive Conversational State:** Multi-turn conversational deltas must preserve all unaffected context nodes, entities, and edges across dialogue turns using `IncrementalGraphPatcher`.
4. **Guaranteed Execution Safeguards:** Destructive, total cancellations and malicious prompt injections must be suppressed at the pipeline boundary (`ExecutionPolicy.SUPPRESS_REJECT`, `ActionPolarity.NEGATED`), falling back gracefully to typed notifications or note cards.

---

## 2. Canonical Semantic Graph Contracts

The `CanonicalSemanticGraph` constitutes the language-neutral semantic pivot between raw natural-language inputs and downstream UI scene graphs.

```mermaid
classDiagram
    class CanonicalSemanticGraph {
        +str graph_id
        +str version
        +str query
        +str language
        +ActionPolarity action_polarity
        +ExecutionPolicy execution_policy
        +ValidationState validation_state
        +Dict[str, SemanticNode] nodes
        +List[SemanticEdge] edges
        +Dict[str, Any] metadata
        +add_node(SemanticNode)
        +add_edge(source, relation, target)
        +get_nodes_by_type(node_type)
        +to_dict()
        +to_mermaid()
    }

    class SemanticNode {
        +str id
        +SemanticNodeType node_type
        +Any value
        +str raw_text
        +Tuple[int, int] span
        +ProvenanceType provenance
        +float confidence
        +Dict[str, Any] attributes
    }

    class SemanticEdge {
        +str source
        +SemanticRelationType relation
        +str target
        +float weight
        +Dict[str, Any] attributes
    }

    CanonicalSemanticGraph "1" *-- "*" SemanticNode
    CanonicalSemanticGraph "1" *-- "*" SemanticEdge
```

### 2.1 Core Semantic Enums

```python
class SemanticNodeType(str, enum.Enum):
    ACTION = "ACTION"
    EVENT = "EVENT"
    REMINDER = "REMINDER"
    PERSON = "PERSON"
    DATE = "DATE"
    TIME = "TIME"
    DATETIME = "DATETIME"
    DURATION = "DURATION"
    OFFSET = "OFFSET"
    LOCATION = "LOCATION"
    METRIC = "METRIC"
    NUMERIC = "NUMERIC"
    MONEY = "MONEY"
    CODE = "CODE"
    ITEM = "ITEM"
    TASK = "TASK"
    POLICY = "POLICY"
    UNCERTAINTY = "UNCERTAINTY"

class SemanticRelationType(str, enum.Enum):
    INVOLVES_PERSON = "INVOLVES_PERSON"
    STARTS_AT = "STARTS_AT"
    ENDS_AT = "ENDS_AT"
    HAPPENS_ON = "HAPPENS_ON"
    LOCATED_AT = "LOCATED_AT"
    REMINDER_FOR = "REMINDER_FOR"
    RELATIVE_OFFSET = "RELATIVE_OFFSET"
    HAS_METRIC = "HAS_METRIC"
    HAS_VALUE = "HAS_VALUE"
    HAS_TIME_PERIOD = "HAS_TIME_PERIOD"
    ORIGIN_AIRPORT = "ORIGIN_AIRPORT"
    TARGET_AIRPORT = "TARGET_AIRPORT"
    TRACKS_CODE = "TRACKS_CODE"
    PAID_BY = "PAID_BY"
    SPLIT_BETWEEN = "SPLIT_BETWEEN"
    DEPENDS_ON = "DEPENDS_ON"
    DATA_FLOW_TO = "DATA_FLOW_TO"

class ActionPolarity(str, enum.Enum):
    POSITIVE = "POSITIVE"
    NEGATED = "NEGATED"
    CONDITIONAL = "CONDITIONAL"
    CORRECTIVE = "CORRECTIVE"
    SELECTIVE_EXCLUSION = "SELECTIVE_EXCLUSION"

class ExecutionPolicy(str, enum.Enum):
    DIRECT_EXECUTE = "DIRECT_EXECUTE"
    PREVIEW_DRAFT = "PREVIEW_DRAFT"
    CONFIRMATION_REQUIRED = "CONFIRMATION_REQUIRED"
    SUPPRESS_REJECT = "SUPPRESS_REJECT"
```

---

## 3. UI SceneGraph Data Contracts

The `SceneGraph` represents the renderable composition of typed UI cards, responsive containers, and reactive data-flow links.

```python
@dataclass
class SceneNode:
    id: str
    node_type: str                   # "CONTAINER", "COMPONENT", "ACTION_BUTTON", "INPUT_FIELD"
    label: str
    component_id: Optional[str] = None
    data: Dict[str, Any] = field(default_factory=dict)
    properties: Dict[str, Any] = field(default_factory=dict)
    layout: Dict[str, Any] = field(default_factory=dict)
    state: str = "DEFAULT"

@dataclass
class SceneEdge:
    source_id: str
    target_id: str
    edge_type: str                   # "PARENT_OF", "ALIGNED_WITH", "DATA_FLOW_TO", "TRIGGERS"
    weight: float = 1.0
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class SceneGraph:
    graph_id: str
    title: str
    root_id: str = "root"
    nodes: Dict[str, SceneNode] = field(default_factory=dict)
    edges: List[SceneEdge] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def validate_dag(self) -> bool:
        """Verifies graph is strictly acyclic via iterative DFS."""
        ...
```

---

## 4. Declarative Component Schema Contract

To add a new component to the ACRE Generative UI catalog, developers define a declarative `ComponentSchema`. No custom parser or training is required:

```python
@dataclass
class ComponentPropContract:
    name: str
    expected_type: str               # "str", "float", "int", "bool", "list"
    required: bool = False
    default_value: Any = None
    description: str = ""

@dataclass
class ComponentSchema:
    id: str
    title: str
    category: str
    semantic_description: str
    supported_intents: List[str]
    supported_actions: List[ActionMode]
    props: Dict[str, ComponentPropContract]
    min_confidence: float = 0.50
    allow_partial: bool = True
```

---

## 5. Frozen Public API Surface

### Primary Inference Pipeline

```python
from acre.structured_semantics.pipeline_v6 import StructuredSemanticsPipelineV6

pipeline = StructuredSemanticsPipelineV6()

result = pipeline.process(
    query="Meeting with Sarah on Friday at 11:00 and remind me 15m before",
    prior_graph=None,       # Optional: pass previous CanonicalSemanticGraph for conversational deltas
    language="en",          # Optional: language hint or None for auto-detection
)
```

#### Return Type: `StructuredPipelineResult`

```python
@dataclass
class StructuredPipelineResult:
    query: str
    canonical_graph: CanonicalSemanticGraph
    scene_graph: SceneGraph
    intents: List[str]
    components: List[str]
    props_per_component: Dict[str, Dict[str, Any]]
    action_polarity: ActionPolarity
    execution_policy: ExecutionPolicy
    validation_state: ValidationState
    uncertainty_flags: List[str]
    latency_breakdown_ms: Dict[str, float]
    total_latency_ms: float
    is_valid: bool
```
