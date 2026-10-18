"""Diagram Grounding & Conversational Patching Engine (v7.0-GA).

Converts CanonicalSemanticGraph instances and natural-language queries into
validated CanonicalDiagramModel structures, and performs deterministic conversational
diagram mutations (node insertion between nodes, decision transformation, removal,
label updating, and layout direction changes).

Zero generative LLM calls. Fully language-agnostic.
"""

from __future__ import annotations

import re
import uuid
from typing import Any, Dict, List, Optional, Set, Tuple

from acre.advanced_ui.diagram_model import (
    CanonicalDiagramModel,
    DiagramEdge,
    DiagramNode,
    DiagramType,
    DiagramValidator,
    EdgeKind,
    NodeKind,
)
from acre.advanced_ui.mermaid_compiler import MermaidCompiler
from acre.structured_semantics.canonical_graph import (
    CanonicalSemanticGraph,
    SemanticNode,
    SemanticNodeType,
    SemanticRelationType,
)


def _slugify(text: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_]+", "_", text.lower()).strip("_")
    return clean or f"node_{uuid.uuid4().hex[:6]}"


def build_diagram_model(
    graph: Optional[CanonicalSemanticGraph] = None,
    target_comp_id: str = "diagram_viewer",
    query: Optional[str] = None,
) -> CanonicalDiagramModel:
    """Constructs a CanonicalDiagramModel from CSG or natural language intent."""
    raw_q = query or (graph.query if graph else "") or ""
    q_low = raw_q.lower()

    # 1. Determine Diagram Type
    if target_comp_id == "flowchart_diagram":
        dtype = DiagramType.FLOWCHART
    elif target_comp_id == "sequence_diagram":
        dtype = DiagramType.SEQUENCE
    elif target_comp_id == "state_diagram":
        dtype = DiagramType.STATE
    elif target_comp_id == "er_diagram":
        dtype = DiagramType.ER
    elif any(k in q_low for k in ["flowchart", "stroomdiagram", "flow chart", "workflow", "process flow", "ablaufdiagramm", "diagrama de flujo", "流程图"]):
        dtype = DiagramType.FLOWCHART
    elif any(k in q_low for k in ["sequence", "sequenz", "séquence", "secuencia", "api call", "message flow", "时序图"]):
        dtype = DiagramType.SEQUENCE
    elif any(k in q_low for k in ["state", "toestand", "zustand", "état", "estado", "lifecycle", "transition", "status machine", "状态图"]):
        dtype = DiagramType.STATE
    elif any(k in q_low for k in ["erd", "entity relationship", "entiteit relatie", "database schema", "relatiediagram", "实体关系图"]) or re.search(r"\ber\s+diagram\b", q_low):
        dtype = DiagramType.ER
    elif any(k in q_low for k in ["gantt", "schedule", "planning", "zeitplan", "zeitachse"]):
        dtype = DiagramType.GANTT
    elif any(k in q_low for k in ["class diagram", "klassendiagramm", "diagramme de classe"]):
        dtype = DiagramType.CLASS
    elif any(k in q_low for k in ["mindmap", "mind map", "gedachtenkaart"]):
        dtype = DiagramType.MINDMAP
    else:
        dtype = DiagramType.FLOWCHART

    # Determine layout direction
    direction = "LR" if any(k in q_low for k in ["horizontaal", "horizontal", "lr", "left to right", "von links"]) else "TD"

    # Title extraction
    title = "System Diagram"
    if "for " in q_low:
        title = raw_q.split("for ", 1)[1].split("with")[0].split("met")[0].strip().title()
    elif "voor " in q_low:
        title = raw_q.split("voor ", 1)[1].split("met")[0].split("with")[0].strip().title()
    elif "für " in q_low:
        title = raw_q.split("für ", 1)[1].split("mit")[0].strip().title()
    elif "pour " in q_low:
        title = raw_q.split("pour ", 1)[1].split("avec")[0].strip().title()

    model = CanonicalDiagramModel(
        diagram_type=dtype,
        title=title if len(title) > 2 else "Workflow Diagram",
        direction=direction,
    )

    # 2. Check if CSG already has explicit semantic diagram nodes
    has_csg_nodes = False
    if graph:
        diag_node_types = {
            SemanticNodeType.PROCESS,
            SemanticNodeType.DECISION,
            SemanticNodeType.ACTOR,
            SemanticNodeType.STATE,
            SemanticNodeType.ENTITY,
        }
        explicit_nodes = [n for n in graph.nodes.values() if n.node_type in diag_node_types]
        if explicit_nodes:
            has_csg_nodes = True
            for idx, en in enumerate(explicit_nodes):
                kind = NodeKind.PROCESS
                if en.node_type == SemanticNodeType.DECISION:
                    kind = NodeKind.DECISION
                elif en.node_type == SemanticNodeType.ACTOR:
                    kind = NodeKind.ACTOR
                elif en.node_type == SemanticNodeType.STATE:
                    kind = NodeKind.STATE
                elif en.node_type == SemanticNodeType.ENTITY:
                    kind = NodeKind.ENTITY

                pos = {"x": 250, "y": 40 + idx * 90}
                model.add_node(
                    DiagramNode(
                        id=en.id,
                        label=str(en.value),
                        kind=kind,
                        properties=en.attributes,
                        position=pos,
                    )
                )

            # Map CSG edges
            for e in graph.edges:
                ekind = EdgeKind.DIRECTED
                if e.relation == SemanticRelationType.BRANCHES_TO:
                    ekind = EdgeKind.CONDITIONAL_TRUE
                elif e.relation == SemanticRelationType.SENDS_MESSAGE_TO:
                    ekind = EdgeKind.SYNC_MESSAGE
                elif e.relation == SemanticRelationType.TRANSITIONS_TO:
                    ekind = EdgeKind.TRANSITION
                elif e.relation == SemanticRelationType.RELATION_TO:
                    ekind = EdgeKind.ONE_TO_MANY

                model.add_edge(
                    DiagramEdge(
                        id=f"e_{e.source}_{e.target}",
                        source=e.source,
                        target=e.target,
                        kind=ekind,
                        label=e.attributes.get("label"),
                    )
                )

    if has_csg_nodes and len(model.nodes) >= 2:
        return model

    # 3. Grounding from Natural Language Prompt Structure
    if dtype == DiagramType.FLOWCHART:
        _ground_flowchart_from_query(model, raw_q)
    elif dtype == DiagramType.SEQUENCE:
        _ground_sequence_from_query(model, raw_q)
    elif dtype == DiagramType.STATE:
        _ground_state_from_query(model, raw_q)
    elif dtype == DiagramType.ER:
        _ground_er_from_query(model, raw_q)
    else:
        _ground_flowchart_from_query(model, raw_q)

    # Ensure validation
    is_valid, _ = DiagramValidator.validate(model)
    if not is_valid:
        # Fallback to standard 3-step pipeline
        model = _create_default_flowchart(title)

    return model


def _ground_flowchart_from_query(model: CanonicalDiagramModel, query: str) -> None:
    """Extracts steps and decisions for a flowchart."""
    # Split on clauses, conjunctions, or arrows
    parts = re.split(
        r"(?:[;,，；\n]|->|=>|\s+(?:with|met|mit|avec|con|then|dan|dann|ensuite|luego|and|en|und|et|y)\s+)",
        query,
        flags=re.IGNORECASE,
    )
    cleaned_steps: List[str] = []
    DECISION_KWS = ("check", "verify", "controle", "validate", "valid", "prüf", "vérif", "decision", "beslissing", "is_", "if ")

    for p in parts:
        step = p.strip()
        # Filter out generic prompt words
        lower_s = step.lower()
        if not lower_s:
            continue
        if any(lower_s.startswith(prefix) for prefix in [
            "create a flowchart", "stroomdiagram", "flowchart", "maak een", "zeige ein", "create",
            "show", "visualize", "toon", "draw", "generate", "diagram"
        ]):
            # Check if there is a core subject after "for" or "voor"
            if "for " in lower_s:
                step = step[lower_s.find("for ") + 4:]
            elif "voor " in lower_s:
                step = step[lower_s.find("voor ") + 5:]
            elif "für " in lower_s:
                step = step[lower_s.find("für ") + 4:]
            elif "pour " in lower_s:
                step = step[lower_s.find("pour ") + 5:]
            else:
                continue

        step = re.sub(r"^(?:a|an|the|een|de|het|die|das|der|un|une|le|la|el)\s+", "", step.strip(), flags=re.IGNORECASE)
        if len(step) > 2 and step not in cleaned_steps:
            cleaned_steps.append(step.strip())

    if len(cleaned_steps) < 2:
        # Generate sensible default workflow steps from subject
        subj = cleaned_steps[0] if cleaned_steps else "Process Request"
        cleaned_steps = [f"Start {subj}", f"Validate {subj}", f"Execute {subj}", "Complete"]

    # Start Node
    start_slug = "start"
    model.add_node(
        DiagramNode(
            id=start_slug,
            label="Start",
            kind=NodeKind.START,
            shape="rounded",
            position={"x": 250, "y": 30},
        )
    )

    prev_id = start_slug
    decision_node_id: Optional[str] = None
    y_pos = 110

    for idx, step in enumerate(cleaned_steps):
        slug = f"step_{idx+1}_{_slugify(step)[:15]}"
        is_decision = any(k in step.lower() for k in DECISION_KWS)

        if is_decision:
            decision_node_id = slug
            model.add_node(
                DiagramNode(
                    id=slug,
                    label=step.title(),
                    kind=NodeKind.DECISION,
                    shape="diamond",
                    position={"x": 250, "y": y_pos},
                )
            )
            model.add_edge(
                DiagramEdge(
                    id=f"e_{prev_id}_{slug}",
                    source=prev_id,
                    target=slug,
                    kind=EdgeKind.DIRECTED,
                )
            )
            prev_id = slug
        elif decision_node_id and idx == len(cleaned_steps) - 1:
            # Alternate branch for decision
            model.add_node(
                DiagramNode(
                    id=slug,
                    label=step.title(),
                    kind=NodeKind.PROCESS,
                    shape="rect",
                    position={"x": 380, "y": y_pos},
                )
            )
            model.add_edge(
                DiagramEdge(
                    id=f"e_{decision_node_id}_{slug}",
                    source=decision_node_id,
                    target=slug,
                    kind=EdgeKind.CONDITIONAL_FALSE,
                    label="No / Fail",
                )
            )
        else:
            x_coord = 120 if decision_node_id and idx == len(cleaned_steps) - 2 else 250
            lbl_edge = "Yes / Pass" if prev_id == decision_node_id else None
            ekind = EdgeKind.CONDITIONAL_TRUE if prev_id == decision_node_id else EdgeKind.DIRECTED

            model.add_node(
                DiagramNode(
                    id=slug,
                    label=step.title(),
                    kind=NodeKind.PROCESS,
                    shape="rect",
                    position={"x": x_coord, "y": y_pos},
                )
            )
            model.add_edge(
                DiagramEdge(
                    id=f"e_{prev_id}_{slug}",
                    source=prev_id,
                    target=slug,
                    kind=ekind,
                    label=lbl_edge,
                )
            )
            prev_id = slug

        y_pos += 80

    # End Node
    end_slug = "finish"
    model.add_node(
        DiagramNode(
            id=end_slug,
            label="Done",
            kind=NodeKind.END,
            shape="rounded",
            position={"x": 250, "y": y_pos},
        )
    )
    if prev_id != decision_node_id:
        model.add_edge(
            DiagramEdge(
                id=f"e_{prev_id}_{end_slug}",
                source=prev_id,
                target=end_slug,
                kind=EdgeKind.DIRECTED,
            )
        )
    else:
        # Decision directly connects to end with yes/no
        model.add_edge(
            DiagramEdge(
                id=f"e_{decision_node_id}_{end_slug}",
                source=decision_node_id,
                target=end_slug,
                kind=EdgeKind.CONDITIONAL_TRUE,
                label="Yes",
            )
        )


def _ground_sequence_from_query(model: CanonicalDiagramModel, query: str) -> None:
    """Extracts actors and messages for a sequence diagram."""
    actors = ["Client", "Auth Server", "Database"]
    # Check if prompt specifies participants (e.g. between Alice, Bob and Charlie)
    m = re.search(r"(?:between|tussen|zwischen|entre)\s+([^,.;\n]+)", query, re.IGNORECASE)
    if m:
        extracted = [p.strip().title() for p in re.split(r"(?:and|en|und|et|y|,)", m.group(1)) if len(p.strip()) > 1]
        if len(extracted) >= 2:
            actors = extracted

    for idx, actor in enumerate(actors):
        slug = _slugify(actor)
        kind = NodeKind.ACTOR if idx == 0 else NodeKind.PARTICIPANT
        model.add_node(
            DiagramNode(
                id=slug,
                label=actor,
                kind=kind,
                position={"x": 100 + idx * 180, "y": 40},
            )
        )

    # Standard call and response sequence between declared actors
    a_slugs = [_slugify(a) for a in actors]
    if len(a_slugs) == 2:
        model.add_edge(DiagramEdge(id="seq_1", source=a_slugs[0], target=a_slugs[1], label="Request Payload", kind=EdgeKind.SYNC_MESSAGE))
        model.add_edge(DiagramEdge(id="seq_2", source=a_slugs[1], target=a_slugs[0], label="200 OK Response", kind=EdgeKind.REPLY))
    elif len(a_slugs) >= 3:
        model.add_edge(DiagramEdge(id="seq_1", source=a_slugs[0], target=a_slugs[1], label="1. Initiate Call", kind=EdgeKind.SYNC_MESSAGE))
        model.add_edge(DiagramEdge(id="seq_2", source=a_slugs[1], target=a_slugs[2], label="2. Query Data Record", kind=EdgeKind.SYNC_MESSAGE))
        model.add_edge(DiagramEdge(id="seq_3", source=a_slugs[2], target=a_slugs[1], label="3. Return Result", kind=EdgeKind.REPLY))
        model.add_edge(DiagramEdge(id="seq_4", source=a_slugs[1], target=a_slugs[0], label="4. Return Verified Token", kind=EdgeKind.REPLY))


def _ground_state_from_query(model: CanonicalDiagramModel, query: str) -> None:
    """Extracts lifecycle states for a state diagram."""
    states = ["Placed", "Processing", "Dispatched", "Delivered"]
    # Check if query lists states
    parts = [p.strip().title() for p in re.split(r"(?:[;,，；\n]|\s+(?:to|naar|nach|vers|a|then|dan)\s+)", query) if len(p.strip()) > 2]
    candidate_states = [p for p in parts if not any(k in p.lower() for k in ["state", "diagram", "stroom", "maak", "create", "show"])]
    if len(candidate_states) >= 3:
        states = candidate_states[:5]

    for idx, st in enumerate(states):
        slug = _slugify(st)
        model.add_node(
            DiagramNode(
                id=slug,
                label=st,
                kind=NodeKind.STATE,
                position={"x": 200, "y": 40 + idx * 80},
            )
        )

    # Chain states
    slugs = [_slugify(s) for s in states]
    for i in range(len(slugs) - 1):
        s_src = slugs[i]
        s_tgt = slugs[i + 1]
        model.add_edge(
            DiagramEdge(
                id=f"st_trans_{i+1}",
                source=s_src,
                target=s_tgt,
                kind=EdgeKind.TRANSITION,
                label=f"transition_{i+1}",
            )
        )


def _ground_er_from_query(model: CanonicalDiagramModel, query: str) -> None:
    """Extracts entities and relationships for an ER diagram."""
    entities = ["Customer", "Order", "Product"]
    # Look for entities in query
    if "user" in query.lower() or "gebruiker" in query.lower():
        entities = ["User", "Profile", "Account"]

    for idx, ent in enumerate(entities):
        slug = _slugify(ent)
        ent_attrs = [
            {"name": f"{slug}_id", "type": "string", "primary_key": True},
            {"name": "created_at", "type": "datetime"},
            {"name": "status", "type": "string"},
        ]
        model.add_node(
            DiagramNode(
                id=slug,
                label=ent,
                kind=NodeKind.ENTITY,
                properties={"attributes": ent_attrs},
                position={"x": 100 + idx * 180, "y": 60},
            )
        )

    # Relate entities
    slugs = [_slugify(e) for e in entities]
    if len(slugs) >= 2:
        model.add_edge(
            DiagramEdge(
                id="er_1",
                source=slugs[0],
                target=slugs[1],
                kind=EdgeKind.ONE_TO_MANY,
                label="has_many",
            )
        )
    if len(slugs) >= 3:
        model.add_edge(
            DiagramEdge(
                id="er_2",
                source=slugs[1],
                target=slugs[2],
                kind=EdgeKind.MANY_TO_MANY,
                label="contains",
            )
        )


def _create_default_flowchart(title: str) -> CanonicalDiagramModel:
    model = CanonicalDiagramModel(diagram_type=DiagramType.FLOWCHART, title=title, direction="TD")
    model.add_node(DiagramNode(id="start", label="Start", kind=NodeKind.START, shape="rounded", position={"x": 250, "y": 30}))
    model.add_node(DiagramNode(id="step1", label="Process Request", kind=NodeKind.PROCESS, position={"x": 250, "y": 120}))
    model.add_node(DiagramNode(id="check", label="Validation Check", kind=NodeKind.DECISION, shape="diamond", position={"x": 250, "y": 210}))
    model.add_node(DiagramNode(id="approved", label="Proceed", kind=NodeKind.PROCESS, position={"x": 120, "y": 300}))
    model.add_node(DiagramNode(id="rejected", label="Reject / Retry", kind=NodeKind.PROCESS, position={"x": 380, "y": 300}))
    model.add_node(DiagramNode(id="finish", label="Done", kind=NodeKind.END, shape="rounded", position={"x": 250, "y": 390}))

    model.add_edge(DiagramEdge(id="e1", source="start", target="step1"))
    model.add_edge(DiagramEdge(id="e2", source="step1", target="check"))
    model.add_edge(DiagramEdge(id="e3", source="check", target="approved", kind=EdgeKind.CONDITIONAL_TRUE, label="Yes"))
    model.add_edge(DiagramEdge(id="e4", source="check", target="rejected", kind=EdgeKind.CONDITIONAL_FALSE, label="No"))
    model.add_edge(DiagramEdge(id="e5", source="approved", target="finish"))
    model.add_edge(DiagramEdge(id="e6", source="rejected", target="finish"))
    return model


# ═══════════════════════════════════════════════════════════════════════
# CONVERSATIONAL DIAGRAM PATCHING (Exp 9 & Interaction Engine)
# ═══════════════════════════════════════════════════════════════════════

def patch_diagram_model(
    model: CanonicalDiagramModel,
    query: str,
) -> Tuple[CanonicalDiagramModel, bool, str]:
    """Applies an incremental natural-language modification to an existing diagram model.

    Supports:
    - Node insertion between existing nodes: "Add quality inspection between inventory check and shipping"
    - Node insertion after a node: "Add notification step after shipping"
    - Converting a node to decision: "Make payment validation a decision with approved and declined"
    - Removing a node: "Remove password reset step"
    - Updating node label: "Rename shipping to Express Delivery"
    - Changing layout direction: "Change direction to horizontal / LR"
    """
    q_low = query.lower()
    modified = False
    message = "No diagram modification recognized"

    # 1. Layout Direction Change
    if any(k in q_low for k in ["horizontal", "horizontaal", "lr", "left to right"]):
        model.direction = "LR"
        return model, True, "Changed diagram layout direction to horizontal (LR)"
    elif any(k in q_low for k in ["vertical", "verticaal", "td", "top down", "tb"]):
        model.direction = "TD"
        return model, True, "Changed diagram layout direction to vertical (TD)"

    # 2. Node Insertion Between Two Nodes
    # e.g., "Add [X] between [A] and [B]"
    m_between = re.search(
        r"(?:add|voeg|insert)\s+([^,.;\n]+?)\s+(?:between|tussen|zwischen|entre)\s+([^,.;\n]+?)\s+(?:and|en|und|et|y)\s+([^,.;\n]+)",
        query,
        re.IGNORECASE,
    )
    if m_between:
        new_label = m_between.group(1).strip()
        new_label = re.sub(r"^(?:a|an|the|step|stap|schritt)\s+", "", new_label, flags=re.IGNORECASE)
        src_query = m_between.group(2).strip().lower()
        tgt_query = m_between.group(3).strip().lower()

        # Find matching source and target nodes
        src_node = _find_best_node_match(model, src_query)
        tgt_node = _find_best_node_match(model, tgt_query)

        if src_node and tgt_node:
            new_id = f"node_{_slugify(new_label)[:15]}"
            new_node = DiagramNode(
                id=new_id,
                label=new_label.title(),
                kind=NodeKind.PROCESS,
                position={"x": (src_node.position.get("x", 200) + tgt_node.position.get("x", 200)) / 2 if src_node.position and tgt_node.position else 250,
                          "y": (src_node.position.get("y", 100) + tgt_node.position.get("y", 200)) / 2 if src_node.position and tgt_node.position else 180},
            )
            model.insert_node_between(new_node, src_node.id, tgt_node.id)
            return model, True, f"Inserted step '{new_label}' between '{src_node.label}' and '{tgt_node.label}'"

    # 3. Decision Conversion
    # e.g., "Make [X] a decision" or "Change [X] to a decision"
    m_dec = re.search(
        r"(?:make|verander|maak|change|convert)\s+([^,.;\n]+?)\s+(?:a decision|to a decision|in een beslissing|zu einer entscheidung|en décision)",
        query,
        re.IGNORECASE,
    )
    if m_dec:
        target_name = m_dec.group(1).strip().lower()
        node = _find_best_node_match(model, target_name)
        if node:
            node.kind = NodeKind.DECISION
            node.shape = "diamond"
            return model, True, f"Converted '{node.label}' to a decision node"

    # 4. Node Removal
    # e.g., "Remove [X] step" or "Delete [X]"
    m_rem = re.search(
        r"(?:remove|delete|verwijder|lösche|supprimer|eliminar)\s+(?:step\s+|stap\s+)?([^,.;\n]+)",
        query,
        re.IGNORECASE,
    )
    if m_rem:
        target_name = m_rem.group(1).strip().lower()
        node = _find_best_node_match(model, target_name)
        if node:
            model.remove_node(node.id)
            return model, True, f"Removed step '{node.label}' from diagram"

    # 5. Rename / Relabel Node
    # e.g., "Rename [X] to [Y]"
    m_rename = re.search(
        r"(?:rename|hernoem|umbenennen|renommer)\s+([^,.;\n]+?)\s+(?:to|naar|in|nach|en|a)\s+([^,.;\n]+)",
        query,
        re.IGNORECASE,
    )
    if m_rename:
        src_name = m_rename.group(1).strip().lower()
        new_name = m_rename.group(2).strip()
        node = _find_best_node_match(model, src_name)
        if node:
            old_lbl = node.label
            node.label = new_name
            return model, True, f"Renamed step '{old_lbl}' to '{new_name}'"

    # 6. Add Node after existing node
    # e.g., "Add [X] after [Y]"
    m_after = re.search(
        r"(?:add|voeg|insert)\s+([^,.;\n]+?)\s+(?:after|na|nach|après|despues de)\s+([^,.;\n]+)",
        query,
        re.IGNORECASE,
    )
    if m_after:
        new_label = m_after.group(1).strip()
        tgt_name = m_after.group(2).strip().lower()
        tgt_node = _find_best_node_match(model, tgt_name)
        if tgt_node:
            new_id = f"node_{_slugify(new_label)[:15]}"
            new_node = DiagramNode(
                id=new_id,
                label=new_label.title(),
                kind=NodeKind.PROCESS,
                position={"x": tgt_node.position.get("x", 250) if tgt_node.position else 250,
                          "y": tgt_node.position.get("y", 150) + 80 if tgt_node.position else 230},
            )
            model.add_node(new_node)
            model.add_edge(
                DiagramEdge(
                    id=f"e_{tgt_node.id}_{new_id}",
                    source=tgt_node.id,
                    target=new_id,
                    kind=EdgeKind.DIRECTED,
                )
            )
            return model, True, f"Added step '{new_label}' after '{tgt_node.label}'"

    return model, False, message


def _find_best_node_match(model: CanonicalDiagramModel, target_text: str) -> Optional[DiagramNode]:
    """Finds a node by ID, exact label, or substring similarity."""
    t_clean = target_text.lower().strip()
    # 1. Exact ID or label match
    for n in model.nodes:
        if n.id.lower() == t_clean or n.label.lower() == t_clean:
            return n

    # 2. Words overlap match
    t_words = set(re.findall(r"\w+", t_clean))
    best_node = None
    best_score = 0
    for n in model.nodes:
        n_words = set(re.findall(r"\w+", n.label.lower())) | set(re.findall(r"\w+", n.id.lower()))
        common = t_words.intersection(n_words)
        if len(common) > best_score:
            best_score = len(common)
            best_node = n

    return best_node
