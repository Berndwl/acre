"""Focused regression tests for ACRE-GDC v0.2b frontier repair."""

from src.acre.benchmarks.agents.qwen_plan_executor import AdaptiveACREAgent


IDENTITY = {
    "item_01": "quartz",
    "item_03": "flint",
    "item_05": "heart_of_the_sea",
    "item_06": "dragon_breath",
}


def _agent(dynamic=True):
    return AdaptiveACREAgent(
        enable_gdc=True,
        enable_dynamic_repair=dynamic,
        identity_map=IDENTITY,
    )


def _scenario_info():
    return {
        "alias_map": IDENTITY,
        "goal_item": "item_06",
        "blocks": [],
        "stations": [{
            "alias": "station_01",
            "recipes": [
                {
                    "recipe_id": "transform_01",
                    "inputs": {"quartz": 2},
                    "outputs": {"flint": 1},
                },
                {
                    "recipe_id": "alternative_transform",
                    "inputs": {"quartz": 1},
                    "outputs": {"flint": 1},
                },
            ],
        }],
    }


def test_missing_precondition_keeps_producer_as_contradiction_and_revises_quantity():
    agent = _agent()
    agent.last_backward_info = {
        "goal_path_operations": {"transform_01", "synth_01"},
        "frontier_candidates": {"USE_STATION:station_01:transform_01"},
    }

    agent._update_epistemic_state(
        "USE_STATION:station_01:transform_01",
        "USE_STATION",
        "station_01",
        "transform_01",
        {
            "success": False,
            "details": "Missing required ingredients (minecraft:quartz, needed 3)",
        },
        {"inventory": {}},
    )

    assert agent.hypotheses["USE_STATION:station_01:transform_01"]["belnap"] == "CONTRADICTION"
    assert agent.dynamic_input_overrides == {"transform_01": {"item_01": 3}}
    assert agent.goal_frontier_version == 1
    assert agent.repair_active is True
    assert agent.repair_target == "item_01"
    assert agent.repair_required_quantity == 3


def test_quantity_revision_changes_only_the_affected_operation_candidate():
    agent = _agent()
    agent.dynamic_input_overrides = {"transform_01": {"item_01": 3}}
    candidates = agent._generate_candidates(
        {"region": "REGION_A", "inventory": {}},
        _scenario_info(),
    )
    by_operation = {candidate.operation_id: candidate for candidate in candidates}

    assert by_operation["transform_01"].proposed_inputs == {"item_01": 3}
    assert by_operation["alternative_transform"].proposed_inputs == {"item_01": 1}


def test_alternative_producer_remains_available_after_primary_invalidation():
    agent = _agent()
    agent.last_backward_info = {
        "goal_path_operations": {"transform_01", "alternative_transform"},
        "frontier_candidates": {"USE_STATION:station_01:transform_01"},
    }
    agent._update_epistemic_state(
        "USE_STATION:station_01:transform_01",
        "USE_STATION",
        "station_01",
        "transform_01",
        {
            "success": False,
            "details": "Missing required ingredients (quartz, needed 3)",
        },
        {"inventory": {}},
    )
    candidates = agent._generate_candidates(
        {"region": "REGION_A", "inventory": {}},
        _scenario_info(),
    )

    assert {candidate.operation_id for candidate in candidates} >= {
        "transform_01", "alternative_transform"
    }
    assert agent.repair_affected_frontier_nodes == {
        "USE_STATION:station_01:transform_01"
    }


def test_disabled_repair_preserves_v01_behavior_and_does_not_create_override():
    agent = _agent(dynamic=False)
    agent.last_backward_info = {
        "goal_path_operations": {"transform_01"},
        "frontier_candidates": {"USE_STATION:station_01:transform_01"},
    }
    agent._update_epistemic_state(
        "USE_STATION:station_01:transform_01",
        "USE_STATION",
        "station_01",
        "transform_01",
        {
            "success": False,
            "details": "Missing required ingredients (quartz, needed 3)",
        },
        {"inventory": {}},
    )

    assert agent.goal_frontier_version == 0
    assert agent.dynamic_input_overrides == {}
    assert agent.repair_active is False


def test_repair_frontier_retains_only_goal_relevant_nodes():
    agent = _agent()
    agent.last_backward_info = {
        "goal_path_operations": {"transform_01", "synth_01", "distractor"},
        "frontier_candidates": {
            "USE_STATION:station_01:transform_01",
        },
    }
    agent._update_epistemic_state(
        "USE_STATION:station_01:transform_01",
        "USE_STATION",
        "station_01",
        "transform_01",
        {
            "success": False,
            "details": "Missing required ingredients (quartz, needed 3)",
        },
        {"inventory": {}},
    )
    agent.repair_active = True
    agent._generate_candidates({"region": "REGION_A", "inventory": {}}, _scenario_info())
    agent.repair_retained_frontier_nodes = set(
        agent.last_backward_info["frontier_candidates"]
    )

    assert agent.repair_retained_frontier_nodes == {
        "USE_STATION:station_01:transform_01",
    }
