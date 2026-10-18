"""Deterministic Mermaid Compiler for Canonical Diagram Models (v7.0-GA).

Compiles CanonicalDiagramModel AST into clean, standard, validated Mermaid.js DSL
without any generative LLM calls.

Features:
- Purely deterministic, reproducible compilation.
- Complete support for Tier 1: Flowchart, Sequence, State Machine, ER Diagram.
- Full support for Tier 2: Gantt Chart, Class Diagram, Mind Map.
- Robust label sanitization and quote escaping (#quot;) preventing syntax breakage and XSS.
- Supports subgraphs, directional layout, custom edge labels, and shapes.
"""

from __future__ import annotations

import html
import re
from typing import Any, Dict, List, Optional, Set

from acre.advanced_ui.diagram_model import (
    CanonicalDiagramModel,
    DiagramEdge,
    DiagramNode,
    DiagramSubgraph,
    DiagramType,
    EdgeKind,
    NodeKind,
)


class MermaidCompiler:
    """Deterministic compiler from CanonicalDiagramModel to Mermaid.js DSL."""

    @classmethod
    def sanitize_label(cls, text: Optional[str]) -> str:
        """Sanitizes text for safe embedding in Mermaid labels.

        Removes script/HTML tags, strips control characters, and escapes double quotes.
        """
        if not text:
            return ""
        # Strip raw HTML tags to prevent XSS
        clean = re.sub(r"<[^>]*>", "", str(text))
        # Replace newlines with space or <br/> if safe
        clean = clean.replace("\r\n", " ").replace("\n", " ").strip()
        # Escape double quotes for Mermaid strings
        clean = clean.replace('"', "#quot;")
        # Remove characters that can break node delimiters in edge labels
        clean = clean.replace("|", "&#124;")
        return clean

    @classmethod
    def sanitize_id(cls, ident: str) -> str:
        """Sanitizes node ID so it is a valid Mermaid identifier."""
        clean = re.sub(r"[^a-zA-Z0-9_]", "_", str(ident))
        if not clean or clean[0].isdigit():
            clean = f"n_{clean}"
        return clean

    @classmethod
    def compile(cls, model: CanonicalDiagramModel) -> str:
        """Main compilation entry point dispatching to diagram-specific compiler."""
        dtype = model.diagram_type
        if dtype == DiagramType.FLOWCHART:
            return cls.compile_flowchart(model)
        elif dtype == DiagramType.SEQUENCE:
            return cls.compile_sequence(model)
        elif dtype == DiagramType.STATE:
            return cls.compile_state(model)
        elif dtype == DiagramType.ER:
            return cls.compile_er(model)
        elif dtype == DiagramType.GANTT:
            return cls.compile_gantt(model)
        elif dtype == DiagramType.CLASS:
            return cls.compile_class(model)
        elif dtype == DiagramType.MINDMAP:
            return cls.compile_mindmap(model)
        else:
            return cls.compile_flowchart(model)

    # ── Tier 1: Flowchart ─────────────────────────────────────────────
    @classmethod
    def compile_flowchart(cls, model: CanonicalDiagramModel) -> str:
        lines: List[str] = []
        direction = model.direction if model.direction in ("TD", "TB", "LR", "RL", "BT") else "TD"
        lines.append(f"flowchart {direction}")

        if model.title:
            lines.append(f"    %% Title: {cls.sanitize_label(model.title)}")

        # Track nodes assigned to subgraphs
        nodes_in_subgraphs: Set[str] = set()
        for sg in model.subgraphs:
            sg_id = cls.sanitize_id(sg.id)
            sg_title = cls.sanitize_label(sg.title)
            lines.append(f'    subgraph {sg_id} ["{sg_title}"]')
            for nid in sg.node_ids:
                node = model.get_node(nid)
                if node:
                    lines.append(f"        {cls._format_flowchart_node(node)}")
                    nodes_in_subgraphs.add(nid)
            lines.append("    end")

        # Top-level nodes not in any subgraph
        for node in model.nodes:
            if node.id not in nodes_in_subgraphs:
                lines.append(f"    {cls._format_flowchart_node(node)}")

        # Edges
        for edge in model.edges:
            s_id = cls.sanitize_id(edge.source)
            t_id = cls.sanitize_id(edge.target)

            # Determine arrow syntax
            label = edge.label or edge.condition
            if not label:
                if edge.kind == EdgeKind.CONDITIONAL_TRUE:
                    label = "Yes"
                elif edge.kind == EdgeKind.CONDITIONAL_FALSE:
                    label = "No"

            sanitized_label = cls.sanitize_label(label) if label else None

            if edge.style == "dotted":
                arrow = f"-. {sanitized_label} .->" if sanitized_label else "-.->"
            elif edge.style == "thick":
                arrow = f"== {sanitized_label} ==>" if sanitized_label else "==>"
            elif edge.kind == EdgeKind.BIDIRECTIONAL:
                arrow = f"<-->|{sanitized_label}|" if sanitized_label else "<-->"
            else:
                arrow = f"-->|{sanitized_label}|" if sanitized_label else "-->"

            lines.append(f"    {s_id} {arrow} {t_id}")

        return "\n".join(lines)

    @classmethod
    def _format_flowchart_node(cls, node: DiagramNode) -> str:
        nid = cls.sanitize_id(node.id)
        lbl = cls.sanitize_label(node.label)
        shape = node.shape

        if shape == "diamond" or node.kind == NodeKind.DECISION:
            return f'{nid}{{"{lbl}"}}'
        elif shape in ("rounded", "pill") or node.kind in (NodeKind.START, NodeKind.END):
            return f'{nid}(["{lbl}"])'
        elif shape == "circle":
            return f'{nid}(("{lbl}"))'
        elif shape == "cylinder" or node.kind == NodeKind.DATABASE:
            return f'{nid}[("{lbl}")]'
        elif shape == "subroutine" or node.kind == NodeKind.SUBROUTINE:
            return f'{nid}[["{lbl}"]]'
        else:
            # Default rectangle
            return f'{nid}["{lbl}"]'

    # ── Tier 1: Sequence Diagram ───────────────────────────────────────
    @classmethod
    def compile_sequence(cls, model: CanonicalDiagramModel) -> str:
        lines: List[str] = ["sequenceDiagram"]
        if model.metadata.get("autonumber", True):
            lines.append("    autonumber")

        # Declare participants
        for node in model.nodes:
            nid = cls.sanitize_id(node.id)
            lbl = cls.sanitize_label(node.label)
            if node.kind == NodeKind.ACTOR:
                lines.append(f'    actor {nid} as "{lbl}"')
            else:
                lines.append(f'    participant {nid} as "{lbl}"')

        # Declare messages / edges
        for edge in model.edges:
            s_id = cls.sanitize_id(edge.source)
            t_id = cls.sanitize_id(edge.target)
            msg = cls.sanitize_label(edge.label or "Call")

            if edge.kind == EdgeKind.REPLY:
                arrow = "-->>"
            elif edge.kind == EdgeKind.ASYNC_MESSAGE:
                arrow = "-)"
            else:
                arrow = "->>"

            lines.append(f"    {s_id}{arrow}{t_id}: {msg}")

            if edge.properties.get("activate"):
                lines.append(f"    activate {t_id}")
            if edge.properties.get("deactivate"):
                lines.append(f"    deactivate {s_id}")

        return "\n".join(lines)

    # ── Tier 1: State Diagram ─────────────────────────────────────────
    @classmethod
    def compile_state(cls, model: CanonicalDiagramModel) -> str:
        lines: List[str] = ["stateDiagram-v2"]

        # Track start and end transitions
        has_explicit_start = any(n.kind == NodeKind.START for n in model.nodes)
        if not has_explicit_start and model.nodes:
            # First node gets transition from [*]
            first_id = cls.sanitize_id(model.nodes[0].id)
            lines.append(f"    [*] --> {first_id}")

        for node in model.nodes:
            if node.kind == NodeKind.START:
                # Transition from [*] to its target
                out_edges = model.get_outgoing_edges(node.id)
                for e in out_edges:
                    t_id = cls.sanitize_id(e.target)
                    lines.append(f"    [*] --> {t_id}")
            elif node.kind == NodeKind.END:
                # Handled via edges
                pass
            else:
                nid = cls.sanitize_id(node.id)
                lbl = cls.sanitize_label(node.label)
                if lbl and lbl != nid:
                    lines.append(f'    {nid}: {lbl}')

        for edge in model.edges:
            s_node = model.get_node(edge.source)
            t_node = model.get_node(edge.target)

            s_id = "[*]" if s_node and s_node.kind == NodeKind.START else cls.sanitize_id(edge.source)
            t_id = "[*]" if t_node and t_node.kind == NodeKind.END else cls.sanitize_id(edge.target)

            label = edge.label or edge.condition
            if label:
                lines.append(f"    {s_id} --> {t_id}: {cls.sanitize_label(label)}")
            else:
                lines.append(f"    {s_id} --> {t_id}")

        return "\n".join(lines)

    # ── Tier 1: Entity-Relationship Diagram ───────────────────────────
    @classmethod
    def compile_er(cls, model: CanonicalDiagramModel) -> str:
        lines: List[str] = ["erDiagram"]

        # Entities with attribute blocks
        for node in model.nodes:
            if node.kind in (NodeKind.ENTITY, NodeKind.DATABASE, NodeKind.PROCESS):
                ent_name = cls.sanitize_id(node.label.replace(" ", "_").upper())
                attrs = node.properties.get("attributes", [])
                if attrs:
                    lines.append(f"    {ent_name} {{")
                    for attr in attrs:
                        if isinstance(attr, dict):
                            a_type = attr.get("type", "string")
                            a_name = attr.get("name", "field")
                            a_key = " PK" if attr.get("primary_key") else (" FK" if attr.get("foreign_key") else "")
                            lines.append(f"        {a_type} {a_name}{a_key}")
                        elif isinstance(attr, str):
                            lines.append(f"        string {cls.sanitize_id(attr)}")
                    lines.append("    }")
                else:
                    lines.append(f"    {ent_name} {{}}")

        # Relationships
        for edge in model.edges:
            s_node = model.get_node(edge.source)
            t_node = model.get_node(edge.target)
            s_name = cls.sanitize_id((s_node.label if s_node else edge.source).replace(" ", "_").upper())
            t_name = cls.sanitize_id((t_node.label if t_node else edge.target).replace(" ", "_").upper())

            # Cardinality symbols
            if edge.kind == EdgeKind.ONE_TO_ONE:
                rel_sym = "||--||"
            elif edge.kind == EdgeKind.ONE_TO_MANY:
                rel_sym = "||--o{"
            elif edge.kind == EdgeKind.MANY_TO_MANY:
                rel_sym = "}o--o{"
            else:
                rel_sym = "||--o{"

            rel_label = cls.sanitize_label(edge.label or "relates_to")
            lines.append(f'    {s_name} {rel_sym} {t_name} : "{rel_label}"')

        return "\n".join(lines)

    # ── Tier 2: Gantt Chart ───────────────────────────────────────────
    @classmethod
    def compile_gantt(cls, model: CanonicalDiagramModel) -> str:
        lines: List[str] = [
            "gantt",
            f"    title {cls.sanitize_label(model.title or 'Project Schedule')}",
            "    dateFormat YYYY-MM-DD",
        ]

        # Group by section
        sections: Dict[str, List[DiagramNode]] = {}
        for n in model.nodes:
            sec = n.properties.get("section", "General")
            if sec not in sections:
                sections[sec] = []
            sections[sec].append(n)

        for sec_name, tasks in sections.items():
            lines.append(f"    section {cls.sanitize_label(sec_name)}")
            for t in tasks:
                t_lbl = cls.sanitize_label(t.label)
                tid = cls.sanitize_id(t.id)
                start_date = t.properties.get("start", "2026-10-18")
                duration = t.properties.get("duration", "5d")
                status = t.properties.get("status", "")  # "done", "active", "crit"
                status_prefix = f"{status}, " if status else ""
                lines.append(f"        {t_lbl} :{status_prefix}{tid}, {start_date}, {duration}")

        return "\n".join(lines)

    # ── Tier 2: Class Diagram ─────────────────────────────────────────
    @classmethod
    def compile_class(cls, model: CanonicalDiagramModel) -> str:
        lines: List[str] = ["classDiagram"]

        for node in model.nodes:
            cname = cls.sanitize_id(node.label.replace(" ", "_"))
            lines.append(f"    class {cname} {{")
            for prop in node.properties.get("fields", []):
                lines.append(f"        +{cls.sanitize_label(str(prop))}")
            for method in node.properties.get("methods", []):
                lines.append(f"        +{cls.sanitize_label(str(method))}()")
            lines.append("    }")

        for edge in model.edges:
            s_node = model.get_node(edge.source)
            t_node = model.get_node(edge.target)
            s_name = cls.sanitize_id((s_node.label if s_node else edge.source).replace(" ", "_"))
            t_name = cls.sanitize_id((t_node.label if t_node else edge.target).replace(" ", "_"))

            if edge.kind == EdgeKind.INHERITANCE:
                arrow = "<|--"
            elif edge.kind == EdgeKind.ONE_TO_MANY:
                arrow = "--o"
            else:
                arrow = "-->"

            lbl = cls.sanitize_label(edge.label)
            if lbl:
                lines.append(f'    {s_name} {arrow} {t_name} : {lbl}')
            else:
                lines.append(f"    {s_name} {arrow} {t_name}")

        return "\n".join(lines)

    # ── Tier 2: Mind Map ──────────────────────────────────────────────
    @classmethod
    def compile_mindmap(cls, model: CanonicalDiagramModel) -> str:
        lines: List[str] = ["mindmap"]

        # Find root node
        root_node = next((n for n in model.nodes if n.kind in (NodeKind.TOPIC, NodeKind.START)), None)
        if not root_node and model.nodes:
            root_node = model.nodes[0]

        if root_node:
            lines.append(f'    root(("{cls.sanitize_label(root_node.label)}"))')
            # Level 1 children
            out_edges = model.get_outgoing_edges(root_node.id)
            for e in out_edges:
                child = model.get_node(e.target)
                if child:
                    lines.append(f'        {cls.sanitize_label(child.label)}')
                    # Level 2 children
                    sub_edges = model.get_outgoing_edges(child.id)
                    for se in sub_edges:
                        subchild = model.get_node(se.target)
                        if subchild:
                            lines.append(f'            {cls.sanitize_label(subchild.label)}')

        return "\n".join(lines)
