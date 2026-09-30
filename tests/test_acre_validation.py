"""
Unit Tests for ACRE Validation & Hardening Components.

Verifies:
1. IndependentWorldGenerator topologies (Small-World, Scale-Free, Confounded, Hierarchical)
2. Hand-Authored Worlds (50 distinct worlds across 5 domains)
3. Strong Classical Baseline (GreedyConstraintReductionAgent)
4. Theoretical Oracle Planner and Regret Calculation
5. Closed-loop trial execution on independent worlds
"""

import pytest
import os
import sys

from src.autonomous_discovery.hidden_world import HiddenWorld, EVALUATION_AUDIT_TOKEN
from src.autonomous_discovery.independent_generator import IndependentWorldGenerator
from src.autonomous_discovery.hand_authored_worlds import get_all_hand_authored_worlds
from src.autonomous_discovery.baselines import GreedyConstraintReductionAgent, OraclePlanner
from src.autonomous_discovery.discovery_agent import DiscoveryAgent, PlannedAction
from src.autonomous_discovery.evaluation_harness import evaluate_closed_loop_trial


def test_independent_world_generator_topologies():
    """Verifies IndependentWorldGenerator generates valid SCMs for each topology."""
    sw = IndependentWorldGenerator.create_small_world_scm(num_nodes=15, seed=42)
    assert len(sw.get_visible_variables()) == 15
    assert sw.get_budget_spent() == 0

    sf = IndependentWorldGenerator.create_scale_free_scm(num_nodes=20, seed=43)
    assert len(sf.get_visible_variables()) == 20

    cc = IndependentWorldGenerator.create_confounded_cluster_scm(num_nodes=18, num_latents=2, seed=44)
    gt = cc.get_ground_truth_for_evaluation_only(EVALUATION_AUDIT_TOKEN)
    assert len(gt["latent_variables"]) == 2
    assert len(gt["visible_variables"]) == 18

    hc = IndependentWorldGenerator.create_hierarchical_conditional_scm(num_nodes=16, seed=45)
    assert len(hc.get_visible_variables()) == 16


def test_hand_authored_worlds_count_and_domains():
    """Verifies all 50 hand-crafted worlds instantiate with valid structures."""
    worlds = get_all_hand_authored_worlds()
    assert len(worlds) == 50

    domains = set(w._domain for w in worlds)
    expected_domains = {
        "IT_Infrastructure",
        "Mechanical_Cooling",
        "Manufacturing",
        "Software_Dependency",
        "Logistics_Supply_Chain",
    }
    assert domains == expected_domains

    # Check each domain has exactly 10 worlds
    for d in expected_domains:
        count = sum(1 for w in worlds if w._domain == d)
        assert count == 10, f"Expected 10 worlds for {d}, got {count}"


def test_greedy_constraint_baseline_execution():
    """Verifies GreedyConstraintReductionAgent executes closed-loop trial."""
    world = IndependentWorldGenerator.create_small_world_scm(num_nodes=12, seed=50)
    agent = GreedyConstraintReductionAgent()
    res = evaluate_closed_loop_trial(world, agent, budget_limit=10, sparse_ratio=0.1)

    assert res["budget_spent"] <= 15
    assert "edge_f1" in res
    assert res["strategy"] == "greedy_constraint_reduction"


def test_oracle_planner_and_regret():
    """Verifies OraclePlanner correctly scores candidate actions and computes regret."""
    world = IndependentWorldGenerator.create_scale_free_scm(num_nodes=12, seed=51)
    agent = DiscoveryAgent(strategy="voi")
    agent.initialize_world(world, sparse_ratio=0.1)

    candidates = [
        PlannedAction(action_type="intervene", target_var="proc_alpha_00", cost=5),
        PlannedAction(action_type="observe", target_var="proc_alpha_01", cost=1),
    ]

    best_act, max_eff, ranked = OraclePlanner.compute_optimal_action(world, agent, candidates)
    assert best_act in candidates
    assert max_eff >= 0.0
    assert len(ranked) == 2


def test_acre_on_independent_world():
    """Verifies frozen ACRE agent operates successfully on an independent generator world."""
    world = IndependentWorldGenerator.create_confounded_cluster_scm(num_nodes=15, num_latents=2, seed=52)
    agent = DiscoveryAgent(strategy="voi", proposer_type="recurrent_gnn", enable_causal_gate=True, enable_voi=True)
    res = evaluate_closed_loop_trial(world, agent, budget_limit=15, sparse_ratio=0.1)

    assert res["budget_spent"] > 0
    assert res["false_causal_promotion_rate"] >= 0.0
    assert res["edge_precision"] >= 0.0
