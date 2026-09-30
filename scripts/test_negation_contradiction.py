"""
Test Negation and Contradiction Reasoning in CR-LDT v2.

Tests:
1. Implication + Negation:
   A = TRUE, A -> B, B -> NOT C
   Expected: A=TRUE, B=TRUE, C=FALSE.
2. Contradiction / Conflict:
   A = TRUE, A -> B, A -> NOT B
   Expected: A=TRUE, B=CONFLICT.
"""

import os
import sys
import random
import torch
import torch.nn as nn
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.data.graph_deduction import (
    generate_implication_chain_problem,
    collate_graph_deduction_batch,
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
    RELATION_IMPLIES,
    RELATION_NOT_IMPLIES,
    GraphDeductionProblem,
    GraphDeductionOracle,
)
from src.models.lattice_reasoner_v2 import ContrastiveLatticeReasonerV2
from scripts.train_and_eval_v2 import train_v2_model, evaluate_v2_model


def main():
    device = "cpu"
    rng = random.Random(42)

    print("\n=======================================================")
    print("Testing Negation and Contradiction in CR-LDT v2")
    print("=======================================================")

    # Generate training set with Implication + Negation + Contradiction
    train_probs = []
    for i in range(500):
        p = generate_implication_chain_problem(
            rng,
            f"neg_{i}",
            depth=rng.choice([1, 2, 3]),
            num_entities=6,
            support_negation=True,
            support_contradiction=True,
        )
        train_probs.append(p)

    val_probs = []
    for i in range(150):
        p = generate_implication_chain_problem(
            random.Random(2000 + i),
            f"neg_val_{i}",
            depth=rng.choice([1, 2, 3]),
            num_entities=6,
            support_negation=True,
            support_contradiction=True,
        )
        val_probs.append(p)

    print(f"Generated {len(train_probs)} problems with negation and contradiction.")

    # Train model
    model = train_v2_model(train_probs, device, embed_dim=64, hidden_dim=64, epochs=40, lr=3e-3, t_train=4)

    # Evaluate
    metrics = evaluate_v2_model(model, val_probs, device, num_steps=4)
    print("\n--- Negation & Contradiction Evaluation Results ---")
    print(f"Node-Level Belief Accuracy:  {metrics['node_acc']*100:.2f}%")
    print(f"Exact-Set Accuracy:          {metrics['exact_acc']*100:.2f}%")
    print(f"Candidate F1:                {metrics['f1']*100:.2f}%")
    print(f"Brier Score:                 {metrics['brier']:.4f}")

    # Specific deterministic diagnostic test cases:
    print("\n--- Diagnostic Test Cases ---")
    # Test Case 1: Simple Negation
    # Node 0 (TRUE) -> NOT Node 1.
    p_neg = GraphDeductionProblem(
        problem_id="case_negation",
        num_entities=4,
        entity_names=["node_0", "node_1", "node_2", "node_3"],
        depth=1,
        edges=[(0, 1, RELATION_NOT_IMPLIES)],
        evidence={0: BELIEF_TRUE},
        query_candidates=[0, 1, 2, 3],
        target_viable=[1, 0, 0, 0],
        trajectory_beliefs=GraphDeductionOracle.simulate(4, [(0, 1, RELATION_NOT_IMPLIES)], {0: BELIEF_TRUE}, max_steps=3),
    )

    batch_neg = collate_graph_deduction_batch([p_neg], embed_dim=64, device=device)
    with torch.no_grad():
        out_neg = model(
            entity_embeddings=batch_neg["entity_embeddings"],
            edge_index=batch_neg["edge_index"],
            edge_type=batch_neg["edge_type"],
            edge_mask=batch_neg["edge_mask"],
            initial_evidence=batch_neg["initial_evidence"],
            candidate_entities=batch_neg["candidate_entities"],
            candidate_mask=batch_neg["candidate_mask"],
            num_steps=3,
        )
    b_probs = out_neg["final_belief_probs"][0]
    pred_states = b_probs.argmax(dim=-1).cpu().tolist()
    state_names = ["UNKNOWN", "TRUE", "FALSE", "CONFLICT"]
    print(f"Case 1 (A=TRUE, A -> NOT B): Node 0 = {state_names[pred_states[0]]} (P={b_probs[0, 1]:.3f}), Node 1 = {state_names[pred_states[1]]} (P(FALSE)={b_probs[1, 2]:.3f})")

    # Test Case 2: Contradiction
    # Node 0 (TRUE) -> Node 1 AND Node 0 -> NOT Node 1.
    p_contra = GraphDeductionProblem(
        problem_id="case_conflict",
        num_entities=4,
        entity_names=["node_0", "node_1", "node_2", "node_3"],
        depth=1,
        edges=[(0, 1, RELATION_IMPLIES), (0, 1, RELATION_NOT_IMPLIES)],
        evidence={0: BELIEF_TRUE},
        query_candidates=[0, 1, 2, 3],
        target_viable=[1, 0, 0, 0],
        trajectory_beliefs=GraphDeductionOracle.simulate(4, [(0, 1, RELATION_IMPLIES), (0, 1, RELATION_NOT_IMPLIES)], {0: BELIEF_TRUE}, max_steps=3),
    )

    batch_contra = collate_graph_deduction_batch([p_contra], embed_dim=64, device=device)
    with torch.no_grad():
        out_contra = model(
            entity_embeddings=batch_contra["entity_embeddings"],
            edge_index=batch_contra["edge_index"],
            edge_type=batch_contra["edge_type"],
            edge_mask=batch_contra["edge_mask"],
            initial_evidence=batch_contra["initial_evidence"],
            candidate_entities=batch_contra["candidate_entities"],
            candidate_mask=batch_contra["candidate_mask"],
            num_steps=3,
        )
    b_probs_c = out_contra["final_belief_probs"][0]
    pred_states_c = b_probs_c.argmax(dim=-1).cpu().tolist()
    print(f"Case 2 (A=TRUE, A -> B, A -> NOT B): Node 1 State = {state_names[pred_states_c[1]]} (P(CONFLICT)={b_probs_c[1, 3]:.3f})")


if __name__ == "__main__":
    main()
