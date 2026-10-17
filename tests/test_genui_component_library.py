"""Unit tests for the Universal Component Library (60 components across 6 families).

Verifies schema validity, props contract declarations, default scene node instantiation,
action declarations, and validation logic.
"""

from __future__ import annotations

import pytest

from acre.advanced_ui.scene_graph import SceneNode
from acre.intent_aware.schemas import ActionMode
from acre.reference_app.component_registry import (
    UNIVERSAL_COMPONENT_REGISTRY,
    ComponentFamily,
    UniversalComponentRegistry,
    UniversalComponentSchema,
)


def test_registry_contains_100_components():
    """Verify registry contains exactly 100 distinct components."""
    schemas = UNIVERSAL_COMPONENT_REGISTRY.list_all()
    assert len(schemas) == 100
    assert UNIVERSAL_COMPONENT_REGISTRY.count() == 100


def test_family_distribution():
    """Verify the exact distribution across the 6 component families."""
    counts = {
        family: len(UNIVERSAL_COMPONENT_REGISTRY.list_by_family(family))
        for family in ComponentFamily
    }
    assert counts[ComponentFamily.INFORMATION] == 16
    assert counts[ComponentFamily.VISUALIZATION] == 17
    assert counts[ComponentFamily.FORMS] == 17
    assert counts[ComponentFamily.PRODUCTIVITY] == 16
    assert counts[ComponentFamily.COMMERCE] == 8
    assert counts[ComponentFamily.WORKFLOW] == 26
    assert sum(counts.values()) == 100


def test_each_schema_integrity():
    """Test integrity and compliance of every component schema in the registry."""
    for schema in UNIVERSAL_COMPONENT_REGISTRY.list_all():
        # Basic metadata
        assert schema.id, f"Schema missing id: {schema}"
        assert schema.family in list(ComponentFamily), f"Unknown family: {schema.family}"
        assert len(schema.semantic_description) > 10, f"Description too short for {schema.id}"
        assert len(schema.example_queries) >= 2, f"At least 2 example queries expected for {schema.id}"
        assert isinstance(schema.supported_ui_actions, list)

        # Contract
        props = schema.props
        assert len(props) >= 1, f"Expected at least 1 prop for {schema.id}"

        # Default values check
        defaults = schema.get_effective_props({})
        assert isinstance(defaults, dict)

        # Create default SceneNode
        node = SceneNode(
            id=f"test_{schema.id}",
            node_type="COMPONENT",
            label=schema.title,
            component_id=schema.id,
            data=defaults,
            properties={"layout": "span-12"},
        )
        assert isinstance(node, SceneNode)
        assert node.id == f"test_{schema.id}"
        assert node.component_id == schema.id
        assert isinstance(node.data, dict)


def test_props_validation():
    """Test that schema validation correctly detects missing required props."""
    task_schema = UNIVERSAL_COMPONENT_REGISTRY.get("task_list")
    assert task_schema is not None

    # Valid props
    valid, errors = task_schema.validate_props({
        "title": "My Tasks",
        "items": [{"id": "1", "title": "Do homework", "completed": False}]
    })
    assert valid is True
    assert len(errors) == 0

    # Missing required 'items'
    valid, errors = task_schema.validate_props({"title": "My Tasks"})
    assert valid is False
    assert any("items" in err for err in errors)


def test_family_lookup():
    """Test filtering components by family."""
    viz_schemas = UNIVERSAL_COMPONENT_REGISTRY.list_by_family(ComponentFamily.VISUALIZATION)
    assert len(viz_schemas) == 17
    viz_ids = [s.id for s in viz_schemas]
    assert "kpi_card" in viz_ids
    assert "bar_chart" in viz_ids
    assert "line_chart" in viz_ids
    assert "donut_chart" in viz_ids
    assert "scatter_plot" in viz_ids


def test_action_declarations():
    """Verify that supported actions align with standard contract."""
    for schema in UNIVERSAL_COMPONENT_REGISTRY.list_all():
        assert len(schema.supported_actions) >= 1
        for act in schema.supported_actions:
            assert isinstance(act, ActionMode) or act.value in ["view", "edit", "submit", "inspect", "select"]
