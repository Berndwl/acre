"""
DiscoveryAgent: Fully Integrated Autonomous Epistemic System for CR-LDT V9.

Orchestrates the complete closed-loop discovery cycle:
1. OBSERVE initial sparse evidence.
2. UPDATE working world model & run symbolic Belnap closure.
3. PROPOSE candidate hypotheses via Recurrent GNN (System E, T=4) or Pairwise Bilinear.
4. EVALUATE hypotheses against Causal/Statistical Gate (System G).
5. SIMULATE branch consequences (W + H=TRUE vs W + H=FALSE) to compute VOI.
6. SELECT next optimal action (observe, repeat, query, intervene) based on strategy.
7. EXECUTE against HiddenWorld (respecting budget & cost accounting).
8. HANDLE SURPRISE & REVISE beliefs upon contradiction (MODEL_MISMATCH).
9. STOP when budget is exhausted or remaining uncertainty is UNIDENTIFIABLE.
"""

from __future__ import annotations
import math
import random
import time
from typing import Dict, List, Tuple, Any, Optional, Set
from dataclasses import dataclass, field

from src.autonomous_discovery.hidden_world import HiddenWorld
from src.causal_discovery.types import (
    CausalHypothesisRecord,
    HypothesisType,
    EpistemicStatus,
    IdentifiabilityStatus,
    VerificationLevel,
    EvidenceLedger,
)
from src.causal_discovery.statistical_baseline import StatisticalCausalBaseline
from src.causal_discovery.causal_voi import SymbolicVOIEngine, BranchSimulationResult
from src.discovery.learned_proposer import StructureProposerEngine, DedicatedRelationProposer, RecurrentGraphProposer
from src.discovery.hybrid_pipeline import np_deterministic_vector
from src.models.incremental_belnap_reasoner import (
    IncrementalBelnapReasoner,
    SymbolicRule,
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
)


@dataclass
class PlannedAction:
    action_type: str                        # "observe", "repeat", "query_relation", "intervene"
    target_var: str                         # Primary variable
    secondary_var: Optional[str] = None     # Secondary variable for query_relation
    intervention_value: Optional[int] = None # Value for do(X=val)
    cost: int = 1
    expected_voi: float = 0.0
    rationale: str = ""


class DiscoveryAgent:
    """
    Autonomous agent for active causal discovery in hidden worlds.
    Never inspects private ground-truth; interacts strictly via public HiddenWorld API.
    """

    def __init__(
        self,
        strategy: str = "voi",
        proposer_type: str = "recurrent_gnn", # "recurrent_gnn", "pairwise_bilinear", "statistical_only"
        enable_causal_gate: bool = True,
        enable_voi: bool = True,
        cost_aware: bool = False,
        exploration_bonus: float = 0.10,
        stop_voi_threshold: float = 0.01,
        device: str = "cpu",
    ):
        self.strategy = strategy
        self.proposer_type = proposer_type
        self.enable_causal_gate = enable_causal_gate
        self.enable_voi = enable_voi
        self.cost_aware = cost_aware
        self.exploration_bonus = exploration_bonus
        self.stop_voi_threshold = stop_voi_threshold
        self.device = device

        # Internal Working Memory
        self.observed_evidence: Dict[str, int] = {}
        self.accepted_rules: List[SymbolicRule] = []
        self.hypotheses_pool: Dict[str, CausalHypothesisRecord] = {}
        self.competing_explanations: Dict[str, List[str]] = {} # var_pair -> [hyp_ids]
        self.evidence_history: List[Dict[str, int]] = []
        self.beliefs: Dict[str, int] = {}
        self.model_mismatches_count: int = 0
        self.action_history: List[PlannedAction] = []

        # Subsystems
        self.proposer_engine = StructureProposerEngine(device=device)
        self.causal_gate = StatisticalCausalBaseline()
        self.voi_engine = SymbolicVOIEngine()

    def initialize_world(self, world: HiddenWorld, sparse_ratio: float = 0.05):
        """Receives initial sparse observation without oracle access."""
        visible_vars = world.get_visible_variables()
        self.observed_evidence = world.get_initial_observations(sparse_ratio=sparse_ratio)
        self.evidence_history.append(dict(self.observed_evidence))
        self._run_symbolic_closure(visible_vars)

    def _run_symbolic_closure(self, all_visible_vars: List[str]):
        """Runs IncrementalBelnapReasoner to fixed point on current evidence and accepted rules."""
        reasoner = IncrementalBelnapReasoner()
        for r in self.accepted_rules:
            reasoner.add_rule(r)
        for var, st in self.observed_evidence.items():
            reasoner.assert_evidence(var, st)

        res = reasoner.forward_chain()
        self.beliefs = dict(res["beliefs_raw"])
        for v in all_visible_vars:
            if v not in self.beliefs:
                self.beliefs[v] = BELIEF_UNKNOWN

    def generate_candidate_hypotheses(self, visible_vars: List[str]):
        """Generates candidate structure proposals using the designated proposer subsystem."""
        # Clean unresolved hypotheses
        to_remove = [k for k, h in self.hypotheses_pool.items() if h.status in (EpistemicStatus.REJECTED, EpistemicStatus.CONTRADICTED)]
        for k in to_remove:
            del self.hypotheses_pool[k]

        embs = {v: np_deterministic_vector(v) for v in visible_vars}

        if self.proposer_type == "recurrent_gnn":
            proposals = self.proposer_engine.propose_dedicated(embs, visible_vars, threshold=0.40, max_proposals=15)
            # Tag system
            for h in proposals:
                h.proposer_system = "RecurrentGNN_SystemE"
        elif self.proposer_type == "pairwise_bilinear":
            proposals = self.proposer_engine.propose_dedicated(embs, visible_vars, threshold=0.45, max_proposals=10)
        else: # statistical_only
            # Generate pairs based on mutual information across evidence history
            proposals = []
            for i in range(len(visible_vars)):
                for j in range(len(visible_vars)):
                    if i != j:
                        u = visible_vars[i]
                        v = visible_vars[j]
                        mi = self.causal_gate.compute_mutual_information(self.evidence_history, u, v)
                        if mi > 0.05:
                            proposals.append(CausalHypothesisRecord(
                                id=f"stat_hyp_{u}_{v}",
                                hypothesis_type=HypothesisType.CAUSAL_HYPOTHESIS,
                                subject=u,
                                target=v,
                                polarity=True,
                                status=EpistemicStatus.HYPOTHESIZED,
                                ledger=EvidenceLedger(model_confidence=min(0.95, mi * 2.0)),
                            ))

        for p in proposals:
            hyp_key = f"{p.subject}__to__{p.target}"
            if hyp_key not in self.hypotheses_pool:
                causal_h = CausalHypothesisRecord(
                    id=hyp_key,
                    hypothesis_type=HypothesisType.CAUSAL_HYPOTHESIS,
                    subject=p.subject,
                    target=p.target,
                    polarity=p.polarity,
                    status=EpistemicStatus.HYPOTHESIZED,
                    ledger=EvidenceLedger(model_confidence=p.confidences.relation_confidence if hasattr(p, "confidences") else 0.75),
                    rationale=p.rationale if hasattr(p, "rationale") else "",
                )
                self.hypotheses_pool[hyp_key] = causal_h

                # Record competing explanations
                pair_key = tuple(sorted([p.subject, p.target]))
                pair_str = f"{pair_key[0]}__vs__{pair_key[1]}"
                if pair_str not in self.competing_explanations:
                    self.competing_explanations[pair_str] = []
                self.competing_explanations[pair_str].append(hyp_key)

    def evaluate_hypotheses_with_causal_gate(self, visible_vars: List[str]):
        """Evaluates candidate hypotheses with the Statistical Causal Gate (System G)."""
        if not self.enable_causal_gate:
            # Ablation G: blindly support candidate hypotheses if confidence > 0.5
            for h in self.hypotheses_pool.values():
                if h.status == EpistemicStatus.HYPOTHESIZED and h.ledger.model_confidence >= 0.50:
                    h.status = EpistemicStatus.CAUSALLY_SUPPORTED
                    h.ledger.verification_level = VerificationLevel.CAUSALLY_SUPPORTED
                    # Promote to rule
                    self._promote_hypothesis_to_rule(h)
            return

        for h in list(self.hypotheses_pool.values()):
            if h.status not in (EpistemicStatus.HYPOTHESIZED, EpistemicStatus.UNRESOLVED):
                continue

            # Check 1: Direct contradiction with active observations
            sub_val = self.observed_evidence.get(h.subject, BELIEF_UNKNOWN)
            tgt_val = self.observed_evidence.get(h.target, BELIEF_UNKNOWN)
            if sub_val == BELIEF_TRUE and tgt_val != BELIEF_UNKNOWN:
                expected_tgt = BELIEF_TRUE if h.polarity else BELIEF_FALSE
                if tgt_val != expected_tgt:
                    h.status = EpistemicStatus.CONTRADICTED
                    continue

            # Check 2: Confounder screening across visible variables
            if len(self.evidence_history) >= 10:
                is_conf, conf_name, raw_mi, cmi = self.causal_gate.test_confounding(
                    self.evidence_history, h.subject, h.target, visible_vars
                )
                if is_conf:
                    h.status = EpistemicStatus.REJECTED
                    h.ledger.identifiability_status = IdentifiabilityStatus.CONFOUNDED
                    continue

            # Check 3: Interventional evidence in ledger
            if h.ledger.interventional_support >= 1 and h.ledger.interventional_counterexamples == 0:
                h.status = EpistemicStatus.CAUSALLY_SUPPORTED
                h.ledger.verification_level = VerificationLevel.CAUSALLY_SUPPORTED
                self._promote_hypothesis_to_rule(h)
            elif h.ledger.interventional_counterexamples > 0:
                h.status = EpistemicStatus.REJECTED

    def _promote_hypothesis_to_rule(self, h: CausalHypothesisRecord):
        """Promotes verified hypothesis into an operational symbolic rule."""
        rule_id = f"rule_{h.id}"
        if not any(r.id == rule_id for r in self.accepted_rules):
            r = SymbolicRule(
                id=rule_id,
                antecedents=[(h.subject, BELIEF_TRUE)],
                consequent_entity=h.target,
                consequent_polarity=BELIEF_TRUE if h.polarity else BELIEF_FALSE,
                name=f"[CAUSAL] {h.subject} -> {h.target}"
            )
            self.accepted_rules.append(r)

    def plan_next_action(self, visible_vars: List[str]) -> Optional[PlannedAction]:
        """
        Plans the single most informative action (observe, repeat, query, intervene)
        given the current epistemic uncertainty and strategy.
        """
        unresolved_hyps = [h for h in self.hypotheses_pool.values() if h.status in (EpistemicStatus.HYPOTHESIZED, EpistemicStatus.UNRESOLVED)]

        # Simulate branches for VOI if enabled
        if self.enable_voi and unresolved_hyps:
            for h in unresolved_hyps:
                self.voi_engine.simulate_branch(h, self.accepted_rules, self.observed_evidence, unresolved_hyps)

        candidate_actions: List[PlannedAction] = []

        # Action Option 1: Intervene do(X=1) on cause of highest VOI / priority hypothesis
        for h in unresolved_hyps[:5]:
            act_intervene = PlannedAction(
                action_type="intervene",
                target_var=h.subject,
                intervention_value=1,
                cost=5,
                expected_voi=h.expected_voi if self.enable_voi else 1.0,
                rationale=f"Intervene on {h.subject} to test causal influence on {h.target}",
            )
            candidate_actions.append(act_intervene)

        # Action Option 2: Query statistical relation between competing explanations
        for pair_str, hyp_ids in list(self.competing_explanations.items())[:5]:
            u, v = pair_str.split("__vs__")
            candidate_actions.append(PlannedAction(
                action_type="query_relation",
                target_var=u,
                secondary_var=v,
                cost=2,
                expected_voi=max([self.hypotheses_pool[hid].value_of_information for hid in hyp_ids if hid in self.hypotheses_pool] or [1.0]),
                rationale=f"Query joint frequency between {u} and {v} to detect confounding",
            ))

        # Action Option 3: Observe unknown downstream nodes
        unknown_nodes = [v for v, st in self.beliefs.items() if st == BELIEF_UNKNOWN]
        for u_node in unknown_nodes[:5]:
            candidate_actions.append(PlannedAction(
                action_type="observe",
                target_var=u_node,
                cost=1,
                expected_voi=1.0,
                rationale=f"Directly observe state of unknown node {u_node}",
            ))

        if not candidate_actions:
            # Fallback observation
            unobserved = [v for v in visible_vars if v not in self.observed_evidence]
            if unobserved:
                return PlannedAction(action_type="observe", target_var=random.choice(unobserved), cost=1)
            return None

        # Apply Selection Strategy
        if self.strategy == "random":
            selected = random.choice(candidate_actions)
        elif self.strategy == "highest_confidence":
            # Match action to highest confidence hypothesis
            best_h = max(unresolved_hyps, key=lambda h: h.ledger.model_confidence) if unresolved_hyps else None
            if best_h:
                selected = PlannedAction(action_type="intervene", target_var=best_h.subject, intervention_value=1, cost=5)
            else:
                selected = candidate_actions[0]
        elif self.strategy == "maximum_uncertainty":
            best_h = min(unresolved_hyps, key=lambda h: abs(h.ledger.model_confidence - 0.50)) if unresolved_hyps else None
            if best_h:
                selected = PlannedAction(action_type="intervene", target_var=best_h.subject, intervention_value=1, cost=5)
            else:
                selected = candidate_actions[0]
        elif self.strategy == "graph_centrality":
            # Select action targeting most central node
            deg_map: Dict[str, int] = {}
            for h in self.hypotheses_pool.values():
                deg_map[h.subject] = deg_map.get(h.subject, 0) + 1
                deg_map[h.target] = deg_map.get(h.target, 0) + 1
            most_central = max(deg_map.items(), key=lambda x: x[1])[0] if deg_map else visible_vars[0]
            selected = PlannedAction(action_type="observe", target_var=most_central, cost=1)
        elif self.strategy == "falsification_first":
            # Prioritizes intervention on hypothesis with highest potential to disprove existing assumption
            best_act = max(candidate_actions, key=lambda a: a.expected_voi / max(1, a.cost))
            selected = best_act
        else: # "voi" or "expected_voi"
            if self.cost_aware:
                selected = max(candidate_actions, key=lambda a: (a.expected_voi / a.cost) + (self.exploration_bonus if a.action_type == "observe" else 0.0))
            else:
                selected = max(candidate_actions, key=lambda a: a.expected_voi)

        return selected

    def step(self, world: HiddenWorld) -> Dict[str, Any]:
        """
        Executes one full autonomous discovery cycle:
        Plan -> Execute against HiddenWorld -> Receive Evidence -> Revise Beliefs.
        """
        visible_vars = world.get_visible_variables()

        # Step 1: Generate missing structure hypotheses
        self.generate_candidate_hypotheses(visible_vars)

        # Step 2: Causal/statistical gate
        self.evaluate_hypotheses_with_causal_gate(visible_vars)

        # Step 3: Run symbolic closure
        self._run_symbolic_closure(visible_vars)

        # Step 4: Plan next action
        action = self.plan_next_action(visible_vars)
        if not action:
            return {"status": "STOPPED", "reason": "NO_ACTIONS_AVAILABLE"}

        # Step 5: Execute action against HiddenWorld
        feedback = {}
        if action.action_type == "observe":
            res_val = world.observe(action.target_var)
            self._handle_observation_result(action.target_var, res_val)
            feedback["observation"] = {action.target_var: res_val}
        elif action.action_type == "repeat":
            readings = world.repeat_observation(action.target_var, count=3)
            majority_val = 1 if sum(readings) >= 2 else 0
            self._handle_observation_result(action.target_var, majority_val)
            feedback["majority_reading"] = majority_val
        elif action.action_type == "query_relation":
            stat_res = world.query_relation(action.target_var, action.secondary_var or visible_vars[0])
            feedback["statistical_result"] = stat_res
        elif action.action_type == "intervene":
            post_int_state = world.intervene(action.target_var, action.intervention_value or 1)
            self._handle_intervention_result(action.target_var, action.intervention_value or 1, post_int_state)
            feedback["interventional_state"] = post_int_state
            world.reset_interventions()

        self.action_history.append(action)
        self.evidence_history.append(dict(self.observed_evidence))

        # Step 6: Post-action symbolic closure
        self._run_symbolic_closure(visible_vars)

        return {
            "status": "CONTINUE",
            "action": action,
            "budget_spent": world.get_budget_spent(),
            "accepted_rules_count": len(self.accepted_rules),
            "unresolved_hypotheses_count": sum(1 for h in self.hypotheses_pool.values() if h.status in (EpistemicStatus.HYPOTHESIZED, EpistemicStatus.UNRESOLVED)),
        }

    def _handle_observation_result(self, var: str, val: int):
        """Processes direct observation and checks for MODEL_MISMATCH."""
        prev_belief = self.beliefs.get(var, BELIEF_UNKNOWN)
        expected_belief = BELIEF_TRUE if val == 1 else BELIEF_FALSE

        if prev_belief not in (BELIEF_UNKNOWN, expected_belief):
            # Model Mismatch: evidence contradicts derived belief!
            self.model_mismatches_count += 1
            self._revise_beliefs_on_surprise(var, expected_belief)

        self.observed_evidence[var] = expected_belief

    def _handle_intervention_result(self, target_var: str, int_val: int, post_state: Dict[str, int]):
        """Processes intervention outcome do(X=val) and updates evidence ledger for all candidate causes."""
        for hyp_key, hyp in self.hypotheses_pool.items():
            if hyp.subject == target_var:
                downstream_actual = post_state.get(hyp.target, 0)
                expected_downstream = 1 if (int_val == 1 and hyp.polarity) else 0

                if downstream_actual == expected_downstream:
                    hyp.ledger.interventional_support += 1
                else:
                    hyp.ledger.interventional_counterexamples += 1

                # If counterexample found under intervention, reject immediately!
                if hyp.ledger.interventional_counterexamples > 0:
                    hyp.status = EpistemicStatus.REJECTED
                    # Remove from accepted rules if prematurely promoted
                    self.accepted_rules = [r for r in self.accepted_rules if r.id != f"rule_{hyp.id}"]

    def _revise_beliefs_on_surprise(self, var: str, new_val: int):
        """Surprise Handling: Purges invalid rules that deduced the wrong belief."""
        # Find which rule deduced var
        culprit_rules = [r for r in self.accepted_rules if r.consequent_entity == var]
        for cr in culprit_rules:
            self.accepted_rules.remove(cr)
            # Find matching hypothesis and mark CONTRADICTED
            for h in self.hypotheses_pool.values():
                if f"rule_{h.id}" == cr.id:
                    h.status = EpistemicStatus.CONTRADICTED
