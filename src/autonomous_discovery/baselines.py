"""
Baselines and Oracle Reference Planners for ACRE Validation.

Implements:
1. GREEDY_CONSTRAINT_REDUCTION: Strong classical active diagnosis baseline.
   Selects the experiment expected to eliminate the maximum number of candidate
   explanations using classical constraint / version-space reduction.
2. OraclePlanner: Ground-truth reference ceiling.
   Has access to hidden world ground-truth strictly for computing the optimal action
   and calculating counterfactual regret.
"""

from __future__ import annotations
import math
import random
from typing import Dict, List, Tuple, Any, Optional, Set

from src.autonomous_discovery.hidden_world import HiddenWorld, EVALUATION_AUDIT_TOKEN
from src.autonomous_discovery.discovery_agent import PlannedAction, DiscoveryAgent
from src.causal_discovery.types import EpistemicStatus
from src.models.incremental_belnap_reasoner import (
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
)


class GreedyConstraintReductionAgent(DiscoveryAgent):
    """
    Classical active diagnosis baseline that greedily selects the action
    maximizing candidate explanation elimination (version space reduction).
    """

    def __init__(self, **kwargs):
        super().__init__(strategy="greedy_constraint_reduction", enable_voi=False, **kwargs)

    def plan_next_action(self, visible_vars: List[str]) -> Optional[PlannedAction]:
        unresolved_hyps = [
            h for h in self.hypotheses_pool.values()
            if h.status in (EpistemicStatus.HYPOTHESIZED, EpistemicStatus.UNRESOLVED)
        ]

        if not unresolved_hyps:
            unobserved = [v for v in visible_vars if v not in self.observed_evidence]
            if unobserved:
                return PlannedAction(action_type="observe", target_var=unobserved[0], cost=1)
            return None

        candidate_actions: List[PlannedAction] = []

        # Interventions: for each unresolved cause, calculate how many hypotheses it could falsify
        for h in unresolved_hyps[:10]:
            # If we intervene on h.subject, we test all hypotheses sharing h.subject as cause
            targeted = [other for other in unresolved_hyps if other.subject == h.subject]
            elimination_potential = len(targeted) * 1.5
            candidate_actions.append(PlannedAction(
                action_type="intervene",
                target_var=h.subject,
                intervention_value=1,
                cost=5,
                expected_voi=elimination_potential,
                rationale=f"Greedy constraint: Intervene on {h.subject} to potentially eliminate {len(targeted)} candidate rules",
            ))

        # Queries: query co-occurrence for pairs in competing explanations
        for pair_str, hyp_ids in list(self.competing_explanations.items())[:5]:
            u, v = pair_str.split("__vs__")
            candidate_actions.append(PlannedAction(
                action_type="query_relation",
                target_var=u,
                secondary_var=v,
                cost=2,
                expected_voi=len(hyp_ids) * 1.0,
                rationale=f"Greedy constraint: Query joint freq between {u} and {v}",
            ))

        # Observations: observe unknown variables connected to most hypotheses
        unknown_nodes = [v for v in visible_vars if self.beliefs.get(v, BELIEF_UNKNOWN) == BELIEF_UNKNOWN]
        for u_node in unknown_nodes[:5]:
            connected_hyps = [h for h in unresolved_hyps if h.subject == u_node or h.target == u_node]
            elim_score = len(connected_hyps) * 0.8
            candidate_actions.append(PlannedAction(
                action_type="observe",
                target_var=u_node,
                cost=1,
                expected_voi=elim_score,
                rationale=f"Greedy constraint: Observe {u_node} to constrain {len(connected_hyps)} hypotheses",
            ))

        if not candidate_actions:
            return PlannedAction(action_type="observe", target_var=visible_vars[0], cost=1)

        # Greedily choose action maximizing elimination per unit cost
        best_act = max(candidate_actions, key=lambda a: a.expected_voi / max(1, a.cost))
        return best_act


class OraclePlanner:
    """
    Theoretical Upper Bound Planner.
    Uses ground-truth information (via secure evaluation audit token) to compute
    the truly optimal action and calculate regret against ACRE's decisions.
    """

    @classmethod
    def evaluate_action_information_gain(
        cls,
        world: HiddenWorld,
        action: PlannedAction,
        agent: DiscoveryAgent,
    ) -> float:
        """
        Calculates the true counterfactual information gain of an action:
        Measures the immediate increase in confirmed ground-truth knowledge.
        """
        gt = world.get_ground_truth_for_evaluation_only(EVALUATION_AUDIT_TOKEN)
        true_edges = set((u, v) for u, v, _ in gt["true_edges"])
        true_edge_map = {(u, v): pol for u, v, pol in gt["true_edges"]}

        gain = 0.0
        if action.action_type == "intervene":
            # True interventional gain: tests if action.target_var has real causal children
            real_children = [v for (u, v) in true_edges if u == action.target_var and v in gt["visible_variables"]]
            gain = len(real_children) * 2.0 + 1.0
        elif action.action_type == "observe":
            # True observational gain: resolves an unknown belief
            cur_belief = agent.beliefs.get(action.target_var, BELIEF_UNKNOWN)
            gain = 1.0 if cur_belief == BELIEF_UNKNOWN else 0.2
        elif action.action_type == "query_relation":
            pair = (action.target_var, action.secondary_var or "")
            reverse_pair = (action.secondary_var or "", action.target_var)
            if pair in true_edges or reverse_pair in true_edges:
                gain = 1.5
            else:
                gain = 0.5
        elif action.action_type == "repeat":
            gain = 0.4

        return gain

    @classmethod
    def compute_optimal_action(
        cls,
        world: HiddenWorld,
        agent: DiscoveryAgent,
        candidate_actions: List[PlannedAction],
    ) -> Tuple[PlannedAction, float, List[Tuple[PlannedAction, float]]]:
        """
        Ranks candidate actions by their true information efficiency (gain / cost).
        Returns: (best_action, max_gain, ranked_list)
        """
        scored: List[Tuple[PlannedAction, float]] = []
        for act in candidate_actions:
            true_gain = cls.evaluate_action_information_gain(world, act, agent)
            efficiency = true_gain / max(1, act.cost)
            scored.append((act, efficiency))

        scored.sort(key=lambda x: x[1], reverse=True)
        best_action, max_eff = scored[0]
        return best_action, max_eff, scored
