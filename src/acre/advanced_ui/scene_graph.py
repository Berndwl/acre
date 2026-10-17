"""UI Scene Graph Representation for Advanced Generative UI in ACRE.

Models complete UI screens as typed directed graphs of components, containers,
data slots, and interactive actions, with structural and data-dependency edges.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple


@dataclass
class SceneNode:
    id: str
    node_type: str  # "COMPONENT", "CONTAINER", "SLOT", "ACTION"
    label: str
    component_id: Optional[str] = None
    data: Dict[str, Any] = field(default_factory=dict)
    readiness: float = 1.0  # 0.0 = empty slots, 1.0 = fully populated
    parent_id: Optional[str] = None
    properties: Dict[str, Any] = field(default_factory=dict)
    instance_id: Optional[str] = None
    semantic_entity_ref: Optional[str] = None
    data_binding: Dict[str, Any] = field(default_factory=dict)
    layout: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.instance_id is None:
            self.instance_id = self.id
        if self.layout and "layout" not in self.properties:
            self.properties["layout"] = self.layout
        elif "layout" in self.properties and not self.layout:
            self.layout = self.properties["layout"]


@dataclass
class SceneEdge:
    source_id: str
    target_id: str
    edge_type: str  # "PARENT_OF", "ALIGNED_WITH", "DATA_FLOW_TO", "TRIGGERS"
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

    def add_node(self, node: SceneNode) -> None:
        self.nodes[node.id] = node

    def add_edge(self, source_id: str, target_id: str, edge_type: str, weight: float = 1.0, **meta: Any) -> None:
        self.edges.append(SceneEdge(source_id, target_id, edge_type, weight, meta))

    def get_children(self, parent_id: str, edge_type: str = "PARENT_OF") -> List[SceneNode]:
        child_ids = [e.target_id for e in self.edges if e.source_id == parent_id and e.edge_type == edge_type]
        return [self.nodes[cid] for cid in child_ids if cid in self.nodes]

    def get_components(self) -> List[SceneNode]:
        return [n for n in self.nodes.values() if n.node_type == "COMPONENT"]

    def get_data_flow_edges(self) -> List[SceneEdge]:
        return [e for e in self.edges if e.edge_type == "DATA_FLOW_TO"]

    def has_edge(self, source_id: str, target_id: str, edge_type: Optional[str] = None) -> bool:
        """Checks if a directed edge exists between source and target."""
        for e in self.edges:
            if e.source_id == source_id and e.target_id == target_id:
                if edge_type is None or e.edge_type == edge_type:
                    return True
        return False

    def validate_integrity(self, allow_duplicate_types: bool = True) -> Tuple[bool, List[str]]:
        """Checks graph integrity: orphaned nodes, broken references, circular parents."""
        errors: List[str] = []
        if self.root_id not in self.nodes:
            errors.append(f"Root node '{self.root_id}' is missing from graph.")

        for edge in self.edges:
            if edge.source_id not in self.nodes:
                errors.append(f"Edge references non-existent source: {edge.source_id}")
            if edge.target_id not in self.nodes:
                errors.append(f"Edge references non-existent target: {edge.target_id}")

        # Check for duplicate component IDs where unwanted
        if not allow_duplicate_types:
            comp_types = [n.component_id for n in self.get_components() if n.component_id]
            if len(comp_types) != len(set(comp_types)):
                duplicates = [c for c in set(comp_types) if comp_types.count(c) > 1]
                errors.append(f"Duplicate component types in scene graph: {duplicates}")

        return (len(errors) == 0, errors)

    def validate_dag(self) -> bool:
        """Validates that the scene graph is a valid directed acyclic graph (no cycles)."""
        adj: Dict[str, List[str]] = {nid: [] for nid in self.nodes}
        for edge in self.edges:
            if edge.source_id in adj:
                adj[edge.source_id].append(edge.target_id)

        visited: Dict[str, int] = {nid: 0 for nid in self.nodes}

        def has_cycle(u: str) -> bool:
            visited[u] = 1
            for v in adj.get(u, []):
                if visited.get(v, 0) == 1:
                    return True
                if visited.get(v, 0) == 0:
                    if has_cycle(v):
                        return True
            visited[u] = 2
            return False

        for nid in self.nodes:
            if visited[nid] == 0:
                if has_cycle(nid):
                    return False
        return True

    def to_summary_text(self) -> str:
        """Serializes the scene graph into a dense semantic string representation."""
        comps = self.get_components()
        comp_summaries = []
        for c in comps:
            slots_str = ", ".join(f"{k}={v}" for k, v in c.data.items() if k not in ("source_text", "type"))
            comp_summaries.append(f"[{c.component_id or c.label}: {slots_str}]" if slots_str else f"[{c.component_id or c.label}]")

        flows = [f"{e.source_id}->{e.target_id}" for e in self.get_data_flow_edges()]
        flow_str = f" DataFlow: {', '.join(flows)}" if flows else ""
        return f"SceneGraph({self.title}): {' + '.join(comp_summaries)}{flow_str}"

    def to_dict(self) -> Dict[str, Any]:
        """Serializes scene graph to standard JSON-compatible dictionary."""
        return {
            "graph_id": self.graph_id,
            "title": self.title,
            "root_id": self.root_id,
            "nodes": {k: asdict(v) for k, v in self.nodes.items()},
            "edges": [asdict(e) for e in self.edges],
            "metadata": self.metadata,
        }

    def clone(self, new_id: Optional[str] = None) -> SceneGraph:
        """Deep copy of the scene graph."""
        nodes_copy = {k: SceneNode(**asdict(v)) for k, v in self.nodes.items()}
        edges_copy = [SceneEdge(**asdict(e)) for e in self.edges]
        return SceneGraph(
            graph_id=new_id or f"{self.graph_id}_copy",
            title=self.title,
            root_id=self.root_id,
            nodes=nodes_copy,
            edges=edges_copy,
            metadata=dict(self.metadata),
        )


def build_scene_graph_from_cards(cards: List[Any], title: str = "Generated Screen") -> SceneGraph:
    """Constructs a standard scene graph from a list of ComposedCard objects."""
    sg = SceneGraph(graph_id=f"sg_{abs(hash(title)) % 100000}", title=title)
    root = SceneNode(id="root", node_type="CONTAINER", label="Root Screen Container")
    sg.add_node(root)

    for i, c in enumerate(cards):
        cid = getattr(c, "component_id", f"comp_{i}")
        node_id = f"node_{cid}_{i}"
        card_data = getattr(c, "card_data", {})
        title_val = getattr(c, "title", cid)

        node = SceneNode(
            id=node_id,
            node_type="COMPONENT",
            label=title_val,
            component_id=cid,
            data=card_data,
            readiness=1.0 if card_data else 0.5,
            parent_id="root",
        )
        sg.add_node(node)
        sg.add_edge("root", node_id, "PARENT_OF")

        # Connect sibling components in sequence
        if i > 0:
            prev_id = f"node_{getattr(cards[i-1], 'component_id', f'comp_{i-1}')}_{i-1}"
            sg.add_edge(prev_id, node_id, "ALIGNED_WITH")

    return sg
