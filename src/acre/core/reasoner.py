"""
ACRE Core: Incremental Belnap Epistemic Reasoner Wrapper.
Provides sound 4-valued lattice reasoning (UNKNOWN, TRUE, FALSE, CONFLICT),
rule forward-chaining, retraction, and conflict detection.
"""

from __future__ import annotations
from typing import Dict, List, Any, Optional, Set, Tuple

from src.models.incremental_belnap_reasoner import (
    IncrementalBelnapReasoner,
    SymbolicRule,
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
)
from src.acre.core.types import Belief, ProvenanceRecord
from src.acre.core.statuses import ProvenanceType


class EpistemicReasoner:
    """
    Manages 4-valued Belnap belief states and logical rule forward-chaining.
    Guarantees 0% unsupported deduction rate: conclusions are derived strictly
    when explicit antecedents hold in the working lattice.
    """

    def __init__(self):
        self._reasoner = IncrementalBelnapReasoner()
        self.beliefs: Dict[str, Belief] = {}
        self.rules: List[SymbolicRule] = []

    def reset(self):
        """Resets the reasoner state."""
        self._reasoner = IncrementalBelnapReasoner()
        self.beliefs.clear()
        self.rules.clear()

    def add_rule(self, rule: SymbolicRule):
        """Registers a verified symbolic or causal rule."""
        if not any(r.id == rule.id for r in self.rules):
            self.rules.append(rule)
            self._reasoner.add_rule(rule)

    def remove_rule(self, rule_id: str):
        """Retracts a falsified rule and re-computes closure."""
        self.rules = [r for r in self.rules if r.id != rule_id]
        # Re-initialize reasoner and re-assert remaining rules and active evidence
        evidence = dict(self._reasoner.evidence)
        self._reasoner = IncrementalBelnapReasoner()
        for r in self.rules:
            self._reasoner.add_rule(r)
        for var, st in evidence.items():
            self._reasoner.assert_evidence(var, st)

    def assert_evidence(self, entity: str, state: str, provenance: Optional[ProvenanceRecord] = None):
        """
        Asserts direct observation into the lattice.
        If conflicting evidence is asserted for the same entity, merges to CONFLICT.
        """
        int_state = BELIEF_UNKNOWN
        if state in ("TRUE", 1, True):
            int_state = BELIEF_TRUE
        elif state in ("FALSE", 0, False):
            int_state = BELIEF_FALSE
        elif state in ("CONFLICT", "TOP"):
            int_state = BELIEF_CONFLICT

        self._reasoner.assert_evidence(entity, int_state)

        # Update Belief object
        if entity not in self.beliefs:
            self.beliefs[entity] = Belief(entity=entity)

        b = self.beliefs[entity]
        if provenance:
            b.provenance.append(provenance)

    def forward_chain(self, all_known_entities: Optional[List[str]] = None) -> Dict[str, Belief]:
        """
        Runs linear-time Belnap forward chaining to fixed point.
        Updates self.beliefs and returns the belief mapping.
        """
        closure_res = self._reasoner.forward_chain()
        raw_beliefs = closure_res.get("beliefs_raw", {})
        proofs = closure_res.get("proofs", {})

        # Ensure all known entities exist
        entities = set(raw_beliefs.keys())
        if all_known_entities:
            entities.update(all_known_entities)

        for ent in entities:
            if ent not in self.beliefs:
                self.beliefs[ent] = Belief(entity=ent)
            
            val = raw_beliefs.get(ent, BELIEF_UNKNOWN)
            str_state = "UNKNOWN"
            if val == BELIEF_TRUE:
                str_state = "TRUE"
            elif val == BELIEF_FALSE:
                str_state = "FALSE"
            elif val == BELIEF_CONFLICT:
                str_state = "CONFLICT"

            self.beliefs[ent].state = str_state

            # Provenance from proof
            if ent in proofs:
                pn = proofs[ent]
                r_id = getattr(pn, "rule_id", None)
                self.beliefs[ent].inferred_by_rules = [r_id] if r_id else []

        return self.beliefs

    def get_belief(self, entity: str) -> str:
        """Returns the current Belnap state string for an entity."""
        return self.beliefs.get(entity, Belief(entity=entity)).state
