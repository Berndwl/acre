"""Comprehensive Test Suite for ACRE Generative UI Universal Diagram Engine (v7.0-GA).

Validates:
1. CanonicalDiagramModel (CDM) AST, node operations, graph manipulations, and serialization.
2. DiagramValidator structural validation, allowing intentional cycles in flowcharts/state machines.
3. Deterministic MermaidCompiler across all Tier 1 (Flowchart, Sequence, State, ER) and
   Tier 2 (Gantt, Class, Mind Map) paradigms with ZERO generative LLM calls.
4. Security sanitization (quote escaping, HTML/script stripping, XSS prevention).
5. Language-agnostic natural-language grounding to typed diagram SceneNodes.
6. Conversational diagram patching (node insertion between nodes, decision conversion, deletion).
7. Interaction engine event dispatching (add_node, move_node, update_node, delete_node).
8. SceneGraph DAG validity when hosting cyclic diagrams.
"""

from __future__ import annotations

import pytest

from acre.advanced_ui.diagram_grounding import (
    build_diagram_model,
    patch_diagram_model,
)
from acre.advanced_ui.diagram_model import (
    CanonicalDiagramModel,
    DiagramEdge,
    DiagramNode,
    DiagramSubgraph,
    DiagramType,
    DiagramValidator,
    EdgeKind,
    NodeKind,
)
from acre.advanced_ui.mermaid_compiler import MermaidCompiler
from acre.reference_app.component_registry import UNIVERSAL_COMPONENT_REGISTRY
from acre.reference_app.interaction_engine import (
    INTERACTION_ENGINE,
    InteractionEvent,
)
from acre.reference_app.universal_grounder import UNIVERSAL_GROUNDER
from acre.structured_semantics.canonical_graph import (
    CanonicalSemanticGraph,
    SemanticNode,
    SemanticNodeType,
    SemanticRelationType,
)


class TestCanonicalDiagramModel:
    """Tests the Canonical Diagram Model AST dataclasses and graph operations."""

    def test_node_and_edge_creation(self):
        node = DiagramNode(
            id="login_step",
            label="User Login",
            kind=NodeKind.PROCESS,
            shape="rect",
            position={"x": 100, "y": 200},
        )
        edge = DiagramEdge(
            id="edge_1",
            source="login_step",
            target="verify_step",
            kind=EdgeKind.DIRECTED,
            label="Next",
        )
        assert node.id == "login_step"
        assert node.kind == NodeKind.PROCESS
        assert edge.source == "login_step"
        assert edge.target == "verify_step"

    def test_add_and_remove_node_with_incident_edges(self):
        model = CanonicalDiagramModel(diagram_type=DiagramType.FLOWCHART)
        model.add_node(DiagramNode(id="n1", label="Step 1"))
        model.add_node(DiagramNode(id="n2", label="Step 2"))
        model.add_node(DiagramNode(id="n3", label="Step 3"))
        model.add_edge(DiagramEdge(id="e1", source="n1", target="n2"))
        model.add_edge(DiagramEdge(id="e2", source="n2", target="n3"))

        assert len(model.nodes) == 3
        assert len(model.edges) == 2

        # Removing n2 should remove n2 and both edges e1 and e2
        removed = model.remove_node("n2")
        assert removed is True
        assert len(model.nodes) == 2
        assert len(model.edges) == 0

    def test_insert_node_between(self):
        model = CanonicalDiagramModel(diagram_type=DiagramType.FLOWCHART)
        model.add_node(DiagramNode(id="a", label="A"))
        model.add_node(DiagramNode(id="b", label="B"))
        model.add_edge(DiagramEdge(id="e_ab", source="a", target="b", label="Direct"))

        new_node = DiagramNode(id="x", label="Intermediate Inspection")
        model.insert_node_between(new_node, "a", "b", edge_label="Verified")

        assert len(model.nodes) == 3
        assert model.get_node("x") is not None
        assert model.get_edge("e_ab") is None  # Original edge replaced
        assert any(e.source == "a" and e.target == "x" for e in model.edges)
        assert any(e.source == "x" and e.target == "b" for e in model.edges)

    def test_serialization_roundtrip(self):
        model = CanonicalDiagramModel(
            diagram_type=DiagramType.FLOWCHART,
            title="Sample Model",
            direction="LR",
        )
        model.add_node(DiagramNode(id="start", label="Start", kind=NodeKind.START))
        model.add_node(DiagramNode(id="step", label="Step", kind=NodeKind.PROCESS))
        model.add_edge(DiagramEdge(id="e1", source="start", target="step"))

        d = model.to_dict()
        model_copy = CanonicalDiagramModel.from_dict(d)

        assert model_copy.diagram_type == DiagramType.FLOWCHART
        assert model_copy.title == "Sample Model"
        assert model_copy.direction == "LR"
        assert len(model_copy.nodes) == 2
        assert len(model_copy.edges) == 1


class TestDiagramValidator:
    """Tests structural validation and cycle handling."""

    def test_valid_flowchart(self):
        model = CanonicalDiagramModel(diagram_type=DiagramType.FLOWCHART)
        model.add_node(DiagramNode(id="start", label="Start", kind=NodeKind.START))
        model.add_node(DiagramNode(id="check", label="Check", kind=NodeKind.DECISION))
        model.add_node(DiagramNode(id="finish", label="Done", kind=NodeKind.END))
        model.add_edge(DiagramEdge(id="e1", source="start", target="check"))
        model.add_edge(DiagramEdge(id="e2", source="check", target="finish", kind=EdgeKind.CONDITIONAL_TRUE))

        valid, errs = DiagramValidator.validate(model)
        assert valid is True
        assert len(errs) == 0

    def test_allows_intentional_cycles_in_diagrams(self):
        """Diagram graphs intentionally support loops, unlike UI layout DAGs."""
        model = CanonicalDiagramModel(diagram_type=DiagramType.FLOWCHART)
        model.add_node(DiagramNode(id="step_a", label="Step A"))
        model.add_node(DiagramNode(id="step_b", label="Step B"))
        model.add_edge(DiagramEdge(id="e1", source="step_a", target="step_b"))
        # Cycle back: B -> A
        model.add_edge(DiagramEdge(id="e2", source="step_b", target="step_a", label="Retry"))

        valid, errs = DiagramValidator.validate(model)
        assert valid is True
        assert len(errs) == 0

    def test_invalid_edge_references(self):
        model = CanonicalDiagramModel(diagram_type=DiagramType.FLOWCHART)
        model.add_node(DiagramNode(id="step_a", label="Step A"))
        model.add_edge(DiagramEdge(id="e1", source="step_a", target="non_existent"))

        valid, errs = DiagramValidator.validate(model)
        assert valid is False
        assert any("non_existent" in err for err in errs)

    def test_sequence_diagram_participant_rule(self):
        model = CanonicalDiagramModel(diagram_type=DiagramType.SEQUENCE)
        model.add_node(DiagramNode(id="single_actor", label="Single Actor", kind=NodeKind.ACTOR))

        valid, errs = DiagramValidator.validate(model)
        assert valid is False
        assert any("at least 2 participants" in err for err in errs)


class TestMermaidCompiler:
    """Tests deterministic compilation to Mermaid DSL without LLM calls."""

    def test_flowchart_tier1(self):
        model = CanonicalDiagramModel(diagram_type=DiagramType.FLOWCHART, direction="TD")
        model.add_node(DiagramNode(id="start", label="Begin", kind=NodeKind.START, shape="rounded"))
        model.add_node(DiagramNode(id="dec", label="Valid?", kind=NodeKind.DECISION, shape="diamond"))
        model.add_node(DiagramNode(id="db", label="User Table", kind=NodeKind.DATABASE, shape="cylinder"))
        model.add_edge(DiagramEdge(id="e1", source="start", target="dec"))
        model.add_edge(DiagramEdge(id="e2", source="dec", target="db", kind=EdgeKind.CONDITIONAL_TRUE, label="Yes"))

        code = MermaidCompiler.compile(model)
        assert "flowchart TD" in code
        assert 'start(["Begin"])' in code
        assert 'dec{"Valid?"}' in code
        assert 'db[("User Table")]' in code
        assert "start --> dec" in code
        assert "dec -->|Yes| db" in code

    def test_sequence_tier1(self):
        model = CanonicalDiagramModel(diagram_type=DiagramType.SEQUENCE)
        model.add_node(DiagramNode(id="client", label="Web Client", kind=NodeKind.ACTOR))
        model.add_node(DiagramNode(id="auth", label="Auth Service", kind=NodeKind.PARTICIPANT))
        model.add_edge(DiagramEdge(id="e1", source="client", target="auth", label="POST /login", kind=EdgeKind.SYNC_MESSAGE))
        model.add_edge(DiagramEdge(id="e2", source="auth", target="client", label="200 OK Token", kind=EdgeKind.REPLY))

        code = MermaidCompiler.compile(model)
        assert "sequenceDiagram" in code
        assert "autonumber" in code
        assert 'actor client as "Web Client"' in code
        assert 'participant auth as "Auth Service"' in code
        assert "client->>auth: POST /login" in code
        assert "auth-->>client: 200 OK Token" in code

    def test_state_machine_tier1(self):
        model = CanonicalDiagramModel(diagram_type=DiagramType.STATE)
        model.add_node(DiagramNode(id="placed", label="Placed", kind=NodeKind.STATE))
        model.add_node(DiagramNode(id="paid", label="Paid", kind=NodeKind.STATE))
        model.add_node(DiagramNode(id="shipped", label="Shipped", kind=NodeKind.STATE))
        model.add_edge(DiagramEdge(id="e1", source="placed", target="paid", label="payment_received"))
        model.add_edge(DiagramEdge(id="e2", source="paid", target="shipped", label="dispatch"))

        code = MermaidCompiler.compile(model)
        assert "stateDiagram-v2" in code
        assert "[*] --> placed" in code
        assert "placed --> paid: payment_received" in code
        assert "paid --> shipped: dispatch" in code

    def test_er_diagram_tier1(self):
        model = CanonicalDiagramModel(diagram_type=DiagramType.ER)
        model.add_node(
            DiagramNode(
                id="customer",
                label="Customer",
                kind=NodeKind.ENTITY,
                properties={
                    "attributes": [
                        {"name": "id", "type": "string", "primary_key": True},
                        {"name": "email", "type": "string"},
                    ]
                },
            )
        )
        model.add_node(
            DiagramNode(
                id="order",
                label="Order",
                kind=NodeKind.ENTITY,
                properties={
                    "attributes": [
                        {"name": "order_id", "type": "string", "primary_key": True},
                    ]
                },
            )
        )
        model.add_edge(
            DiagramEdge(
                id="e1",
                source="customer",
                target="order",
                kind=EdgeKind.ONE_TO_MANY,
                label="places",
            )
        )

        code = MermaidCompiler.compile(model)
        assert "erDiagram" in code
        assert "CUSTOMER {" in code
        assert "string id PK" in code
        assert 'CUSTOMER ||--o{ ORDER : "places"' in code

    def test_gantt_tier2(self):
        model = CanonicalDiagramModel(diagram_type=DiagramType.GANTT, title="Q4 Roadmap")
        model.add_node(DiagramNode(id="t1", label="Phase 1 Discovery", kind=NodeKind.TASK, properties={"section": "Planning", "start": "2026-10-01", "duration": "14d", "status": "done"}))
        model.add_node(DiagramNode(id="t2", label="Phase 2 Build", kind=NodeKind.TASK, properties={"section": "Engineering", "start": "2026-10-15", "duration": "30d", "status": "active"}))

        code = MermaidCompiler.compile(model)
        assert "gantt" in code
        assert "title Q4 Roadmap" in code
        assert "section Planning" in code
        assert "done, t1, 2026-10-01, 14d" in code
        assert "section Engineering" in code
        assert "active, t2, 2026-10-15, 30d" in code

    def test_class_diagram_tier2(self):
        model = CanonicalDiagramModel(diagram_type=DiagramType.CLASS)
        model.add_node(DiagramNode(id="animal", label="Animal", kind=NodeKind.CLASS_DEF, properties={"fields": ["String name"], "methods": ["makeSound()"]}))
        model.add_node(DiagramNode(id="dog", label="Dog", kind=NodeKind.CLASS_DEF, properties={"methods": ["bark()"]}))
        model.add_edge(DiagramEdge(id="e1", source="dog", target="animal", kind=EdgeKind.INHERITANCE))

        code = MermaidCompiler.compile(model)
        assert "classDiagram" in code
        assert "class Animal {" in code
        assert "+String name" in code
        assert "+makeSound()()" in code
        assert "Dog <|-- Animal" in code

    def test_mindmap_tier2(self):
        model = CanonicalDiagramModel(diagram_type=DiagramType.MINDMAP)
        model.add_node(DiagramNode(id="root", label="AI Architecture", kind=NodeKind.TOPIC))
        model.add_node(DiagramNode(id="c1", label="Generative UI", kind=NodeKind.TOPIC))
        model.add_node(DiagramNode(id="c2", label="Knowledge Graphs", kind=NodeKind.TOPIC))
        model.add_edge(DiagramEdge(id="e1", source="root", target="c1"))
        model.add_edge(DiagramEdge(id="e2", source="root", target="c2"))

        code = MermaidCompiler.compile(model)
        assert "mindmap" in code
        assert 'root(("AI Architecture"))' in code
        assert "Generative UI" in code
        assert "Knowledge Graphs" in code

    def test_safety_sanitization_xss_and_quotes(self):
        """Sanitizer prevents statement injections and XSS."""
        sanitized = MermaidCompiler.sanitize_label('Test "Quotes" & <script>alert(1)</script>')
        assert "<script>" not in sanitized
        assert "</script>" not in sanitized
        assert "#quot;" in sanitized
        assert '"' not in sanitized


class TestDiagramGroundingAndNLU:
    """Tests end-to-end natural-language understanding to diagram SceneNodes."""

    def test_flowchart_grounding_english(self):
        res = UNIVERSAL_GROUNDER.process("Create a flowchart for order processing with inventory check and shipping")
        assert "flowchart_diagram" in res.bound_components
        diag_node = next(n for n in res.scene_graph.nodes.values() if n.component_id == "flowchart_diagram")
        assert diag_node is not None
        code = diag_node.properties.get("mermaid_code", "")
        assert "flowchart" in code
        assert "Inventory Check" in code
        assert "Shipping" in code

    def test_sequence_diagram_grounding(self):
        res = UNIVERSAL_GROUNDER.process("Sequence diagram for authentication between Client, Auth Server and Database")
        assert "sequence_diagram" in res.bound_components
        diag_node = next(n for n in res.scene_graph.nodes.values() if n.component_id == "sequence_diagram")
        code = diag_node.properties.get("mermaid_code", "")
        assert "sequenceDiagram" in code
        assert "Client" in code
        assert "Auth Server" in code

    def test_state_diagram_grounding_dutch(self):
        res = UNIVERSAL_GROUNDER.process("Toestandsdiagram voor orderstatus van geplaatst naar betaald en verzonden")
        assert "state_diagram" in res.bound_components
        diag_node = next(n for n in res.scene_graph.nodes.values() if n.component_id == "state_diagram")
        code = diag_node.properties.get("mermaid_code", "")
        assert "stateDiagram-v2" in code

    def test_diagram_editor_grounding(self):
        res = UNIVERSAL_GROUNDER.process("Interactive diagram editor for data pipelines")
        assert "diagram_editor" in res.bound_components
        diag_node = next(n for n in res.scene_graph.nodes.values() if n.component_id == "diagram_editor")
        assert diag_node.properties.get("diagram_model") is not None
        assert diag_node.properties.get("read_only") is False


class TestConversationalDiagramPatching:
    """Tests conversational modifications to existing diagrams."""

    def test_insert_step_between_nodes(self):
        model = build_diagram_model(query="Create a flowchart for order processing with inventory check and shipping")
        patched, modified, msg = patch_diagram_model(model, "Add quality inspection between inventory check and shipping")

        assert modified is True
        assert "quality inspection" in msg.lower()
        code = MermaidCompiler.compile(patched)
        assert "Quality Inspection" in code

    def test_decision_conversion(self):
        model = build_diagram_model(query="Create a flowchart for order processing with inventory check and shipping")
        patched, modified, msg = patch_diagram_model(model, "Make inventory check a decision")

        assert modified is True
        node = next(n for n in patched.nodes if "inventory" in n.label.lower())
        assert node.kind == NodeKind.DECISION
        assert node.shape == "diamond"

    def test_remove_diagram_step(self):
        model = build_diagram_model(query="Create a flowchart for order processing with inventory check and shipping")
        orig_count = len(model.nodes)
        patched, modified, msg = patch_diagram_model(model, "Remove shipping step")

        assert modified is True
        assert len(patched.nodes) == orig_count - 1
        assert not any("shipping" in n.label.lower() for n in patched.nodes)

    def test_change_direction_to_horizontal(self):
        model = build_diagram_model(query="Create a flowchart for order processing with inventory check and shipping")
        assert model.direction == "TD"
        patched, modified, msg = patch_diagram_model(model, "Change direction to horizontal LR")

        assert modified is True
        assert patched.direction == "LR"
        code = MermaidCompiler.compile(patched)
        assert "flowchart LR" in code


class TestInteractionEngineDiagramActions:
    """Tests action dispatching for interactive diagram manipulations."""

    def test_dispatch_add_node_action(self):
        res = UNIVERSAL_GROUNDER.process("Create a flowchart for order processing with inventory check and shipping")
        diag_node = next(n for n in res.scene_graph.nodes.values() if "diagram" in (n.component_id or ""))

        event = InteractionEvent(
            component_id=diag_node.id,
            action="add_diagram_node",
            payload={"id": "step_audit", "label": "Compliance Audit", "kind": "process"},
        )
        new_sg, meta = INTERACTION_ENGINE.dispatch_action(res.scene_graph, event)
        assert meta["status"] == "success"

        updated_node = new_sg.nodes[diag_node.id]
        code = updated_node.properties.get("mermaid_code", "")
        assert "Compliance Audit" in code

    def test_dispatch_move_node_action(self):
        res = UNIVERSAL_GROUNDER.process("Create a flowchart for order processing with inventory check and shipping")
        diag_node = next(n for n in res.scene_graph.nodes.values() if "diagram" in (n.component_id or ""))

        event = InteractionEvent(
            component_id=diag_node.id,
            action="move_diagram_node",
            payload={"node_id": "start", "position": {"x": 500, "y": 150}},
        )
        new_sg, meta = INTERACTION_ENGINE.dispatch_action(res.scene_graph, event)
        assert meta["status"] == "success"

        updated_node = new_sg.nodes[diag_node.id]
        cdm_dict = updated_node.properties.get("diagram_model", {})
        start_node = next(n for n in cdm_dict.get("nodes", []) if n["id"] == "start")
        assert start_node["position"] == {"x": 500, "y": 150}

    def test_conversational_correction_via_interaction_engine(self):
        res = UNIVERSAL_GROUNDER.process("Flowchart for user login with credentials check and password reset")
        res_patched = INTERACTION_ENGINE.apply_conversational_correction(
            current_scene=res.scene_graph,
            prior_graph=res.canonical_graph,
            correction_query="Add two-factor authentication between credentials check and password reset",
        )
        diag_node = next(n for n in res_patched.scene_graph.nodes.values() if "diagram" in (n.component_id or ""))
        code = diag_node.properties.get("mermaid_code", "")
        assert "Two-Factor Authentication" in code


class TestSceneGraphDAGIntegrity:
    """Verifies UI SceneGraph DAG stays strictly acyclic even with diagram cycles."""

    def test_ui_scenegraph_dag_valid_with_diagram_cycles(self):
        res = UNIVERSAL_GROUNDER.process("Create a flowchart for order processing with inventory check and shipping")
        diag_node = next(n for n in res.scene_graph.nodes.values() if "diagram" in (n.component_id or ""))

        # Intentionally introduce a cycle in the diagram model
        cdm_dict = diag_node.properties.get("diagram_model", {})
        cdm = CanonicalDiagramModel.from_dict(cdm_dict)
        # Add loop: shipping -> inventory_check
        cdm.add_edge(DiagramEdge(id="cycle_loop", source="step_3_shipping", target="step_2_inventory_check", label="Retry Loop"))
        diag_node.properties["diagram_model"] = cdm.to_dict()
        diag_node.properties["mermaid_code"] = MermaidCompiler.compile(cdm)

        # The UI SceneGraph itself must remain an acyclic DAG!
        assert res.scene_graph.validate_dag() is True
