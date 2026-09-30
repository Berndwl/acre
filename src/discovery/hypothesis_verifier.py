"""
Hypothesis Verifier & Value of Information (VOI) Engine for CR-LDT V7.

Enforces the core principle:
    Confidence is NOT proof.
    Hypotheses must pass logical consistency, counterexample search,
    and empirical validation before authorization.
"""

from __future__ import annotations
from typing import Dict, List, Tuple, Any, Optional, Set

from src.discovery.types import (
    HypothesisRecord,
    HypothesisType,
    EpistemicStatus,
    VerificationMode,
)
from src.models.incremental_belnap_reasoner import (
    IncrementalBelnapReasoner,
    SymbolicRule,
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
)


class HypothesisVerifier:
    """
    Validates candidate neural hypotheses against known facts and historical traces.
    Computes Value of Information (VOI) to guide active confirmation.
    """

    def __init__(self, min_empirical_support: int = 2, max_tolerated_counterexamples: int = 0):
        self.min_empirical_support = min_empirical_support
        self.max_tolerated_counterexamples = max_tolerated_counterexamples
        # Historical world traces: list of world state dicts {entity: state_code}
        self.historical_worlds: List[Dict[str, int]] = []

    def register_historical_world(self, world_state: Dict[str, int]):
        """Records a verified historical world trace for empirical validation."""
        self.historical_worlds.append(dict(world_state))

    def verify_hypothesis(
        self,
        hypothesis: HypothesisRecord,
        current_evidence: Dict[str, int],
        current_beliefs: Optional[Dict[str, int]] = None,
    ) -> HypothesisRecord:
        """
        Executes multi-stage verification on a candidate hypothesis:
        1. Logical consistency check against current active evidence.
        2. Counterexample search across historical worlds.
        3. Empirical support ratio calculation.
        """
        beliefs = current_beliefs or current_evidence

        # 1. Logical Consistency Check
        # For a causal rule A -> B: if A is TRUE and B is FALSE in current evidence, direct contradiction!
        sub_st = beliefs.get(hypothesis.subject, BELIEF_UNKNOWN)
        tgt_st = beliefs.get(hypothesis.target, BELIEF_UNKNOWN)

        if hypothesis.hypothesis_type in (HypothesisType.CAUSAL_RELATION, HypothesisType.RELATION):
            expected_tgt = BELIEF_TRUE if hypothesis.polarity else BELIEF_FALSE
            contradicting_tgt = BELIEF_FALSE if hypothesis.polarity else BELIEF_TRUE

            if sub_st == BELIEF_TRUE and tgt_st == contradicting_tgt:
                hypothesis.status = EpistemicStatus.CONTRADICTED
                hypothesis.verification_mode = VerificationMode.LOGICAL
                hypothesis.verification_notes = (
                    f"Direct contradiction with active facts: {hypothesis.subject}=TRUE but "
                    f"{hypothesis.target}={contradicting_tgt}."
                )
                return hypothesis

        # 2. Historical Counterexample Search
        support_count = 0
        counterexample_count = 0

        for w in self.historical_worlds:
            w_sub = w.get(hypothesis.subject, BELIEF_UNKNOWN)
            w_tgt = w.get(hypothesis.target, BELIEF_UNKNOWN)

            if w_sub == BELIEF_TRUE:
                if hypothesis.polarity:
                    if w_tgt == BELIEF_TRUE:
                        support_count += 1
                    elif w_tgt == BELIEF_FALSE:
                        counterexample_count += 1
                else:
                    if w_tgt == BELIEF_FALSE:
                        support_count += 1
                    elif w_tgt == BELIEF_TRUE:
                        counterexample_count += 1

        total_obs = support_count + counterexample_count
        support_ratio = (support_count / total_obs) if total_obs > 0 else 0.0

        hypothesis.confidences.support_count = support_count
        hypothesis.confidences.counterexample_count = counterexample_count
        hypothesis.confidences.empirical_support = support_ratio

        # 3. Decision Rules
        if counterexample_count > self.max_tolerated_counterexamples:
            hypothesis.status = EpistemicStatus.REJECTED
            hypothesis.verification_mode = VerificationMode.COUNTEREXAMPLE
            hypothesis.verification_notes = (
                f"Falsified by {counterexample_count} historical counterexample(s) (support ratio: {support_ratio:.2f})."
            )
        elif support_count >= self.min_empirical_support and counterexample_count == 0:
            hypothesis.status = EpistemicStatus.VERIFIED
            hypothesis.verification_mode = VerificationMode.HISTORICAL
            hypothesis.verification_notes = (
                f"Empirically validated across {support_count} consistent historical worlds with 0 counterexamples."
            )
        elif support_count > 0 and counterexample_count == 0:
            hypothesis.status = EpistemicStatus.SUPPORTED
            hypothesis.verification_mode = VerificationMode.HISTORICAL
            hypothesis.verification_notes = (
                f"Supported by {support_count} world(s), but requires further confirmation."
            )
        else:
            hypothesis.status = EpistemicStatus.UNRESOLVED
            hypothesis.verification_mode = VerificationMode.LOGICAL
            hypothesis.verification_notes = "Insufficient historical observations; requires active question or external evidence."

        return hypothesis

    def compute_value_of_information(
        self,
        hypothesis: HypothesisRecord,
        explicit_rules: List[SymbolicRule],
        evidence: Dict[str, int],
    ) -> float:
        """
        Calculates Value of Information (VOI):
        How many currently UNKNOWN beliefs would be deductively resolved if this hypothesis is accepted?
        """
        reasoner_base = IncrementalBelnapReasoner()
        for r in explicit_rules:
            reasoner_base.add_rule(r)
        for ent, st in evidence.items():
            reasoner_base.assert_evidence(ent, st)
        res_base = reasoner_base.forward_chain()

        base_resolved = sum(1 for v in res_base["beliefs_raw"].values() if v != BELIEF_UNKNOWN)

        # Run with hypothesis converted into a temporary candidate rule
        reasoner_hyp = IncrementalBelnapReasoner()
        for r in explicit_rules:
            reasoner_hyp.add_rule(r)

        # Add hypothesis as rule
        conseq_pol = BELIEF_TRUE if hypothesis.polarity else BELIEF_FALSE
        hyp_rule = SymbolicRule(
            id=f"hyp_{hypothesis.id}",
            antecedents=[(hypothesis.subject, BELIEF_TRUE)],
            consequent_entity=hypothesis.target,
            consequent_polarity=conseq_pol,
            name=f"[HYP] {hypothesis.subject} -> {hypothesis.target}"
        )
        reasoner_hyp.add_rule(hyp_rule)
        for ent, st in evidence.items():
            reasoner_hyp.assert_evidence(ent, st)
        res_hyp = reasoner_hyp.forward_chain()

        hyp_resolved = sum(1 for v in res_hyp["beliefs_raw"].values() if v != BELIEF_UNKNOWN)

        voi = float(max(0, hyp_resolved - base_resolved))
        hypothesis.value_of_information = voi
        return voi

    def rank_hypotheses_by_voi(
        self,
        hypotheses: List[HypothesisRecord],
        explicit_rules: List[SymbolicRule],
        evidence: Dict[str, int],
    ) -> List[HypothesisRecord]:
        """Ranks unresolved hypotheses by Value of Information descending for active question selection."""
        for h in hypotheses:
            self.compute_value_of_information(h, explicit_rules, evidence)

        return sorted(hypotheses, key=lambda h: (h.value_of_information, h.confidences.relation_confidence), reverse=True)
