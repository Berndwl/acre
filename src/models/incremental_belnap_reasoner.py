"""
IncrementalBelnapReasoner: Strong Classical Symbolic Reasoner Baseline for CR-LDT V6.

Implements full 4-valued Belnap epistemic logic (UNKNOWN, TRUE, FALSE, CONFLICT)
with incremental event processing, multi-antecedent conjunctions, conflict tracking,
temporal retraction, backward proof DAG generation, and priority-guided traversal.
"""

from __future__ import annotations
from typing import Dict, List, Set, Tuple, Optional, Any
from dataclasses import dataclass, field
import heapq
import time


# Epistemic States
BELIEF_UNKNOWN = 0
BELIEF_TRUE = 1
BELIEF_FALSE = 2
BELIEF_CONFLICT = 3

STATE_NAMES = {
    BELIEF_UNKNOWN: "UNKNOWN",
    BELIEF_TRUE: "TRUE",
    BELIEF_FALSE: "FALSE",
    BELIEF_CONFLICT: "CONFLICT",
}
STATE_FROM_NAME = {v: k for k, v in STATE_NAMES.items()}

# Signed Rule Types
# 0: A -> B
# 1: A -> NOT B
# 2: NOT A -> B
# 3: NOT A -> NOT B
RULE_POS_POS = 0
RULE_POS_NEG = 1
RULE_NEG_POS = 2
RULE_NEG_NEG = 3


def belnap_join(b_prev: int, delta_b: int) -> int:
    """
    Computes information lattice join: b_new = b_prev (join) delta_b.
    Lattice order: UNKNOWN < {TRUE, FALSE} < CONFLICT.
    """
    if b_prev == delta_b or delta_b == BELIEF_UNKNOWN:
        return b_prev
    if b_prev == BELIEF_UNKNOWN:
        return delta_b
    if b_prev == BELIEF_CONFLICT or delta_b == BELIEF_CONFLICT:
        return BELIEF_CONFLICT
    # One is TRUE, one is FALSE -> CONFLICT
    return BELIEF_CONFLICT


def belnap_meet(b1: int, b2: int) -> int:
    """
    Computes truth lattice meet (AND): b_out = b1 (meet) b2.
    """
    if b1 == BELIEF_CONFLICT or b2 == BELIEF_CONFLICT:
        return BELIEF_CONFLICT
    if b1 == BELIEF_FALSE or b2 == BELIEF_FALSE:
        return BELIEF_FALSE
    if b1 == BELIEF_TRUE and b2 == BELIEF_TRUE:
        return BELIEF_TRUE
    return BELIEF_UNKNOWN


@dataclass
class SymbolicRule:
    id: str
    antecedents: List[Tuple[str, int]]  # [(entity, required_polarity: BELIEF_TRUE or BELIEF_FALSE)]
    consequent_entity: str
    consequent_polarity: int             # BELIEF_TRUE or BELIEF_FALSE
    name: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ProofNode:
    entity: str
    state: int
    is_evidence: bool
    rule_id: Optional[str] = None
    antecedents: List[str] = field(default_factory=list)
    explanation: str = ""


class IncrementalBelnapReasoner:
    """
    Strong, highly-optimized classical 4-valued symbolic reasoner.
    Serves as System A in the CR-LDT V6 learning value study.
    """

    def __init__(self):
        self.beliefs: Dict[str, int] = {}
        self.evidence: Dict[str, int] = {}
        self.rules: Dict[str, SymbolicRule] = {}
        self.antecedent_to_rules: Dict[str, List[str]] = {}
        self.proofs: Dict[str, ProofNode] = {}
        self.rules_evaluated_count: int = 0
        self.nodes_visited_count: int = 0

    def reset(self):
        """Clears working memory."""
        self.beliefs.clear()
        self.evidence.clear()
        self.rules.clear()
        self.antecedent_to_rules.clear()
        self.proofs.clear()
        self.rules_evaluated_count = 0
        self.nodes_visited_count = 0

    def add_rule(self, rule: SymbolicRule):
        """Indexes a rule and its antecedent dependencies."""
        self.rules[rule.id] = rule
        for ant_ent, _ in rule.antecedents:
            self.antecedent_to_rules.setdefault(ant_ent, []).append(rule.id)
            if ant_ent not in self.beliefs:
                self.beliefs[ant_ent] = BELIEF_UNKNOWN
        if rule.consequent_entity not in self.beliefs:
            self.beliefs[rule.consequent_entity] = BELIEF_UNKNOWN

    def assert_evidence(self, entity: str, state: int, retract_previous: bool = False):
        """
        Asserts direct observation into working memory.
        If retract_previous=True: supersedes previous evidence for this entity.
        If retract_previous=False: joins with existing evidence (contradiction -> CONFLICT).
        """
        if retract_previous or entity not in self.evidence:
            self.evidence[entity] = state
        else:
            self.evidence[entity] = belnap_join(self.evidence[entity], state)

        self.proofs[entity] = ProofNode(
            entity=entity,
            state=self.evidence[entity],
            is_evidence=True,
            explanation=f"Direct observation: {STATE_NAMES[self.evidence[entity]]}"
        )

    def forward_chain(
        self,
        max_iterations: int = 64,
        prioritization_scores: Optional[Dict[str, float]] = None,
    ) -> Dict[str, Any]:
        """
        Executes forward chaining to fixed point.
        Supports standard queue evaluation or priority-guided traversal if prioritization_scores is given.
        """
        start_time = time.perf_counter()
        self.rules_evaluated_count = 0
        self.nodes_visited_count = 0

        # Initialize beliefs with direct evidence
        for ent in list(self.beliefs.keys()):
            ev = self.evidence.get(ent, BELIEF_UNKNOWN)
            self.beliefs[ent] = ev

        for ent, ev in self.evidence.items():
            self.beliefs[ent] = ev

        # Work queue: entities whose state recently changed
        # If prioritization_scores is given, use max-heap (-score)
        use_priority = prioritization_scores is not None

        if use_priority:
            queue = []
            for ent, st in self.beliefs.items():
                if st != BELIEF_UNKNOWN:
                    score = prioritization_scores.get(ent, 0.0)
                    heapq.heappush(queue, (-score, ent))
            in_queue = set(ent for _, ent in queue)
        else:
            queue = [ent for ent, st in self.beliefs.items() if st != BELIEF_UNKNOWN]
            in_queue = set(queue)

        iteration = 0
        fixed_point = False

        while queue and iteration < max_iterations:
            iteration += 1
            if use_priority:
                _, current_ent = heapq.heappop(queue)
            else:
                current_ent = queue.pop(0)

            in_queue.discard(current_ent)
            self.nodes_visited_count += 1

            # Find all rules that depend on current_ent
            dep_rule_ids = self.antecedent_to_rules.get(current_ent, [])
            for r_id in dep_rule_ids:
                rule = self.rules[r_id]
                self.rules_evaluated_count += 1

                # Check if all antecedents match their required polarity
                all_satisfied = True
                has_unknown = False
                has_conflict = False

                for ant_ent, req_pol in rule.antecedents:
                    cur_st = self.beliefs.get(ant_ent, BELIEF_UNKNOWN)
                    if cur_st == BELIEF_CONFLICT:
                        has_conflict = True
                    elif cur_st == BELIEF_UNKNOWN:
                        has_unknown = True
                    elif cur_st != req_pol:
                        all_satisfied = False

                conseq_ent = rule.consequent_entity
                prev_st = self.beliefs.get(conseq_ent, BELIEF_UNKNOWN)

                if has_conflict:
                    new_st = belnap_join(prev_st, BELIEF_CONFLICT)
                elif all_satisfied and not has_unknown:
                    new_st = belnap_join(prev_st, rule.consequent_polarity)
                else:
                    new_st = prev_st

                if new_st != prev_st:
                    self.beliefs[conseq_ent] = new_st
                    # Record proof
                    ant_repr = [f"{a}={STATE_NAMES.get(self.beliefs.get(a, 0))}" for a, _ in rule.antecedents]
                    self.proofs[conseq_ent] = ProofNode(
                        entity=conseq_ent,
                        state=new_st,
                        is_evidence=False,
                        rule_id=rule.id,
                        antecedents=[a for a, _ in rule.antecedents],
                        explanation=f"Derived via {rule.name or rule.id} from [{', '.join(ant_repr)}]"
                    )
                    if conseq_ent not in in_queue:
                        if use_priority:
                            sc = prioritization_scores.get(conseq_ent, 0.0)
                            heapq.heappush(queue, (-sc, conseq_ent))
                        else:
                            queue.append(conseq_ent)
                        in_queue.add(conseq_ent)

        if not queue:
            fixed_point = True

        elapsed_ms = (time.perf_counter() - start_time) * 1000.0

        return {
            "beliefs": {k: STATE_NAMES[v] for k, v in self.beliefs.items()},
            "beliefs_raw": dict(self.beliefs),
            "iterations": iteration,
            "fixed_point": fixed_point,
            "latency_ms": elapsed_ms,
            "rules_evaluated": self.rules_evaluated_count,
            "nodes_visited": self.nodes_visited_count,
            "proofs": self.proofs,
        }
