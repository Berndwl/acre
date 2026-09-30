"""
Unit Test Suite for CR-LDT V9: Autonomous Discovery in Hidden Worlds.

Validates:
1. HiddenWorld encapsulation and oracle leakage defense.
2. World families A through I generation.
3. DiscoveryAgent closed-loop execution and action planning.
4. Belief revision on surprise and model mismatch.
5. Evaluation harness and metric computation.
"""

import pytest

from src.autonomous_discovery.hidden_world import (
    HiddenWorld,
    SCMNode,
    EVALUATION_AUDIT_TOKEN,
    OracleLeakageError,
)
from src.autonomous_discovery.world_generator import generate_world_by_spec
from src.autonomous_discovery.discovery_agent import DiscoveryAgent, PlannedAction
from src.autonomous_discovery.evaluation_harness import evaluate_closed_loop_trial


def test_hidden_world_encapsulation_and_leakage_defense():
    """Validates that HiddenWorld blocks unauthorized access to private ground-truth."""
    world = generate_world_by_spec("SIMPLE_DAG", scale=10, seed=42)

    # Public interaction succeeds
    visible = world.get_visible_variables()
    assert len(visible) == 10
    obs = world.observe(visible[0])
    assert obs in (0, 1)

    # Intervene succeeds and consumes cost 5
    init_budget = world.get_budget_spent()
    world.intervene(visible[0], 1)
    assert world.get_budget_spent() == init_budget + 5
    world.reset_interventions()

    # Unauthorized access to ground truth raises OracleLeakageError
    with pytest.raises(OracleLeakageError):
        world.get_ground_truth_for_evaluation_only("unauthorized_agent_token")

    # Authorized access with evaluation secret succeeds
    gt = world.get_ground_truth_for_evaluation_only(EVALUATION_AUDIT_TOKEN)
    assert "true_edges" in gt
    assert len(gt["true_edges"]) > 0


def test_world_families_generation():
    """Validates generation of all 9 world families A through I."""
    families = ["A", "B", "C", "D", "E", "F", "G", "H", "I"]
    for fam in families:
        world = generate_world_by_spec(fam, scale=15, seed=42)
        visible = world.get_visible_variables()
        assert len(visible) > 0
        init_obs = world.get_initial_observations(sparse_ratio=0.10)
        assert len(init_obs) >= 1


def test_discovery_agent_step_and_budget_consumption():
    """Validates that DiscoveryAgent executes closed-loop steps and consumes budget."""
    world = generate_world_by_spec("BRANCHING", scale=12, seed=42)
    agent = DiscoveryAgent(strategy="voi", proposer_type="recurrent_gnn", enable_causal_gate=True, enable_voi=True)

    agent.initialize_world(world, sparse_ratio=0.10)
    assert len(agent.observed_evidence) >= 1

    res = agent.step(world)
    assert res["status"] in ("CONTINUE", "STOPPED")
    assert world.get_budget_spent() > 0


def test_belief_revision_on_surprise():
    """Validates surprise handling and model mismatch detection."""
    world = generate_world_by_spec("SIMPLE_DAG", scale=10, seed=42)
    agent = DiscoveryAgent(strategy="voi", proposer_type="pairwise_bilinear", enable_causal_gate=True, enable_voi=True)
    agent.initialize_world(world, sparse_ratio=0.10)

    # Manually assert a derived belief that will be contradicted
    test_var = world.get_visible_variables()[1]
    agent.beliefs[test_var] = 1 # Believes it is TRUE

    # Observe that it is actually 0 -> trigger surprise
    agent._handle_observation_result(test_var, 0)
    assert agent.model_mismatches_count >= 1
    assert agent.observed_evidence[test_var] == 2 # BELIEF_FALSE code in Belnap is 2


def test_closed_loop_evaluation_trial():
    """Validates that evaluate_closed_loop_trial runs to completion and produces valid metrics."""
    world = generate_world_by_spec("SIMPLE_DAG", scale=10, seed=42)
    agent = DiscoveryAgent(strategy="voi", proposer_type="recurrent_gnn", enable_causal_gate=True, enable_voi=True)

    res = evaluate_closed_loop_trial(world, agent, budget_limit=5, sparse_ratio=0.10)

    assert "edge_f1" in res
    assert "belief_accuracy" in res
    assert "causal_precision" not in res # In res it's called false_causal_promotion_rate
    assert "false_causal_promotion_rate" in res
    assert res["budget_spent"] <= 10 # 5 budget limit + last step overhead
    assert res["steps_taken"] >= 1
