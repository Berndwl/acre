"""
ACRE Core: Section 49 Structured Explainability Protocol.
Generates authoritative, machine-backed 8-part epistemic narratives:
1. WHAT I OBSERVED
2. WHAT I CURRENTLY KNOW
3. WHAT I SUSPECT
4. WHY I SUSPECT IT
5. WHAT I CANNOT YET DETERMINE
6. WHAT TEST / ACTION WOULD BE MOST USEFUL NEXT
7. WHY THAT ACTION HAS HIGH INFORMATION VALUE
8. WHAT CHANGED AFTER THE ACTION
"""

from __future__ import annotations
from typing import Dict, List, Any, Optional
from dataclasses import dataclass

from src.acre.core.types import Observation, Hypothesis, Belief, Action


@dataclass
class StructuredExplanation:
    what_i_observed: str
    what_i_currently_know: str
    what_i_suspect: str
    why_i_suspect_it: str
    what_i_cannot_yet_determine: str
    what_test_would_be_most_useful_next: str
    why_that_test_has_high_information_value: str
    what_changed_after_the_test: str

    def to_dict(self) -> Dict[str, str]:
        return {
            "what_i_observed": self.what_i_observed,
            "what_i_currently_know": self.what_i_currently_know,
            "what_i_suspect": self.what_i_suspect,
            "why_i_suspect_it": self.why_i_suspect_it,
            "what_i_cannot_yet_determine": self.what_i_cannot_yet_determine,
            "what_test_would_be_most_useful_next": self.what_test_would_be_most_useful_next,
            "why_that_test_has_high_information_value": self.why_that_test_has_high_information_value,
            "what_changed_after_the_test": self.what_changed_after_the_test,
        }

    def to_markdown(self) -> str:
        return f"""### Epistemic Cycle Summary
1. **WHAT I OBSERVED:** {self.what_i_observed}
2. **WHAT I CURRENTLY KNOW:** {self.what_i_currently_know}
3. **WHAT I SUSPECT:** {self.what_i_suspect}
4. **WHY I SUSPECT IT:** {self.why_i_suspect_it}
5. **WHAT I CANNOT YET DETERMINE:** {self.what_i_cannot_yet_determine}
6. **WHAT TEST / ACTION WOULD BE MOST USEFUL NEXT:** {self.what_test_would_be_most_useful_next}
7. **WHY THAT ACTION HAS HIGH INFORMATION VALUE:** {self.why_that_test_has_high_information_value}
8. **WHAT CHANGED AFTER THE ACTION:** {self.what_changed_after_the_test}"""


class EpistemicExplainer:
    """Constructs structured explanations from active session state."""

    @staticmethod
    def generate(
        recent_observations: List[Observation],
        beliefs: Dict[str, Belief],
        hypotheses: List[Hypothesis],
        recommended_action: Optional[Action],
        previous_action_result: Optional[str] = None,
        conflicts: Optional[List[str]] = None,
    ) -> StructuredExplanation:
        # 1. WHAT I OBSERVED
        if recent_observations:
            obs_str = ", ".join(f"{o.variable} = {o.value}" for o in recent_observations[-3:])
            what_obs = f"Recent readings: {obs_str}."
        else:
            what_obs = "No recent sensor observations; initial state inspection."

        # 2. WHAT I CURRENTLY KNOW
        true_beliefs = [b.entity for b in beliefs.values() if b.state == "TRUE"]
        false_beliefs = [b.entity for b in beliefs.values() if b.state == "FALSE"]
        conflict_beliefs = [b.entity for b in beliefs.values() if b.state == "CONFLICT"]

        know_parts = []
        if true_beliefs:
            know_parts.append(f"Confirmed active: {', '.join(true_beliefs[:4])}")
        if false_beliefs:
            know_parts.append(f"Confirmed inactive: {', '.join(false_beliefs[:4])}")
        if conflict_beliefs:
            know_parts.append(f"CONTRADICTION DETECTED on: {', '.join(conflict_beliefs)}")
        what_know = "; ".join(know_parts) if know_parts else "All environment variables remain UNKNOWN."

        # 3. WHAT I SUSPECT
        active_hyps = [h for h in hypotheses if h.status.value in ("HYPOTHESIZED", "TESTING")]
        if active_hyps:
            suspect_str = ", ".join(f"{h.id}: {h.description}" for h in active_hyps[:3])
            what_suspect = f"Candidate hypotheses in ledger: {suspect_str}."
        else:
            what_suspect = "No unverified candidate hypotheses pending."

        # 4. WHY I SUSPECT IT
        if active_hyps:
            top_h = active_hyps[0]
            why_suspect = f"Based on {top_h.proposal_priority.value} priority proposal; empirical support = {top_h.empirical_support} matches, {top_h.empirical_counterexamples} counterexamples. {top_h.rationale}"
        else:
            why_suspect = "Working model currently accounts for all observed evidence."

        # 5. WHAT I CANNOT YET DETERMINE
        unknown_entities = [b.entity for b in beliefs.values() if b.state == "UNKNOWN"]
        if conflict_beliefs:
            what_cannot = f"Cannot resolve contradiction on {', '.join(conflict_beliefs)} without sensory verification."
        elif unknown_entities:
            what_cannot = f"State of {len(unknown_entities)} variables ({', '.join(unknown_entities[:4])}) remains undetermined."
        else:
            what_cannot = "Directional causal dependency vs shared common drive remains unisolated."

        # 6. WHAT TEST WOULD BE MOST USEFUL NEXT
        if recommended_action:
            what_test = f"{recommended_action.action_type.upper()} on {recommended_action.target} (Cost: {recommended_action.cost})."
        else:
            what_test = "No further experimental tests required; budget or certainty reached."

        # 7. WHY THAT ACTION HAS HIGH INFORMATION VALUE
        if recommended_action:
            dist_str = f" Distinguishes hypotheses: {', '.join(recommended_action.distinguishes_hypotheses)}." if recommended_action.distinguishes_hypotheses else ""
            why_test = f"Expected VOI = {recommended_action.expected_voi:.2f} (Estimated entropy reduction: {recommended_action.entropy_reduction:.2f}).{dist_str} {recommended_action.rationale}"
        else:
            why_test = "Action space exhausted or no high-entropy branches remain."

        # 8. WHAT CHANGED AFTER THE ACTION
        what_changed = previous_action_result or "Awaiting execution of recommended test."

        return StructuredExplanation(
            what_i_observed=what_obs,
            what_i_currently_know=what_know,
            what_i_suspect=what_suspect,
            why_i_suspect_it=why_suspect,
            what_i_cannot_yet_determine=what_cannot,
            what_test_would_be_most_useful_next=what_test,
            why_that_test_has_high_information_value=why_test,
            what_changed_after_the_test=what_changed,
        )
