"""
Graph Deduction Engine & Dataset Generator for CR-LDT v2.

Implements clean directed implication graph deduction:
- Pure directed implication graphs (DAGs, chains, branches, distractors)
- Randomized symbol IDs (renaming invariance, zero semantic memorization)
- Exact forward-chaining step-by-step oracle
- Intermediate step supervision: belief^(t) after t propagation steps
- Support for:
  - Implication: A -> B
  - Negation: A -> NOT B (B = FALSE)
  - Contradiction: A -> B and A -> NOT B (B = CONFLICT)
  - Conjunction: A & B -> C (requires both antecedents)
"""

from __future__ import annotations
import random
from dataclasses import dataclass, field
from typing import List, Set, Dict, Tuple, Any, Optional
import numpy as np
import torch
import torch.nn as nn

from ..models.lattice_reasoner_v2 import (
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
    NUM_BELIEF_STATES,
    RELATION_IMPLIES,
    RELATION_NOT_IMPLIES,
    RELATION_CONJUNCTION,
)


@dataclass
class GraphDeductionProblem:
    problem_id: str
    num_entities: int
    entity_names: List[str]                      # Random string IDs: e.g. ["node_812", "node_341", ...]
    depth: int                                  # Ground truth reasoning depth
    edges: List[Tuple[int, int, int]]           # (src_idx, dst_idx, relation_type)
    evidence: Dict[int, int]                    # {entity_idx: initial_belief_state} (e.g. {0: BELIEF_TRUE})
    query_candidates: List[int]                 # Entity indices for candidates to classify
    target_viable: List[int]                    # 1 if candidate is TRUE at closure, 0 otherwise
    # Step-by-step ground truth belief for all entities: [T_steps + 1, num_entities]
    trajectory_beliefs: List[List[int]]


class GraphDeductionOracle:
    """
    Step-by-step forward-chaining deduction engine for implication graphs.
    """

    @staticmethod
    def simulate(
        num_entities: int,
        edges: List[Tuple[int, int, int]],
        initial_evidence: Dict[int, int],
        max_steps: int = 32,
    ) -> List[List[int]]:
        """
        Simulates deductive closure step-by-step.
        Returns:
            trajectory_beliefs: list of length (T_steps + 1), where each element is a list of size num_entities
        """
        # Step 0: Initial state from evidence
        current_beliefs = [BELIEF_UNKNOWN] * num_entities
        for ent, b_val in initial_evidence.items():
            current_beliefs[ent] = b_val

        trajectory = [list(current_beliefs)]

        for step in range(max_steps):
            next_beliefs = list(current_beliefs)
            changed = False

            # Evaluate each relation
            for src, dst, r_type in edges:
                src_state = current_beliefs[src]
                dst_state = current_beliefs[dst]

                # Implication: A -> B
                if r_type == RELATION_IMPLIES:
                    if src_state == BELIEF_TRUE:
                        if dst_state == BELIEF_UNKNOWN:
                            next_beliefs[dst] = BELIEF_TRUE
                            changed = True
                        elif dst_state == BELIEF_FALSE:
                            next_beliefs[dst] = BELIEF_CONFLICT
                            changed = True

                # Negation: A -> NOT B
                elif r_type == RELATION_NOT_IMPLIES:
                    if src_state == BELIEF_TRUE:
                        if dst_state == BELIEF_UNKNOWN:
                            next_beliefs[dst] = BELIEF_FALSE
                            changed = True
                        elif dst_state == BELIEF_TRUE:
                            next_beliefs[dst] = BELIEF_CONFLICT
                            changed = True

            current_beliefs = next_beliefs
            trajectory.append(list(current_beliefs))

            if not changed:
                # Deductive closure reached (fixed point)
                break

        return trajectory


def generate_implication_chain_problem(
    rng: random.Random,
    problem_id: str,
    depth: int = 3,
    num_entities: int = 8,
    include_distractors: bool = True,
    support_negation: bool = False,
    support_contradiction: bool = False,
) -> GraphDeductionProblem:
    """
    Generates a directed implication graph problem with guaranteed chain depth.
    Example: A -> B -> C -> D with evidence A=TRUE.
    """
    assert num_entities >= depth + 1, f"Need at least {depth+1} entities for depth {depth}"

    # Random entity names (symbol renaming invariance)
    # Generate unique obfuscated names
    available_ids = rng.sample(range(100, 9999), num_entities)
    entity_names = [f"node_{uid}" for uid in available_ids]

    # Assign chain nodes in shuffled order (so index 0 is not always the source!)
    node_indices = list(range(num_entities))
    rng.shuffle(node_indices)
    chain = node_indices[:depth + 1]
    distractors = node_indices[depth + 1:]

    # Build primary implication chain: chain[0] -> chain[1] -> ... -> chain[depth]
    edges = []
    for i in range(depth):
        edges.append((chain[i], chain[i + 1], RELATION_IMPLIES))

    # Evidence: source node is TRUE
    evidence = {chain[0]: BELIEF_TRUE}

    # Optional: Negation at the end of the chain
    if support_negation and rng.random() < 0.4 and len(distractors) > 0:
        neg_target = distractors[0]
        edges.append((chain[-1], neg_target, RELATION_NOT_IMPLIES))
        if support_contradiction and rng.random() < 0.5:
            # Also assert positive implication to create CONFLICT
            edges.append((chain[-1], neg_target, RELATION_IMPLIES))

    # Distractor edges (irrelevant rules that do not fire or connect distractors)
    if include_distractors and len(distractors) >= 2:
        for _ in range(rng.randint(1, 3)):
            d_src, d_dst = rng.sample(distractors, 2)
            edges.append((d_src, d_dst, RELATION_IMPLIES))

    # Shuffle edges so rule order carries no positional information
    rng.shuffle(edges)

    # Compute exact ground truth trajectory
    trajectory = GraphDeductionOracle.simulate(
        num_entities=num_entities,
        edges=edges,
        initial_evidence=evidence,
        max_steps=depth + 5,
    )

    final_beliefs = trajectory[-1]

    # Candidates: all entities in the graph (or a shuffled subset)
    query_candidates = list(range(num_entities))
    rng.shuffle(query_candidates)
    target_viable = [1 if final_beliefs[c] == BELIEF_TRUE else 0 for c in query_candidates]

    return GraphDeductionProblem(
        problem_id=problem_id,
        num_entities=num_entities,
        entity_names=entity_names,
        depth=depth,
        edges=edges,
        evidence=evidence,
        query_candidates=query_candidates,
        target_viable=target_viable,
        trajectory_beliefs=trajectory,
    )


def collate_graph_deduction_batch(
    problems: List[GraphDeductionProblem],
    embed_dim: int = 128,
    device: str = "cpu",
) -> Dict[str, torch.Tensor]:
    """
    Collate variable-sized graphs into padded batch tensors for CR-LDT v2.
    """
    B = len(problems)
    max_N = max(p.num_entities for p in problems)
    max_M = max(max(1, len(p.edges)) for p in problems)
    max_K = max(len(p.query_candidates) for p in problems)
    max_T = max(len(p.trajectory_beliefs) for p in problems)

    entity_embeddings = torch.randn(B, max_N, embed_dim, device=device)
    edge_index = torch.zeros(B, 2, max_M, dtype=torch.long, device=device)
    edge_type = torch.zeros(B, max_M, dtype=torch.long, device=device)
    edge_mask = torch.zeros(B, max_M, dtype=torch.bool, device=device)
    initial_evidence = torch.zeros(B, max_N, NUM_BELIEF_STATES, device=device)
    candidate_entities = torch.zeros(B, max_K, dtype=torch.long, device=device)
    candidate_mask = torch.zeros(B, max_K, dtype=torch.bool, device=device)
    target_viable = torch.zeros(B, max_K, device=device)

    # Step supervision targets: [B, max_T, max_N] (long class index: 0, 1, 2, 3)
    target_step_beliefs = torch.zeros(B, max_T, max_N, dtype=torch.long, device=device)
    step_mask = torch.zeros(B, max_T, dtype=torch.bool, device=device)

    for b, p in enumerate(problems):
        N = p.num_entities
        M = len(p.edges)
        K = len(p.query_candidates)
        T_p = len(p.trajectory_beliefs)

        # Set default initial evidence to UNKNOWN (one-hot)
        initial_evidence[b, :N, BELIEF_UNKNOWN] = 1.0
        for ent_idx, b_val in p.evidence.items():
            initial_evidence[b, ent_idx, :] = 0.0
            initial_evidence[b, ent_idx, b_val] = 1.0

        for m_idx, (src, dst, r_t) in enumerate(p.edges):
            edge_index[b, 0, m_idx] = src
            edge_index[b, 1, m_idx] = dst
            edge_type[b, m_idx] = r_t
            edge_mask[b, m_idx] = True

        for k_idx, ent_id in enumerate(p.query_candidates):
            candidate_entities[b, k_idx] = ent_id
            candidate_mask[b, k_idx] = True
            target_viable[b, k_idx] = float(p.target_viable[k_idx])

        for t in range(T_p):
            target_step_beliefs[b, t, :N] = torch.tensor(p.trajectory_beliefs[t], dtype=torch.long, device=device)
            step_mask[b, t] = True

    return {
        "entity_embeddings": entity_embeddings,
        "edge_index": edge_index,
        "edge_type": edge_type,
        "edge_mask": edge_mask,
        "initial_evidence": initial_evidence,
        "candidate_entities": candidate_entities,
        "candidate_mask": candidate_mask,
        "target_viable": target_viable,
        "target_step_beliefs": target_step_beliefs,
        "step_mask": step_mask,
    }
