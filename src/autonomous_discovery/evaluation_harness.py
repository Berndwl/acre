"""
Evaluation Harness for CR-LDT V9: Autonomous Discovery in Hidden Worlds.

Executes closed-loop discovery experiments across world families, scales, noise levels, and budgets.
Computes graph recovery metrics, epistemic correctness, belief accuracy, and query efficiency.
"""

from __future__ import annotations
import math
import time
from typing import Dict, List, Tuple, Any, Optional, Set

from src.autonomous_discovery.hidden_world import HiddenWorld, EVALUATION_AUDIT_TOKEN
from src.autonomous_discovery.discovery_agent import DiscoveryAgent
from src.causal_discovery.types import EpistemicStatus, IdentifiabilityStatus
from src.models.incremental_belnap_reasoner import (
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
)


def evaluate_closed_loop_trial(
    world: HiddenWorld,
    agent: DiscoveryAgent,
    budget_limit: int = 20,
    sparse_ratio: float = 0.05,
) -> Dict[str, Any]:
    """
    Executes one complete autonomous trial up to budget_limit.
    Computes all standard V9 metrics against private ground truth using audit token.
    """
    t0 = time.perf_counter()

    # Step 0: Agent receives initial observations
    agent.initialize_world(world, sparse_ratio=sparse_ratio)

    step_count = 0
    while world.get_budget_spent() < budget_limit and step_count < 100:
        step_count += 1
        res = agent.step(world)
        if res.get("status") == "STOPPED":
            break

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    latency_per_step = elapsed_ms / max(1, step_count)

    # Evaluation against ground truth using secure audit token
    gt = world.get_ground_truth_for_evaluation_only(EVALUATION_AUDIT_TOKEN)
    true_edges: Set[Tuple[str, str, bool]] = set(gt["true_edges"])
    true_edge_pairs: Set[Tuple[str, str]] = set((u, v) for u, v, _ in true_edges)
    latent_set: Set[str] = set(gt["latent_variables"])

    # Discovered edges from agent's accepted rules
    discovered_rules = agent.accepted_rules
    discovered_edges: Set[Tuple[str, str, bool]] = set()
    for r in discovered_rules:
        src = r.antecedents[0][0]
        dst = r.consequent_entity
        pol = (r.consequent_polarity == BELIEF_TRUE)
        discovered_edges.add((src, dst, pol))

    discovered_pairs: Set[Tuple[str, str]] = set((u, v) for u, v, _ in discovered_edges)

    # 1. Graph Recovery Metrics
    # Filter true edges to visible variables
    visible_true_pairs = set((u, v) for u, v in true_edge_pairs if u not in latent_set and v not in latent_set)
    visible_true_edges = set((u, v, pol) for u, v, pol in true_edges if u not in latent_set and v not in latent_set)

    true_pos_pairs = discovered_pairs.intersection(visible_true_pairs)
    edge_precision = (len(true_pos_pairs) / len(discovered_pairs)) if discovered_pairs else 1.0
    edge_recall = (len(true_pos_pairs) / len(visible_true_pairs)) if visible_true_pairs else 1.0
    edge_f1 = (2.0 * edge_precision * edge_recall / (edge_precision + edge_recall)) if (edge_precision + edge_recall) > 0 else 0.0

    # Direction Accuracy on discovered true undirected pairs
    correct_direction = 0
    for u, v in true_pos_pairs:
        if (u, v) in visible_true_pairs:
            correct_direction += 1
    direction_accuracy = (correct_direction / len(true_pos_pairs)) if true_pos_pairs else 1.0

    # Signed Edge Accuracy
    signed_correct = 0
    for u, v, pol in discovered_edges:
        if (u, v, pol) in visible_true_edges:
            signed_correct += 1
    signed_accuracy = (signed_correct / len(discovered_edges)) if discovered_edges else 1.0

    # 2. Epistemic Correctness & False Promotions
    false_causal_edges = len(discovered_pairs - visible_true_pairs)
    false_causal_promotion_rate = (false_causal_edges / len(discovered_pairs)) if discovered_pairs else 0.0

    # Logical False Deductions
    derived_beliefs = agent.beliefs
    factual_state = gt["factual_state"]
    correct_beliefs = 0
    false_beliefs = 0
    unknown_count = 0

    for var in gt["visible_variables"]:
        b_val = derived_beliefs.get(var, BELIEF_UNKNOWN)
        gt_val = factual_state.get(var, 0)
        expected_b = BELIEF_TRUE if gt_val == 1 else BELIEF_FALSE

        if b_val == BELIEF_UNKNOWN:
            unknown_count += 1
        elif b_val == expected_b:
            correct_beliefs += 1
        else:
            false_beliefs += 1

    total_vis = len(gt["visible_variables"])
    belief_accuracy = (correct_beliefs / total_vis) if total_vis > 0 else 1.0
    unsupported_deduction_rate = (false_beliefs / (correct_beliefs + false_beliefs)) if (correct_beliefs + false_beliefs) > 0 else 0.0

    # 3. Efficiency Metrics
    budget_used = world.get_budget_spent()
    info_gain_per_query = (len(true_pos_pairs) / budget_used) if budget_used > 0 else 0.0
    correct_beliefs_per_query = (correct_beliefs / budget_used) if budget_used > 0 else 0.0

    return {
        "world_name": gt["name"],
        "domain": gt["domain"],
        "strategy": agent.strategy,
        "proposer_type": agent.proposer_type,
        "enable_causal_gate": agent.enable_causal_gate,
        "enable_voi": agent.enable_voi,
        "budget_limit": budget_limit,
        "budget_spent": budget_used,
        "steps_taken": step_count,
        "latency_per_step_ms": round(latency_per_step, 2),
        "total_latency_ms": round(elapsed_ms, 2),
        "visible_variables_count": total_vis,
        "visible_true_edges_count": len(visible_true_pairs),
        "discovered_edges_count": len(discovered_pairs),
        "edge_precision": round(edge_precision, 4),
        "edge_recall": round(edge_recall, 4),
        "edge_f1": round(edge_f1, 4),
        "direction_accuracy": round(direction_accuracy, 4),
        "signed_accuracy": round(signed_accuracy, 4),
        "false_causal_promotion_rate": round(false_causal_promotion_rate, 4),
        "unsupported_deduction_rate": round(unsupported_deduction_rate, 4),
        "belief_accuracy": round(belief_accuracy, 4),
        "unknown_variables_count": unknown_count,
        "model_mismatches_recovered": agent.model_mismatches_count,
        "info_gain_per_query": round(info_gain_per_query, 4),
        "correct_beliefs_per_query": round(correct_beliefs_per_query, 4),
    }
