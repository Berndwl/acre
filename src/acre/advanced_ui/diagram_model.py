"""Canonical Diagram Model (CDM) for ACRE Generative UI (v7.0-GA).

Defines a typed, language-agnostic intermediate representation for diagrams
bridging natural-language semantic graphs and deterministic diagram renderers
(Mermaid.js, interactive canvas/SVG graph editors).

Supports Tier 1 and Tier 2 diagram paradigms:
- Tier 1: Flowchart, Sequence, State Machine, Entity-Relationship (ERD)
- Tier 2: Gantt Chart, Class Diagram, Mind Map

Crucially, CDM validation distinguishes UI layout constraints (which must be DAGs)
from diagram graph topology (where cycles/loops are normal and expected in flowcharts
and state machines).
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple


class DiagramType(str, enum.Enum):
    """Supported diagram types across Tier 1 and Tier 2."""
    FLOWCHART = "flowchart"
    SEQUENCE = "sequence"
    STATE = "state"
    ER = "er"
    GANTT = "gantt"
    CLASS = "class"
    MINDMAP = "mindmap"


class NodeKind(str, enum.Enum):
    """Semantic and structural role of a diagram node."""
    PROCESS = "process"
    DECISION = "decision"
    START = "start"
    END = "end"
    ACTOR = "actor"
    PARTICIPANT = "participant"
    STATE = "state"
    ENTITY = "entity"
    DATABASE = "database"
    SUBROUTINE = "subroutine"
    NOTE = "note"
    TOPIC = "topic"
    TASK = "task"
    CLASS_DEF = "class_def"


class EdgeKind(str, enum.Enum):
    """Semantic connection type between diagram nodes."""
    DIRECTED = "directed"
    CONDITIONAL_TRUE = "conditional_true"
    CONDITIONAL_FALSE = "conditional_false"
    BIDIRECTIONAL = "bidirectional"
    SYNC_MESSAGE = "sync_message"
    ASYNC_MESSAGE = "async_message"
    REPLY = "reply"
    TRANSITION = "transition"
    ONE_TO_ONE = "one_to_one"
    ONE_TO_MANY = "one_to_many"
    MANY_TO_MANY = "many_to_many"
    DEPENDENCY = "dependency"
    SUBTOPIC = "subtopic"
    INHERITANCE = "inheritance"


@dataclass
class DiagramNode:
    """A single node or participant in a diagram."""
    id: str
    label: str
    kind: NodeKind = NodeKind.PROCESS
    shape: Optional[str] = None  # e.g., "rect", "diamond", "rounded", "circle", "cylinder", "subroutine"
    group: Optional[str] = None  # subgraph or cluster ID
    properties: Dict[str, Any] = field(default_factory=dict)
    position: Optional[Dict[str, float]] = None  # {"x": float, "y": float} for visual canvas

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "kind": self.kind.value if isinstance(self.kind, enum.Enum) else str(self.kind),
            "shape": self.shape,
            "group": self.group,
            "properties": self.properties,
            "position": self.position,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> DiagramNode:
        kind_raw = data.get("kind", NodeKind.PROCESS.value)
        try:
            kind = NodeKind(kind_raw)
        except ValueError:
            kind = NodeKind.PROCESS

        return cls(
            id=data["id"],
            label=data.get("label", data["id"]),
            kind=kind,
            shape=data.get("shape"),
            group=data.get("group"),
            properties=data.get("properties", {}),
            position=data.get("position"),
        )


@dataclass
class DiagramEdge:
    """A directed, conditional, or relational connection between diagram nodes."""
    id: str
    source: str
    target: str
    kind: EdgeKind = EdgeKind.DIRECTED
    label: Optional[str] = None
    condition: Optional[str] = None
    style: str = "solid"  # "solid", "dotted", "thick"
    properties: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "source": self.source,
            "target": self.target,
            "kind": self.kind.value if isinstance(self.kind, enum.Enum) else str(self.kind),
            "label": self.label,
            "condition": self.condition,
            "style": self.style,
            "properties": self.properties,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> DiagramEdge:
        kind_raw = data.get("kind", EdgeKind.DIRECTED.value)
        try:
            kind = EdgeKind(kind_raw)
        except ValueError:
            kind = EdgeKind.DIRECTED

        return cls(
            id=data.get("id", f"edge_{data['source']}_{data['target']}"),
            source=data["source"],
            target=data["target"],
            kind=kind,
            label=data.get("label"),
            condition=data.get("condition"),
            style=data.get("style", "solid"),
            properties=data.get("properties", {}),
        )


@dataclass
class DiagramSubgraph:
    """A logical grouping or cluster of nodes (e.g., swimlane or module)."""
    id: str
    title: str
    node_ids: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "node_ids": list(self.node_ids),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> DiagramSubgraph:
        return cls(
            id=data["id"],
            title=data.get("title", data["id"]),
            node_ids=list(data.get("node_ids", [])),
        )


@dataclass
class CanonicalDiagramModel:
    """Universal typed model describing diagram structure, topology, and metadata."""
    diagram_type: DiagramType = DiagramType.FLOWCHART
    title: Optional[str] = None
    direction: str = "TD"  # "TD" (top-down), "LR" (left-right), "BT", "RL"
    nodes: List[DiagramNode] = field(default_factory=list)
    edges: List[DiagramEdge] = field(default_factory=list)
    subgraphs: List[DiagramSubgraph] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def get_node(self, node_id: str) -> Optional[DiagramNode]:
        for n in self.nodes:
            if n.id == node_id:
                return n
        return None

    def get_edge(self, edge_id: str) -> Optional[DiagramEdge]:
        for e in self.edges:
            if e.id == edge_id:
                return e
        return None

    def add_node(self, node: DiagramNode) -> None:
        if self.get_node(node.id) is None:
            self.nodes.append(node)
        else:
            # Replace existing node
            for i, n in enumerate(self.nodes):
                if n.id == node.id:
                    self.nodes[i] = node
                    break

    def remove_node(self, node_id: str) -> bool:
        initial_len = len(self.nodes)
        self.nodes = [n for n in self.nodes if n.id != node_id]
        if len(self.nodes) < initial_len:
            # Also clean up incident edges
            self.edges = [e for e in self.edges if e.source != node_id and e.target != node_id]
            # Clean up subgraph references
            for sg in self.subgraphs:
                if node_id in sg.node_ids:
                    sg.node_ids.remove(node_id)
            return True
        return False

    def add_edge(self, edge: DiagramEdge) -> None:
        # Avoid duplicate edge IDs
        self.edges = [e for e in self.edges if e.id != edge.id]
        self.edges.append(edge)

    def remove_edge(self, edge_id: str) -> bool:
        initial_len = len(self.edges)
        self.edges = [e for e in self.edges if e.id != edge_id]
        return len(self.edges) < initial_len

    def get_outgoing_edges(self, node_id: str) -> List[DiagramEdge]:
        return [e for e in self.edges if e.source == node_id]

    def get_incoming_edges(self, node_id: str) -> List[DiagramEdge]:
        return [e for e in self.edges if e.target == node_id]

    def insert_node_between(
        self,
        new_node: DiagramNode,
        source_id: str,
        target_id: str,
        edge_label: Optional[str] = None,
    ) -> None:
        """Splits an existing connection between source and target, inserting new_node."""
        self.add_node(new_node)
        # Find existing edge(s) from source to target
        existing = [e for e in self.edges if e.source == source_id and e.target == target_id]
        if existing:
            orig_edge = existing[0]
            self.remove_edge(orig_edge.id)
            # Create source -> new_node
            e1 = DiagramEdge(
                id=f"edge_{source_id}_{new_node.id}",
                source=source_id,
                target=new_node.id,
                kind=orig_edge.kind,
                label=orig_edge.label,
                style=orig_edge.style,
            )
            self.add_edge(e1)
            # Create new_node -> target
            e2 = DiagramEdge(
                id=f"edge_{new_node.id}_{target_id}",
                source=new_node.id,
                target=target_id,
                kind=EdgeKind.DIRECTED,
                label=edge_label,
            )
            self.add_edge(e2)
        else:
            # If no direct edge, simply connect source -> new_node -> target
            self.add_edge(
                DiagramEdge(
                    id=f"edge_{source_id}_{new_node.id}",
                    source=source_id,
                    target=new_node.id,
                    kind=EdgeKind.DIRECTED,
                )
            )
            self.add_edge(
                DiagramEdge(
                    id=f"edge_{new_node.id}_{target_id}",
                    source=new_node.id,
                    target=target_id,
                    kind=EdgeKind.DIRECTED,
                    label=edge_label,
                )
            )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "diagram_type": self.diagram_type.value if isinstance(self.diagram_type, enum.Enum) else str(self.diagram_type),
            "title": self.title,
            "direction": self.direction,
            "nodes": [n.to_dict() for n in self.nodes],
            "edges": [e.to_dict() for e in self.edges],
            "subgraphs": [sg.to_dict() for sg in self.subgraphs],
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> CanonicalDiagramModel:
        type_raw = data.get("diagram_type", DiagramType.FLOWCHART.value)
        try:
            d_type = DiagramType(type_raw)
        except ValueError:
            d_type = DiagramType.FLOWCHART

        model = cls(
            diagram_type=d_type,
            title=data.get("title"),
            direction=data.get("direction", "TD"),
            nodes=[DiagramNode.from_dict(n) for n in data.get("nodes", [])],
            edges=[DiagramEdge.from_dict(e) for e in data.get("edges", [])],
            subgraphs=[DiagramSubgraph.from_dict(sg) for sg in data.get("subgraphs", [])],
            metadata=data.get("metadata", {}),
        )
        return model


class DiagramValidator:
    """Validates structural correctness of a CanonicalDiagramModel.

    Allows intentional cycles in flowcharts and state diagrams, while verifying
    node reference integrity, non-empty IDs, and type-specific rules.
    """

    @classmethod
    def validate(cls, model: CanonicalDiagramModel) -> Tuple[bool, List[str]]:
        errors: List[str] = []
        node_ids = set()

        if not model.nodes:
            errors.append("Diagram has no nodes.")

        for n in model.nodes:
            if not n.id or not str(n.id).strip():
                errors.append("Encountered node with empty ID.")
            elif n.id in node_ids:
                errors.append(f"Duplicate node ID: '{n.id}'.")
            node_ids.add(n.id)

        for e in model.edges:
            if e.source not in node_ids:
                errors.append(f"Edge '{e.id}' references non-existent source node: '{e.source}'.")
            if e.target not in node_ids:
                errors.append(f"Edge '{e.id}' references non-existent target node: '{e.target}'.")

        # Type-specific rules
        if model.diagram_type == DiagramType.SEQUENCE:
            # Participants/actors must be at least 2 for meaningful sequence
            participants = [n for n in model.nodes if n.kind in (NodeKind.ACTOR, NodeKind.PARTICIPANT, NodeKind.PROCESS)]
            if len(participants) < 2 and len(model.nodes) < 2:
                errors.append("Sequence diagram requires at least 2 participants/actors.")

        elif model.diagram_type == DiagramType.FLOWCHART:
            # Decision nodes should ideally have outgoing edges
            for n in model.nodes:
                if n.kind == NodeKind.DECISION:
                    out = model.get_outgoing_edges(n.id)
                    if len(out) == 0:
                        errors.append(f"Decision node '{n.id}' has no outgoing branch edges.")

        elif model.diagram_type == DiagramType.ER:
            # ER diagrams require entities
            entities = [n for n in model.nodes if n.kind == NodeKind.ENTITY]
            if len(entities) == 0:
                errors.append("Entity-Relationship diagram requires at least one ENTITY node.")

        return len(errors) == 0, errors
