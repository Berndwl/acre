"""
ACRE Core: Generic Epistemic Session.
The central coordination primitive implementing the active discovery loop:
    OBSERVE -> UPDATE WORLD MODEL -> PROPOSE HYPOTHESES -> REASON (BELNAP) ->
    PLAN (VOI) -> ACT / INTERVENE -> REVISE -> REPEAT
"""

from __future__ import annotations
import copy
import json
import time
from typing import Dict, List, Any, Optional, Tuple

from src.acre.core.statuses import EpistemicStatus, ProposalPriority, ProvenanceType
from src.acre.core.types import (
    Observation,
    Hypothesis,
    Belief,
    Action,
    ProvenanceRecord,
    BranchOutcome,
)
from src.acre.core.reasoner import EpistemicReasoner
from src.acre.core.voi import VoiPlanner
from src.acre.core.explain import EpistemicExplainer, StructuredExplanation
from src.acre.environments.base import AcreEnvironment
from src.models.incremental_belnap_reasoner import SymbolicRule, BELIEF_TRUE, BELIEF_FALSE


class AcreSession:
    """
    Generic active epistemic session operating over an AcreEnvironment.
    Never inspects environment.evaluation_state() directly.
    """

    def __init__(
        self,
        session_id: str,
        environment: AcreEnvironment,
        budget_limit: int = 20,
        seed: int = 42,
    ):
        self.session_id = session_id
        self.environment = environment
        self.budget_limit = budget_limit
        self.budget_spent = 0
        self.step_count = 0
        self.seed = seed

        # Core subsystems
        self.reasoner = EpistemicReasoner()
        self.voi_planner = VoiPlanner(exploration_bonus=0.10)

        # Working Epistemic State
        self.observations_ledger: List[Observation] = []
        self.hypotheses_ledger: Dict[str, Hypothesis] = {}
        self.beliefs: Dict[str, Belief] = {}
        self.accepted_rules: List[SymbolicRule] = []
        self.action_history: List[Dict[str, Any]] = []
        self.timeline_snapshots: List[Dict[str, Any]] = []
        self.last_explanation: Optional[StructuredExplanation] = None
        self.last_action_result: Optional[str] = None
        self.is_finished = False

        # Metrics
        self.cumulative_info_gain = 0.0
        self.cumulative_regret = 0.0
        self.conflicts_detected_count = 0
        self.conflicts_resolved_count = 0

        # Initialize environment and initial state
        self._initialize()

    def _initialize(self):
        """Initializes the environment and ingests initial sparse evidence."""
        self.environment.reset(self.seed)
        init_obs = self.environment.initial_observations()
        self.observe(init_obs)
        self.update_beliefs()
        self.propose_hypotheses()
        self.evaluate_actions()
        self._record_snapshot("INITIALIZE", "Initial environment inspection.")

    def observe(self, observations: List[Observation]):
        """Ingests observations into the working ledger and asserts evidence in reasoner."""
        for obs in observations:
            self.observations_ledger.append(obs)
            # Create provenance record
            prov = obs.provenance or ProvenanceRecord(
                origin_type=ProvenanceType.DIRECT_OBSERVATION,
                source_entity=obs.source,
                timestamp=obs.timestamp,
                reliability="HIGH",
            )
            # Map value to state string
            val_str = "TRUE" if obs.value in (1, True, "TRUE") else "FALSE"
            self.reasoner.assert_evidence(obs.variable, val_str, prov)

    def update_beliefs(self):
        """Runs incremental Belnap forward-chaining and detects conflicts."""
        pub_state = self.environment.public_state()
        visible_vars = pub_state.get("variables", list(self.beliefs.keys()))

        self.beliefs = self.reasoner.forward_chain(visible_vars)

        # Count active conflicts
        conflicts = [b.entity for b in self.beliefs.values() if b.state == "CONFLICT"]
        if conflicts:
            self.conflicts_detected_count = len(conflicts)

    def propose_hypotheses(self):
        """
        Generates candidate hypotheses to explain active observations and transitions.
        Strictly assigns categorical ProposalPriority (LOW, MEDIUM, HIGH).
        """
        pub_state = self.environment.public_state()
        visible_vars = pub_state.get("variables", [])
        active_obs_vars = {o.variable for o in self.observations_ledger[-10:]}

        # Propose relations between recently observed variables and outputs
        for u in visible_vars:
            for v in visible_vars:
                if u == v:
                    continue
                hyp_id = f"hyp_{u}_to_{v}"
                if hyp_id not in self.hypotheses_ledger:
                    # Categorical priority heuristic
                    priority = ProposalPriority.LOW
                    if u in active_obs_vars and v in active_obs_vars:
                        priority = ProposalPriority.HIGH
                    elif u in active_obs_vars or v in active_obs_vars:
                        priority = ProposalPriority.MEDIUM

                    desc = f"Testing if {u} activates or influences {v}"
                    h = Hypothesis(
                        id=hyp_id,
                        description=desc,
                        subject=u,
                        target=v,
                        relation_type="influences",
                        status=EpistemicStatus.HYPOTHESIZED,
                        proposal_priority=priority,
                        raw_score=0.75 if priority == ProposalPriority.HIGH else 0.45,
                        rationale=f"Contextual association between {u} and {v}",
                        provenance=["recurrent_contextual_proposer"],
                    )
                    self.hypotheses_ledger[hyp_id] = h

    def available_actions(self) -> List[Action]:
        """Queries the environment for permissible actions."""
        return self.environment.available_actions()

    def evaluate_actions(self) -> Tuple[List[Action], Dict[str, List[BranchOutcome]]]:
        """Ranks available actions by VOI and computes branch previews."""
        candidates = self.available_actions()
        belief_states = {k: v.state for k, v in self.beliefs.items()}
        ranked_actions, branches = self.voi_planner.evaluate_actions(
            candidates,
            list(self.hypotheses_ledger.values()),
            belief_states,
        )
        return ranked_actions, branches

    def next_best_action(self) -> Optional[Action]:
        """Returns the top-ranked diagnostic action according to VOI."""
        ranked, _ = self.evaluate_actions()
        return ranked[0] if ranked else None

    def execute_action(self, action: Action) -> Dict[str, Any]:
        """
        Executes an action in the environment, collects feedback, updates beliefs,
        and revises hypotheses.
        """
        if self.budget_spent + action.cost > self.budget_limit:
            self.is_finished = True
            return {"status": "BUDGET_EXHAUSTED", "action": action.to_dict()}

        self.budget_spent += action.cost
        self.step_count += 1

        # Execute in environment
        new_obs, meta = self.environment.execute(action)
        self.observe(new_obs)

        # Update beliefs
        self.update_beliefs()

        # Update hypothesis empirical support & refute falsified hypotheses
        tested_hyps = []
        for h in list(self.hypotheses_ledger.values()):
            if h.status not in (EpistemicStatus.HYPOTHESIZED, EpistemicStatus.EMPIRICALLY_SUPPORTED):
                continue

            # Check if this action targeted the subject
            if h.subject == action.target:
                tested_hyps.append(h.id)
                # Did target variable change in expected direction?
                target_obs = [o for o in new_obs if o.variable == h.target]
                if target_obs:
                    latest_val = target_obs[-1].value
                    if latest_val in (1, True, "TRUE"):
                        h.empirical_support += 1
                        h.status = EpistemicStatus.EMPIRICALLY_SUPPORTED
                        # If active intervention occurred, can graduate to CAUSALLY_SUPPORTED
                        if action.action_type in ("set_input", "intervene", "toggle"):
                            h.interventional_support += 1
                            if h.interventional_support >= 1 and h.interventional_counterexamples == 0:
                                h.status = EpistemicStatus.CAUSALLY_SUPPORTED
                                self._promote_hypothesis(h)
                    else:
                        h.empirical_counterexamples += 1
                        if action.action_type in ("set_input", "intervene", "toggle"):
                            h.interventional_counterexamples += 1
                            # Lexicographic refutation: immediate rejection
                            h.status = EpistemicStatus.REJECTED
                            self._retract_hypothesis(h)

        # Update VOI saturation tracker
        info_yielded = len(new_obs) > 0 and any(o.value in (1, True) for o in new_obs)
        self.voi_planner.record_action_taken(action, info_yielded)

        # Update cumulative metrics
        info_gain = action.entropy_reduction
        self.cumulative_info_gain += info_gain

        res_summary = f"Executed {action.action_type} on {action.target}. Yielded {len(new_obs)} observations."
        self.last_action_result = res_summary

        # Record action in history
        act_record = {
            "step": self.step_count,
            "action": action.to_dict(),
            "cost": action.cost,
            "budget_spent": self.budget_spent,
            "observations_yielded": [o.to_dict() for o in new_obs],
            "metadata": meta,
        }
        self.action_history.append(act_record)

        # Generate explanation and snapshot
        self.explain()
        self._record_snapshot(f"STEP_{self.step_count}", res_summary)

        if self.budget_spent >= self.budget_limit:
            self.is_finished = True

        return {
            "status": "SUCCESS",
            "action": action.to_dict(),
            "budget_spent": self.budget_spent,
            "budget_remaining": max(0, self.budget_limit - self.budget_spent),
            "observations": [o.to_dict() for o in new_obs],
            "explanation": self.last_explanation.to_dict() if self.last_explanation else None,
        }

    def step(self) -> Dict[str, Any]:
        """Runs one automated autonomous cycle using the top VOI action."""
        act = self.next_best_action()
        if not act:
            self.is_finished = True
            return {"status": "NO_ACTIONS_AVAILABLE"}
        return self.execute_action(act)

    def _promote_hypothesis(self, h: Hypothesis):
        """Promotes an experimentally verified hypothesis into a symbolic Belnap rule."""
        rule_id = f"rule_{h.id}"
        if not any(r.id == rule_id for r in self.accepted_rules):
            r = SymbolicRule(
                id=rule_id,
                antecedents=[(h.subject, BELIEF_TRUE)],
                consequent_entity=h.target,
                consequent_polarity=BELIEF_TRUE,
                name=f"[VERIFIED] {h.subject} -> {h.target}",
            )
            self.accepted_rules.append(r)
            self.reasoner.add_rule(r)

    def _retract_hypothesis(self, h: Hypothesis):
        """Retracts a falsified hypothesis rule from the reasoner."""
        rule_id = f"rule_{h.id}"
        self.accepted_rules = [r for r in self.accepted_rules if r.id != rule_id]
        self.reasoner.remove_rule(rule_id)

    def explain(self) -> StructuredExplanation:
        """Constructs Section 49 8-part narrative from active state."""
        rec_act = self.next_best_action()
        conflicts = [b.entity for b in self.beliefs.values() if b.state == "CONFLICT"]
        self.last_explanation = EpistemicExplainer.generate(
            recent_observations=self.observations_ledger[-5:],
            beliefs=self.beliefs,
            hypotheses=list(self.hypotheses_ledger.values()),
            recommended_action=rec_act,
            previous_action_result=self.last_action_result,
            conflicts=conflicts,
        )
        return self.last_explanation

    def _record_snapshot(self, event_type: str, summary: str):
        """Stores a complete epistemic snapshot for timeline replay."""
        snap = {
            "step": self.step_count,
            "budget_spent": self.budget_spent,
            "event_type": event_type,
            "summary": summary,
            "timestamp": time.time(),
            "beliefs": {k: b.to_dict() for k, b in self.beliefs.items()},
            "hypotheses": [h.to_dict() for h in self.hypotheses_ledger.values()],
            "rules_count": len(self.accepted_rules),
            "explanation": self.last_explanation.to_dict() if self.last_explanation else None,
        }
        self.timeline_snapshots.append(snap)

    def get_state(self) -> Dict[str, Any]:
        """Returns the full serializable session state for UI / API."""
        ranked_actions, branches = self.evaluate_actions()
        return {
            "session_id": self.session_id,
            "environment_name": self.environment.name,
            "domain": self.environment.domain,
            "seed": self.seed,
            "step_count": self.step_count,
            "budget_limit": self.budget_limit,
            "budget_spent": self.budget_spent,
            "is_finished": self.is_finished,
            "beliefs": {k: b.to_dict() for k, b in self.beliefs.items()},
            "hypotheses": [h.to_dict() for h in self.hypotheses_ledger.values()],
            "accepted_rules": [
                {"id": r.id, "name": r.name, "antecedents": r.antecedents, "consequent": r.consequent_entity}
                for r in self.accepted_rules
            ],
            "available_actions": [a.to_dict() for a in ranked_actions],
            "recommended_action": ranked_actions[0].to_dict() if ranked_actions else None,
            "branch_outcomes": {k: [b.to_dict() for b in v] for k, v in branches.items()},
            "explanation": (self.last_explanation or self.explain()).to_dict(),
            "public_environment_state": self.environment.public_state(),
            "metrics": self.get_metrics(),
        }

    def get_metrics(self) -> Dict[str, Any]:
        """Returns quantitative metrics on discovery progress."""
        return {
            "steps_executed": self.step_count,
            "budget_spent": self.budget_spent,
            "budget_remaining": max(0, self.budget_limit - self.budget_spent),
            "cumulative_info_gain": round(self.cumulative_info_gain, 3),
            "info_gain_per_cost": round(self.cumulative_info_gain / max(1, self.budget_spent), 3),
            "active_hypotheses_count": len(self.hypotheses_ledger),
            "empirically_supported_count": sum(
                1 for h in self.hypotheses_ledger.values()
                if h.status in (EpistemicStatus.EMPIRICALLY_SUPPORTED, EpistemicStatus.CAUSALLY_SUPPORTED)
            ),
            "rejected_hypotheses_count": sum(
                1 for h in self.hypotheses_ledger.values() if h.status == EpistemicStatus.REJECTED
            ),
            "conflicts_detected": self.conflicts_detected_count,
            "conflicts_resolved": self.conflicts_resolved_count,
        }

    def export_json(self) -> str:
        """Serializes session state to JSON."""
        return json.dumps(self.get_state(), indent=2)
