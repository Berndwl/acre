"""
ACRE-RW: Lightweight Repository Graph.
Extracts and maintains structural relationships between files, modules, classes, functions, and tests.

Epistemic Guardrail:
    This graph provides structural context and search heuristics.
    It must NEVER be mistaken for empirical ground truth about runtime behavior.
"""

from __future__ import annotations
import os
import ast
import re
from enum import Enum
from typing import Dict, List, Any, Optional, Set, Tuple
from dataclasses import dataclass, field


class NodeType(str, Enum):
    FILE = "FILE"
    MODULE = "MODULE"
    CLASS = "CLASS"
    FUNCTION = "FUNCTION"
    TEST = "TEST"
    ENDPOINT = "ENDPOINT"
    SERVICE = "SERVICE"
    CONFIG = "CONFIG"
    DEPENDENCY = "DEPENDENCY"


class RelationType(str, Enum):
    CALLS = "CALLS"
    IMPORTS = "IMPORTS"
    TESTS = "TESTS"
    DEPENDS_ON = "DEPENDS_ON"
    READS_CONFIG = "READS_CONFIG"
    WRITES_STATE = "WRITES_STATE"
    HANDLES_ROUTE = "HANDLES_ROUTE"
    CHANGED_WITH = "CHANGED_WITH"
    FAILED_WITH = "FAILED_WITH"


@dataclass
class GraphNode:
    id: str
    node_type: NodeType
    name: str
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    properties: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "node_type": self.node_type.value,
            "name": self.name,
            "file_path": self.file_path,
            "line_number": self.line_number,
            "properties": self.properties,
        }


@dataclass
class GraphEdge:
    source_id: str
    target_id: str
    relation: RelationType
    weight: float = 1.0
    properties: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source_id": self.source_id,
            "target_id": self.target_id,
            "relation": self.relation.value,
            "weight": self.weight,
            "properties": self.properties,
        }


class RepositoryGraph:
    """
    In-memory graph of code structure and dependencies.
    """

    def __init__(self):
        self.nodes: Dict[str, GraphNode] = {}
        self.edges: List[GraphEdge] = []
        self._adj_out: Dict[str, List[GraphEdge]] = {}
        self._adj_in: Dict[str, List[GraphEdge]] = {}

    def add_node(self, node: GraphNode):
        self.nodes[node.id] = node
        if node.id not in self._adj_out:
            self._adj_out[node.id] = []
        if node.id not in self._adj_in:
            self._adj_in[node.id] = []

    def add_edge(self, edge: GraphEdge):
        self.edges.append(edge)
        if edge.source_id not in self._adj_out:
            self._adj_out[edge.source_id] = []
        if edge.target_id not in self._adj_in:
            self._adj_in[edge.target_id] = []
        self._adj_out[edge.source_id].append(edge)
        self._adj_in[edge.target_id].append(edge)

    def get_node(self, node_id: str) -> Optional[GraphNode]:
        return self.nodes.get(node_id)

    def neighbors(self, node_id: str, direction: str = "both") -> List[GraphNode]:
        res: Set[str] = set()
        if direction in ("out", "both") and node_id in self._adj_out:
            for e in self._adj_out[node_id]:
                res.add(e.target_id)
        if direction in ("in", "both") and node_id in self._adj_in:
            for e in self._adj_in[node_id]:
                res.add(e.source_id)
        return [self.nodes[nid] for nid in res if nid in self.nodes]

    def find_reachable_subsystem(self, start_node_ids: List[str], max_depth: int = 2) -> List[GraphNode]:
        """
        Traverses outward from start nodes (e.g. failing test) to collect relevant micro-world nodes.
        """
        visited: Set[str] = set(start_node_ids)
        frontier: List[Tuple[str, int]] = [(nid, 0) for nid in start_node_ids if nid in self.nodes]

        while frontier:
            curr_id, depth = frontier.pop(0)
            if depth >= max_depth:
                continue
            for e in self._adj_out.get(curr_id, []):
                if e.target_id not in visited and e.target_id in self.nodes:
                    visited.add(e.target_id)
                    frontier.append((e.target_id, depth + 1))
            for e in self._adj_in.get(curr_id, []):
                if e.source_id not in visited and e.source_id in self.nodes:
                    visited.add(e.source_id)
                    frontier.append((e.source_id, depth + 1))

        return [self.nodes[nid] for nid in visited if nid in self.nodes]

    @classmethod
    def build_from_directory(cls, root_dir: str, max_files: int = 200) -> RepositoryGraph:
        """
        Scans a repository directory, parsing Python ASTs and file relations.
        Falls back to regex for non-Python or unparseable files.
        """
        graph = cls()
        collected_files = 0

        for root, dirs, files in os.walk(root_dir):
            # Skip hidden / venv dirs
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("venv", ".venv", "__pycache__", "build", "dist")]
            for f in files:
                if f.endswith((".py", ".js", ".ts", ".go", ".json", ".yaml", ".yml")):
                    full_p = os.path.join(root, f)
                    rel_p = os.path.relpath(full_p, root_dir).replace("\\", "/")
                    is_test = "test" in f.lower() or "tests/" in rel_p.lower()

                    node_type = NodeType.TEST if is_test else (NodeType.CONFIG if f.endswith((".json", ".yaml", ".yml")) else NodeType.FILE)
                    file_node = GraphNode(
                        id=f"file:{rel_p}",
                        node_type=node_type,
                        name=f,
                        file_path=rel_p,
                    )
                    graph.add_node(file_node)

                    # Parse Python symbols if .py
                    if f.endswith(".py"):
                        cls._parse_python_file(graph, full_p, rel_p, file_node.id)

                    collected_files += 1
                    if collected_files >= max_files:
                        break
            if collected_files >= max_files:
                break

        return graph

    @classmethod
    def _parse_python_file(cls, graph: RepositoryGraph, full_path: str, rel_path: str, file_node_id: str):
        try:
            with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            tree = ast.parse(content, filename=rel_path)
        except Exception:
            return

        for stmt in ast.walk(tree):
            if isinstance(stmt, ast.FunctionDef) or isinstance(stmt, ast.AsyncFunctionDef):
                fn_name = stmt.name
                fn_id = f"fn:{rel_path}::{fn_name}"
                is_test_fn = fn_name.startswith("test_")
                fn_node = GraphNode(
                    id=fn_id,
                    node_type=NodeType.TEST if is_test_fn else NodeType.FUNCTION,
                    name=fn_name,
                    file_path=rel_path,
                    line_number=stmt.lineno,
                )
                graph.add_node(fn_node)
                graph.add_edge(GraphEdge(source_id=file_node_id, target_id=fn_id, relation=RelationType.DEPENDS_ON))

            elif isinstance(stmt, ast.ClassDef):
                cls_name = stmt.name
                cls_id = f"class:{rel_path}::{cls_name}"
                cls_node = GraphNode(
                    id=cls_id,
                    node_type=NodeType.CLASS,
                    name=cls_name,
                    file_path=rel_path,
                    line_number=stmt.lineno,
                )
                graph.add_node(cls_node)
                graph.add_edge(GraphEdge(source_id=file_node_id, target_id=cls_id, relation=RelationType.DEPENDS_ON))

            elif isinstance(stmt, ast.Import):
                for alias in stmt.names:
                    mod_id = f"module:{alias.name}"
                    if mod_id not in graph.nodes:
                        graph.add_node(GraphNode(id=mod_id, node_type=NodeType.MODULE, name=alias.name))
                    graph.add_edge(GraphEdge(source_id=file_node_id, target_id=mod_id, relation=RelationType.IMPORTS))

            elif isinstance(stmt, ast.ImportFrom):
                if stmt.module:
                    mod_id = f"module:{stmt.module}"
                    if mod_id not in graph.nodes:
                        graph.add_node(GraphNode(id=mod_id, node_type=NodeType.MODULE, name=stmt.module))
                    graph.add_edge(GraphEdge(source_id=file_node_id, target_id=mod_id, relation=RelationType.IMPORTS))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "node_count": len(self.nodes),
            "edge_count": len(self.edges),
            "nodes": [n.to_dict() for n in self.nodes.values()][:100], # preview
            "edges": [e.to_dict() for e in self.edges][:100],
        }
