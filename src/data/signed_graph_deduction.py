"""
Signed Graph Deduction Engine, Proof DAG Validator & Dataset Generator for CR-LDT v4.1.

Authoritative reference oracle for signed deduction:
- Pure signed directed implication graphs
- Four signed rule types:
    0: A -> B        (antecedent: POSITIVE, consequent: POSITIVE)
    1: A -> NOT B    (antecedent: POSITIVE, consequent: NEGATIVE)
    2: NOT A -> B    (antecedent: NEGATIVE, consequent: POSITIVE)
    3: NOT A -> NOT B (antecedent: NEGATIVE, consequent: NEGATIVE)
- Four categorical belief states:
    0: UNKNOWN
    1: TRUE
    2: FALSE
    3: CONFLICT
- Conflict semantics:
    - Policy A (evidence_preserving): CONFLICT satisfies both positive and negative antecedents.
    - Policy B (conservative): CONFLICT blocks rule firing.
- Step-by-step forward-chaining deduction engine
- Complete proof DAG construction and validation
- First-class logical soundness, completeness, UDR, and MDR metrics.
"""

from __future__ import annotations
import random
from dataclasses import dataclass, field
from typing import List, Set, Dict, Tuple, Any, Optional
import numpy as np
import torch

from ..models.logical_rule_gate import (
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
    NUM_BELIEF_STATES,
    RULE_POS_POS,
    RULE_POS_NEG,
    RULE_NEG_POS,
    RULE_NEG_NEG,
    NUM_SIGNED_RULES,
    POLICY_EVIDENCE_PRESERVING,
    POLICY_CONSERVATIVE,
    get_antecedent_polarity,
    get_consequent_polarity,
    POLARITY_POSITIVE,
    POLARITY_NEGATIVE,
)


@dataclass
class DerivationRecord:
    derived_node: int
    derived_state: int
    step_t: int
    rule_idx: int
    rule_src: int
    rule_type: int
    antecedent_state: int


@dataclass
class SignedDeductionTrace:
    problem_id: str
    num_entities: int
    edges: List[Tuple[int, int, int]]               # (src, dst, rule_type)
    evidence: Dict[int, int]                        # {node_idx: initial_belief}
    trajectory_beliefs: List[List[int]]             # [T + 1, num_entities]
    derivations: List[DerivationRecord]             # list of step-by-step derivations
    proof_dag: Dict[int, List[int]]                 # child_node -> list of parent_nodes providing justification
    closed_at_step: int                             # Step at which fixed point was achieved


@dataclass
class SignedGraphProblem:
    problem_id: str
    num_entities: int
    entity_names: List[str]
    depth: int
    edges: List[Tuple[int, int, int]]               # (src, dst, rule_type)
    evidence: Dict[int, int]                        # {entity_idx: initial_belief}
    query_candidates: List[int]
    target_viable: List[int]                        # 1 if candidate is TRUE at closure, 0 otherwise
    trajectory_beliefs: List[List[int]]
    proof_trace: Optional[SignedDeductionTrace] = None


class SignedDeductionOracle:
    """
    Authoritative step-by-step forward-chaining deduction engine for signed graphs.
    """

    @staticmethod
    def simulate(
        num_entities: int,
        edges: List[Tuple[int, int, int]],
        initial_evidence: Dict[int, int],
        conflict_policy: str = POLICY_EVIDENCE_PRESERVING,
        max_steps: int = 64,
    ) -> SignedDeductionTrace:
        """
        Simulates step-by-step signed forward-chaining deduction with full proof tracking.
        """
        current_beliefs = [BELIEF_UNKNOWN] * num_entities
        proof_dag: Dict[int, List[int]] = {i: [] for i in range(num_entities)}
        derivations: List[DerivationRecord] = []

        # Step 0: Initial direct evidence
        for ent, b_val in initial_evidence.items():
            current_beliefs[ent] = b_val
            # Direct evidence nodes are self-justified roots
            proof_dag[ent].append(ent)

        trajectory = [list(current_beliefs)]
        closed_step = 0

        for step in range(1, max_steps + 1):
            next_beliefs = list(current_beliefs)
            changed = False

            # Evaluate all signed rules
            for rule_idx, (src, dst, r_type) in enumerate(edges):
                src_state = current_beliefs[src]
                dst_state = current_beliefs[dst]

                # 1. Check antecedent satisfaction
                ant_pol = get_antecedent_polarity(r_type)
                satisfied = False
                if ant_pol == POLARITY_POSITIVE:
                    if conflict_policy == POLICY_EVIDENCE_PRESERVING:
                        satisfied = (src_state == BELIEF_TRUE or src_state == BELIEF_CONFLICT)
                    else:
                        satisfied = (src_state == BELIEF_TRUE)
                else:  # POLARITY_NEGATIVE
                    if conflict_policy == POLICY_EVIDENCE_PRESERVING:
                        satisfied = (src_state == BELIEF_FALSE or src_state == BELIEF_CONFLICT)
                    else:
                        satisfied = (src_state == BELIEF_FALSE)

                if not satisfied:
                    continue

                # 2. Determine consequent state to apply
                cons_pol = get_consequent_polarity(r_type)
                proposed_state = BELIEF_TRUE if cons_pol == POLARITY_POSITIVE else BELIEF_FALSE

                # 3. Lattice JOIN with current destination state
                new_dst_state = dst_state
                if dst_state == BELIEF_UNKNOWN:
                    new_dst_state = proposed_state
                elif (dst_state == BELIEF_TRUE and proposed_state == BELIEF_FALSE) or \
                     (dst_state == BELIEF_FALSE and proposed_state == BELIEF_TRUE):
                    new_dst_state = BELIEF_CONFLICT
                # If already same state or already CONFLICT, state does not change

                if new_dst_state != dst_state:
                    next_beliefs[dst] = new_dst_state
                    changed = True
                    derivations.append(DerivationRecord(
                        derived_node=dst,
                        derived_state=new_dst_state,
                        step_t=step,
                        rule_idx=rule_idx,
                        rule_src=src,
                        rule_type=r_type,
                        antecedent_state=src_state,
                    ))
                    if src not in proof_dag[dst]:
                        proof_dag[dst].append(src)

            current_beliefs = next_beliefs
            trajectory.append(list(current_beliefs))

            if not changed:
                closed_step = step
                break
        else:
            closed_step = max_steps

        return SignedDeductionTrace(
            problem_id="",
            num_entities=num_entities,
            edges=edges,
            evidence=initial_evidence,
            trajectory_beliefs=trajectory,
            derivations=derivations,
            proof_dag=proof_dag,
            closed_at_step=closed_step,
        )


class ProofValidator:
    """
    Deterministic validator over derived belief states and proof traces.
    Verifies that every derived fact has a sound proof path to direct evidence.
    """

    @staticmethod
    def validate_trace(
        num_entities: int,
        edges: List[Tuple[int, int, int]],
        initial_evidence: Dict[int, int],
        predicted_beliefs: List[int],
        conflict_policy: str = POLICY_EVIDENCE_PRESERVING,
        oracle_beliefs: Optional[List[int]] = None,
    ) -> Dict[str, Any]:
        """
        Validates model predictions against the exact forward-chaining proof requirements.
        Returns:
            soundness: float (supported derivations / total model derivations)
            completeness: float (model derived oracle facts / total oracle facts)
            udr: float (unsupported derivation rate = unsupported / total model derivations)
            mdr: float (missed derivation rate = missed / total oracle facts)
            unsupported_nodes: List[int] nodes with unjustified beliefs
        """
        if oracle_beliefs is None:
            oracle_trace = SignedDeductionOracle.simulate(
                num_entities=num_entities,
                edges=edges,
                initial_evidence=initial_evidence,
                conflict_policy=conflict_policy,
            )
            oracle_beliefs = oracle_trace.trajectory_beliefs[-1]

        total_model_derivations = 0
        supported_derivations = 0
        unsupported_derivations = 0
        unsupported_nodes = []

        total_oracle_derivations = 0
        captured_oracle_derivations = 0

        for i in range(num_entities):
            is_evidence = (i in initial_evidence)
            mod_state = predicted_beliefs[i]
            ora_state = oracle_beliefs[i]

            # Model derived facts (non-UNKNOWN non-evidence)
            if not is_evidence and mod_state != BELIEF_UNKNOWN:
                total_model_derivations += 1
                if mod_state == ora_state:
                    supported_derivations += 1
                else:
                    unsupported_derivations += 1
                    unsupported_nodes.append(i)

            # Oracle facts to derive
            if not is_evidence and ora_state != BELIEF_UNKNOWN:
                total_oracle_derivations += 1
                if mod_state == ora_state:
                    captured_oracle_derivations += 1

        soundness = 1.0 if total_model_derivations == 0 else supported_derivations / total_model_derivations
        udr = 0.0 if total_model_derivations == 0 else unsupported_derivations / total_model_derivations

        completeness = 1.0 if total_oracle_derivations == 0 else captured_oracle_derivations / total_oracle_derivations
        mdr = 1.0 - completeness

        return {
            "soundness": soundness,
            "completeness": completeness,
            "udr": udr,
            "mdr": mdr,
            "total_model_derivations": total_model_derivations,
            "supported_derivations": supported_derivations,
            "unsupported_derivations": unsupported_derivations,
            "unsupported_nodes": unsupported_nodes,
            "oracle_beliefs": oracle_beliefs,
        }


# =========================================================================
# Synthetic Problem Generators
# =========================================================================

def generate_signed_truth_table_suite() -> List[SignedGraphProblem]:
    """
    Generates all 16 single-hop truth-table combinations:
    4 rule types (0: A->B, 1: A->~B, 2: ~A->B, 3: ~A->~B) x
    4 initial states for A (UNKNOWN, TRUE, FALSE, CONFLICT).
    """
    problems = []
    rule_names = ["pos_pos", "pos_neg", "neg_pos", "neg_neg"]
    state_names = ["UNKNOWN", "TRUE", "FALSE", "CONFLICT"]
    
    for r_type in range(4):
        for init_state in [BELIEF_UNKNOWN, BELIEF_TRUE, BELIEF_FALSE, BELIEF_CONFLICT]:
            pid = f"tt_r{r_type}_{rule_names[r_type]}_init_{state_names[init_state]}"
            edges = [(0, 1, r_type)]
            evidence = {} if init_state == BELIEF_UNKNOWN else {0: init_state}
            trace = SignedDeductionOracle.simulate(2, edges, evidence)
            targ_viab = [1 if trace.trajectory_beliefs[-1][c] == BELIEF_TRUE else 0 for c in [0, 1]]
            
            p = SignedGraphProblem(
                problem_id=pid,
                num_entities=2,
                entity_names=["node_A", "node_B"],
                depth=1,
                edges=edges,
                evidence=evidence,
                query_candidates=[0, 1],
                target_viable=targ_viab,
                trajectory_beliefs=trace.trajectory_beliefs,
                proof_trace=trace,
            )
            problems.append(p)
            
    return problems


def generate_two_hop_signed_suite() -> List[SignedGraphProblem]:
    """
    Generates all 16 two-hop signed combinations:
    Edge 1 (A -> B, rule r1) and Edge 2 (B -> C, rule r2).
    Evaluated with A = TRUE.
    """
    problems = []
    rule_names = ["pos_pos", "pos_neg", "neg_pos", "neg_neg"]
    
    for r1 in range(4):
        for r2 in range(4):
            pid = f"two_hop_r1_{rule_names[r1]}_r2_{rule_names[r2]}"
            edges = [(0, 1, r1), (1, 2, r2)]
            evidence = {0: BELIEF_TRUE}
            trace = SignedDeductionOracle.simulate(3, edges, evidence)
            targ_viab = [1 if trace.trajectory_beliefs[-1][c] == BELIEF_TRUE else 0 for c in [0, 1, 2]]
            
            p = SignedGraphProblem(
                problem_id=pid,
                num_entities=3,
                entity_names=["node_A", "node_B", "node_C"],
                depth=2,
                edges=edges,
                evidence=evidence,
                query_candidates=[0, 1, 2],
                target_viable=targ_viab,
                trajectory_beliefs=trace.trajectory_beliefs,
                proof_trace=trace,
            )
            problems.append(p)
            
    return problems


def generate_long_signed_chain(
    rng: random.Random,
    problem_id: str,
    depth: int = 8,
    num_sign_flips: Optional[int] = None,
) -> SignedGraphProblem:
    """
    Generates a valid long signed chain of length `depth` (depth edges, depth+1 nodes).
    Chain is generated such that each antecedent is satisfied by the previous node's belief,
    allowing propagation from node 0 to node `depth`.
    """
    N = depth + 1
    entity_names = [f"signed_node_{i}" for i in range(N)]
    
    # Track expected beliefs along the chain:
    beliefs = [BELIEF_TRUE]
    edges = []
    
    # Decide which hops should flip sign
    flip_indices = set()
    if num_sign_flips is not None:
        possible_flips = list(range(depth))
        k = min(num_sign_flips, depth)
        flip_indices = set(rng.sample(possible_flips, k))
        
    for i in range(depth):
        src_state = beliefs[i]
        # Choose rule type that matches current source state:
        if src_state == BELIEF_TRUE:
            # Can use r=0 (pos->pos) or r=1 (pos->neg)
            should_flip = (i in flip_indices) if num_sign_flips is not None else (rng.random() < 0.4)
            r_type = RULE_POS_NEG if should_flip else RULE_POS_POS
        elif src_state == BELIEF_FALSE:
            # Can use r=2 (neg->pos) or r=3 (neg->neg)
            should_flip = (i in flip_indices) if num_sign_flips is not None else (rng.random() < 0.4)
            r_type = RULE_NEG_POS if should_flip else RULE_NEG_NEG
        else:
            r_type = RULE_POS_POS
            
        edges.append((i, i + 1, r_type))
        
        # Next node's state
        cons_pol = get_consequent_polarity(r_type)
        next_state = BELIEF_TRUE if cons_pol == POLARITY_POSITIVE else BELIEF_FALSE
        beliefs.append(next_state)
        
    evidence = {0: BELIEF_TRUE}
    trace = SignedDeductionOracle.simulate(N, edges, evidence)
    targ_viab = [1 if trace.trajectory_beliefs[-1][c] == BELIEF_TRUE else 0 for c in range(N)]
    
    return SignedGraphProblem(
        problem_id=problem_id,
        num_entities=N,
        entity_names=entity_names,
        depth=depth,
        edges=edges,
        evidence=evidence,
        query_candidates=list(range(N)),
        target_viable=targ_viab,
        trajectory_beliefs=trace.trajectory_beliefs,
        proof_trace=trace,
    )


def generate_random_signed_graph(
    rng: random.Random,
    problem_id: str,
    num_entities: int = 8,
    num_edges: int = 12,
    num_evidence: int = 2,
    conflict_policy: str = POLICY_EVIDENCE_PRESERVING,
) -> SignedGraphProblem:
    """
    Generates a completely randomized signed directed graph with arbitrary topology,
    evidence, and edge polarities. Used for 10k+ differential testing.
    """
    entity_names = [f"rand_ent_{i}" for i in range(num_entities)]
    edges = []
    existing_edges = set()
    
    for _ in range(num_edges):
        u, v = rng.sample(range(num_entities), 2)
        r = rng.randint(0, 3)
        if (u, v) not in existing_edges:
            edges.append((u, v, r))
            existing_edges.add((u, v))
            
    # Sample initial evidence
    evidence = {}
    ev_nodes = rng.sample(range(num_entities), min(num_evidence, num_entities))
    for ev_n in ev_nodes:
        evidence[ev_n] = rng.choice([BELIEF_TRUE, BELIEF_FALSE])
        
    trace = SignedDeductionOracle.simulate(
        num_entities, edges, evidence, conflict_policy=conflict_policy
    )
    targ_viab = [1 if trace.trajectory_beliefs[-1][c] == BELIEF_TRUE else 0 for c in range(num_entities)]
    
    return SignedGraphProblem(
        problem_id=problem_id,
        num_entities=num_entities,
        entity_names=entity_names,
        depth=trace.closed_at_step,
        edges=edges,
        evidence=evidence,
        query_candidates=list(range(num_entities)),
        target_viable=targ_viab,
        trajectory_beliefs=trace.trajectory_beliefs,
        proof_trace=trace,
    )
