"""
Multi-Antecedent Conjunction Module for CR-LDT V5 World Model.

Implements principled Belnap 4-valued lattice conjunctions:
    (A AND B AND C) -> D
Decomposed into explicit intermediate conjunction nodes:
    C_1 = A AND B
    C_2 = C_1 AND C
    C_2 -> D

Preserves explicit 4-valued semantics:
    TRUE AND TRUE = TRUE
    FALSE AND *   = FALSE (short-circuit rejection)
    UNKNOWN AND TRUE = UNKNOWN
    CONFLICT AND *   = CONFLICT
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import List, Dict, Any, Tuple, Optional
from src.world.types import BeliefState, WorldRuleRecord, AntecedentLiteral


@dataclass
class ConjunctionOperand:
    entity: str
    required_state: BeliefState = BeliefState.TRUE


@dataclass
class ConjunctionNode:
    id: str
    left: ConjunctionOperand
    right: ConjunctionOperand
    target_name: str
    is_rule_head: bool = False
    head_consequent_entity: Optional[str] = None
    head_consequent_state: BeliefState = BeliefState.TRUE


def belnap_conjunction(b1: BeliefState, b2: BeliefState) -> BeliefState:
    """
    Computes 4-valued Belnap lattice meet (AND).
    """
    # 1. Contradiction takes precedence for epistemic safety
    if b1 == BeliefState.CONFLICT or b2 == BeliefState.CONFLICT:
        return BeliefState.CONFLICT

    # 2. Definite falsehood short-circuits
    if b1 == BeliefState.FALSE or b2 == BeliefState.FALSE:
        return BeliefState.FALSE

    # 3. Both strictly TRUE -> TRUE
    if b1 == BeliefState.TRUE and b2 == BeliefState.TRUE:
        return BeliefState.TRUE

    # 4. Incomplete information remains UNKNOWN
    return BeliefState.UNKNOWN


def evaluate_literal(entity_state: BeliefState, required_state: BeliefState) -> BeliefState:
    """
    Evaluates whether an entity's current belief satisfies the required antecedent state.
    """
    if entity_state == BeliefState.UNKNOWN:
        return BeliefState.UNKNOWN
    if entity_state == BeliefState.CONFLICT:
        return BeliefState.CONFLICT

    if required_state == BeliefState.TRUE:
        return entity_state
    elif required_state == BeliefState.FALSE:
        # Negated condition: satisfies if entity is FALSE
        if entity_state == BeliefState.FALSE:
            return BeliefState.TRUE
        elif entity_state == BeliefState.TRUE:
            return BeliefState.FALSE
        return entity_state
    return BeliefState.UNKNOWN


def evaluate_conjunction_node(
    node: ConjunctionNode,
    world_beliefs: Dict[str, BeliefState]
) -> BeliefState:
    """
    Evaluates a single conjunction node against current world beliefs.
    """
    left_state = world_beliefs.get(node.left.entity, BeliefState.UNKNOWN)
    left_val = evaluate_literal(left_state, node.left.required_state)

    right_state = world_beliefs.get(node.right.entity, BeliefState.UNKNOWN)
    right_val = evaluate_literal(right_state, node.right.required_state)

    return belnap_conjunction(left_val, right_val)


def decompose_rule(rule: WorldRuleRecord) -> Tuple[List[ConjunctionNode], Optional[Tuple[str, str, int]]]:
    """
    Decomposes a multi-antecedent rule into a chain of binary conjunction nodes.
    Returns:
        (conjunction_nodes, final_edge_tuple: (src, target, rule_type))
    """
    antecedents = rule.antecedents
    if not antecedents:
        return [], None

    if len(antecedents) == 1:
        # Single antecedent: direct edge in CR-LDT
        ant = antecedents[0]
        # Rule types:
        # 0: POS -> POS (A -> B)
        # 1: POS -> NEG (A -> NOT B)
        # 2: NEG -> POS (NOT A -> B)
        # 3: NEG -> NEG (NOT A -> NOT B)
        if ant.required_state == BeliefState.TRUE and rule.consequent_state == BeliefState.TRUE:
            rtype = 0
        elif ant.required_state == BeliefState.TRUE and rule.consequent_state == BeliefState.FALSE:
            rtype = 1
        elif ant.required_state == BeliefState.FALSE and rule.consequent_state == BeliefState.TRUE:
            rtype = 2
        else:
            rtype = 3
        return [], (ant.entity, rule.consequent_entity, rtype)

    nodes: List[ConjunctionNode] = []
    # First pair
    prev_node_name = f"_conj_{rule.id}_0"
    node_0 = ConjunctionNode(
        id=prev_node_name,
        left=ConjunctionOperand(antecedents[0].entity, antecedents[0].required_state),
        right=ConjunctionOperand(antecedents[1].entity, antecedents[1].required_state),
        target_name=prev_node_name,
    )
    nodes.append(node_0)

    # Chain remaining antecedents
    for i in range(2, len(antecedents)):
        curr_node_name = f"_conj_{rule.id}_{i-1}"
        node_i = ConjunctionNode(
            id=curr_node_name,
            left=ConjunctionOperand(prev_node_name, BeliefState.TRUE),
            right=ConjunctionOperand(antecedents[i].entity, antecedents[i].required_state),
            target_name=curr_node_name,
        )
        nodes.append(node_i)
        prev_node_name = curr_node_name

    # Final edge from highest conjunction node to consequent
    # Since conjunction node is TRUE when conditions are met:
    rtype = 0 if rule.consequent_state == BeliefState.TRUE else 1
    final_edge = (prev_node_name, rule.consequent_entity, rtype)
    return nodes, final_edge
