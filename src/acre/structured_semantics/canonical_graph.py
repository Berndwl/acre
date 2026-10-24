"""Canonical Semantic Graph Schema and Representation (Phase 6, Experiment 1).

Defines the typed, versioned intermediate representation bridging multilingual
natural-language understanding and generative UI scene-graph composition.

Key features:
- Explicit typed nodes (Action, Event, Person, Date, Time, Duration, Money, Code, Metric)
- Explicit directed relations (INVOLVES_PERSON, STARTS_AT, REMINDER_FOR, RELATIVE_OFFSET, etc.)
- Provenance and span tracking on every node
- Separation of user intent from system execution policy
- Versioned graph serialization and Mermaid visualization
"""

from __future__ import annotations

import enum
import json
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple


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
    FILE = "FILE"
    CONTAINER = "CONTAINER"
    ROLE = "ROLE"
    FILTER = "FILTER"
    EXAMPLE = "EXAMPLE"
    ATTRIBUTE = "ATTRIBUTE"
    CONCEPT = "CONCEPT"
    PROCESS = "PROCESS"
    DECISION = "DECISION"
    ACTOR = "ACTOR"
    STATE = "STATE"
    ENTITY = "ENTITY"
    DIAGRAM = "DIAGRAM"


class SemanticRelationType(str, enum.Enum):
    SUPPORTED_BY = "SUPPORTED_BY"
    SELECTS = "SELECTS"
    USES_SCHEMA = "USES_SCHEMA"
    RENDERED_AS = "RENDERED_AS"
    SEMANTICALLY_SIMILAR = "SEMANTICALLY_SIMILAR"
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
    SUB_INTENT = "SUB_INTENT"
    NEGATES = "NEGATES"
    CORRECTS = "CORRECTS"
    CONDITIONAL_ON = "CONDITIONAL_ON"
    HAS_ROLE = "HAS_ROLE"
    CONTAINS_ITEM = "CONTAINS_ITEM"
    CONTAINS_PERSON = "CONTAINS_PERSON"
    CONTAINS_FILE = "CONTAINS_FILE"
    CONTAINS_METRIC = "CONTAINS_METRIC"
    CONTAINS_CHART = "CONTAINS_CHART"
    CONTAINS_TIMER = "CONTAINS_TIMER"
    CONTAINS_DIAGRAM = "CONTAINS_DIAGRAM"
    MEASURES = "MEASURES"
    VIEW_EXISTING = "VIEW_EXISTING"
    CREATE_DRAFT = "CREATE_DRAFT"
    FILTER_BY = "FILTER_BY"
    EXAMPLE_OF = "EXAMPLE_OF"
    HAS_ATTRIBUTE = "HAS_ATTRIBUTE"
    EXCLUDES = "EXCLUDES"
    REFERS_TO = "REFERS_TO"
    QUALIFIES = "QUALIFIES"
    APPLIES_TO = "APPLIES_TO"
    PRECEDES = "PRECEDES"
    BRANCHES_TO = "BRANCHES_TO"
    TRANSITIONS_TO = "TRANSITIONS_TO"
    SENDS_MESSAGE_TO = "SENDS_MESSAGE_TO"
    RELATION_TO = "RELATION_TO"


class ActionPolarity(str, enum.Enum):
    POSITIVE = "POSITIVE"
    NEGATED = "NEGATED"
    CONDITIONAL = "CONDITIONAL"
    CORRECTIVE = "CORRECTIVE"
    SELECTIVE_EXCLUSION = "SELECTIVE_EXCLUSION"
    AMBIGUOUS = "AMBIGUOUS"


class ExecutionPolicy(str, enum.Enum):
    VIEW = "VIEW"
    PREVIEW_DRAFT = "PREVIEW_DRAFT"
    COMMIT = "COMMIT"
    SUPPRESS_REJECT = "SUPPRESS_REJECT"
    CLARIFICATION_REQUIRED = "CLARIFICATION_REQUIRED"


class ProvenanceType(str, enum.Enum):
    SOURCE_DOCUMENT = "SOURCE_DOCUMENT"
    MACHINE_PROPOSAL = "MACHINE_PROPOSAL"
    EXPLICIT_PROMPT = "EXPLICIT_PROMPT"
    TEMPORAL_RESOLVED = "TEMPORAL_RESOLVED"
    CONTEXT_INFERRED = "CONTEXT_INFERRED"
    USER_CORRECTION = "USER_CORRECTION"
    DEFAULT_FALLBACK = "DEFAULT_FALLBACK"


class ValidationState(str, enum.Enum):
    VALID = "VALID"
    AMBIGUOUS = "AMBIGUOUS"
    MISSING_REQUIRED = "MISSING_REQUIRED"
    CONFLICTING = "CONFLICTING"
    UNSUPPORTED = "UNSUPPORTED"


@dataclass
class SemanticNode:
    id: str
    node_type: SemanticNodeType
    value: Any
    raw_text: str = ""
    span: Tuple[int, int] = (0, 0)
    attributes: Dict[str, Any] = field(default_factory=dict)
    provenance: ProvenanceType = ProvenanceType.EXPLICIT_PROMPT
    confidence: float = 1.0
    is_inferred: bool = False
    validation_state: ValidationState = ValidationState.VALID

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "node_type": self.node_type.value if isinstance(self.node_type, enum.Enum) else str(self.node_type),
            "value": self.value,
            "raw_text": self.raw_text,
            "span": list(self.span),
            "attributes": self.attributes,
            "provenance": self.provenance.value if isinstance(self.provenance, enum.Enum) else str(self.provenance),
            "confidence": round(self.confidence, 4),
            "is_inferred": self.is_inferred,
            "validation_state": self.validation_state.value if isinstance(self.validation_state, enum.Enum) else str(self.validation_state),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> SemanticNode:
        return cls(
            id=data["id"],
            node_type=SemanticNodeType(data["node_type"]),
            value=data.get("value"),
            raw_text=data.get("raw_text", ""),
            span=tuple(data.get("span", [0, 0])),
            attributes=data.get("attributes", {}),
            provenance=ProvenanceType(data.get("provenance", ProvenanceType.EXPLICIT_PROMPT)),
            confidence=data.get("confidence", 1.0),
            is_inferred=data.get("is_inferred", False),
            validation_state=ValidationState(data.get("validation_state", ValidationState.VALID)),
        )


@dataclass
class SemanticEdge:
    source: str
    relation: SemanticRelationType
    target: str
    confidence: float = 1.0
    provenance: str = "EXTRACTED"
    attributes: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source": self.source,
            "relation": self.relation.value if isinstance(self.relation, enum.Enum) else str(self.relation),
            "target": self.target,
            "confidence": round(self.confidence, 4),
            "provenance": self.provenance,
            "attributes": self.attributes,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> SemanticEdge:
        return cls(
            source=data["source"],
            relation=SemanticRelationType(data["relation"]),
            target=data["target"],
            confidence=data.get("confidence", 1.0),
            provenance=data.get("provenance", "EXTRACTED"),
            attributes=data.get("attributes", {}),
        )


@dataclass
class CanonicalSemanticGraph:
    """Canonical Semantic Graph representing full sentence semantics.
    
    Serves as the rigorous contract between Natural Language Understanding
    and Retrieval-First UI Component synthesis.
    """
    graph_id: str = field(default_factory=lambda: f"graph_{uuid.uuid4().hex[:8]}")
    version: str = "v6.0"
    query: str = ""
    language: Optional[str] = None
    action_polarity: ActionPolarity = ActionPolarity.POSITIVE
    execution_policy: ExecutionPolicy = ExecutionPolicy.PREVIEW_DRAFT
    nodes: Dict[str, SemanticNode] = field(default_factory=dict)
    edges: List[SemanticEdge] = field(default_factory=list)
    uncertainty_flags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def add_node(self, node: SemanticNode) -> None:
        self.nodes[node.id] = node

    def add_edge(
        self,
        source: str,
        relation: Any,
        target: Any,
        confidence: float = 1.0,
        provenance: str = "EXTRACTED",
        attributes: Optional[Dict[str, Any]] = None,
    ) -> SemanticEdge:
        if isinstance(target, (SemanticRelationType, str)) and isinstance(relation, str) and not isinstance(relation, SemanticRelationType) and isinstance(target, SemanticRelationType):
            relation, target = target, relation
        if isinstance(relation, str) and relation in SemanticRelationType.__members__:
            relation = SemanticRelationType[relation]
        edge = SemanticEdge(
            source=source,
            relation=relation,
            target=target,
            confidence=confidence,
            provenance=provenance,
            attributes=attributes or {},
        )
        self.edges.append(edge)
        return edge

    def get_node(self, node_id: str) -> Optional[SemanticNode]:
        return self.nodes.get(node_id)

    def get_nodes_by_type(self, node_type: SemanticNodeType) -> List[SemanticNode]:
        return [n for n in self.nodes.values() if n.node_type == node_type]

    def get_outgoing_edges(
        self,
        source_id: str,
        relation: Optional[SemanticRelationType] = None,
    ) -> List[SemanticEdge]:
        return [
            e for e in self.edges
            if e.source == source_id and (relation is None or e.relation == relation)
        ]

    def get_incoming_edges(
        self,
        target_id: str,
        relation: Optional[SemanticRelationType] = None,
    ) -> List[SemanticEdge]:
        return [
            e for e in self.edges
            if e.target == target_id and (relation is None or e.relation == relation)
        ]

    def get_targets(
        self,
        source_id: str,
        relation: Optional[SemanticRelationType] = None,
    ) -> List[SemanticNode]:
        """Returns all destination SemanticNodes connected from source_id."""
        targets: List[SemanticNode] = []
        for edge in self.get_outgoing_edges(source_id, relation):
            node = self.nodes.get(edge.target)
            if node and node not in targets:
                targets.append(node)
        return targets

    def get_sources(
        self,
        target_id: str,
        relation: Optional[SemanticRelationType] = None,
    ) -> List[SemanticNode]:
        """Returns all origin SemanticNodes connecting into target_id."""
        sources: List[SemanticNode] = []
        for edge in self.get_incoming_edges(target_id, relation):
            node = self.nodes.get(edge.source)
            if node and node not in sources:
                sources.append(node)
        return sources

    def get_nodes_by_role(self, role: str) -> List[SemanticNode]:
        """Returns all nodes assigned a specific semantic role either directly or via HAS_ROLE edge."""
        matching: List[SemanticNode] = []
        role_norm = role.lower().strip()
        for node in self.nodes.values():
            if node.attributes.get("semantic_role", "").lower().strip() == role_norm:
                matching.append(node)
                continue
            # Check HAS_ROLE edges
            for edge in self.get_outgoing_edges(node.id, SemanticRelationType.HAS_ROLE):
                target_node = self.nodes.get(edge.target)
                if target_node and str(target_node.value).lower().strip() == role_norm:
                    matching.append(node)
                    break
        return matching

    def remove_edge(self, source: str, relation: SemanticRelationType, target: str) -> bool:
        initial_len = len(self.edges)
        self.edges = [
            e for e in self.edges
            if not (e.source == source and e.relation == relation and e.target == target)
        ]
        return len(self.edges) < initial_len

    def remove_node(self, node_id: str) -> bool:
        if node_id in self.nodes:
            del self.nodes[node_id]
            self.edges = [e for e in self.edges if e.source != node_id and e.target != node_id]
            return True
        return False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "graph_id": self.graph_id,
            "version": self.version,
            "query": self.query,
            "language": self.language,
            "action_polarity": self.action_polarity.value if isinstance(self.action_polarity, enum.Enum) else str(self.action_polarity),
            "execution_policy": self.execution_policy.value if isinstance(self.execution_policy, enum.Enum) else str(self.execution_policy),
            "nodes": [n.to_dict() for n in self.nodes.values()],
            "edges": [e.to_dict() for e in self.edges],
            "uncertainty_flags": list(self.uncertainty_flags),
            "metadata": dict(self.metadata),
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> CanonicalSemanticGraph:
        graph = cls(
            graph_id=data.get("graph_id", f"graph_{uuid.uuid4().hex[:8]}"),
            version=data.get("version", "v6.0"),
            query=data.get("query", ""),
            language=data.get("language"),
            action_polarity=ActionPolarity(data.get("action_polarity", ActionPolarity.POSITIVE)),
            execution_policy=ExecutionPolicy(data.get("execution_policy", ExecutionPolicy.PREVIEW_DRAFT)),
            uncertainty_flags=data.get("uncertainty_flags", []),
            metadata=data.get("metadata", {}),
        )
        for n_data in data.get("nodes", []):
            graph.add_node(SemanticNode.from_dict(n_data))
        for e_data in data.get("edges", []):
            graph.edges.append(SemanticEdge.from_dict(e_data))
        return graph

    def to_mermaid(self) -> str:
        """Renders the semantic graph in Mermaid diagram format."""
        lines = ["flowchart TD"]
        for node in self.nodes.values():
            label = f"{node.node_type.value}: {str(node.value)[:20]}"
            # Escape quotes
            clean_label = label.replace('"', "'")
            lines.append(f'    {node.id}["{clean_label}"]')
        for edge in self.edges:
            lines.append(f"    {edge.source} -->|{edge.relation.value}| {edge.target}")
        return "\n".join(lines)
