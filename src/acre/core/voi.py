"""
ACRE Core: Value-of-Information (VOI) Diagnostic Planner & Branch Simulator.
Ranks candidate actions by expected information gain per unit cost:
    VOI(a) = (E[ΔH(a)] + exploration_bonus) / Cost(a)
Includes counterfactual branch simulation for explainability and human inspectability.
"""

from __future__ import annotations
import math
import random
from typing import Dict, List, Any, Optional, Set, Tuple

from src.acre.core.types import Action, Hypothesis, BranchOutcome
from src.acre.core.statuses import EpistemicStatus


class VoiPlanner:
    """
    Evaluates actions by simulating their epistemic consequences over candidate hypotheses.
    Enforces cost-weighted information acquisition and produces branch previews.
    """

    def __init__(self, exploration_bonus: float = 0.10):
        self.exploration_bonus = exploration_bonus
        self.consecutive_passive_observations = 0

    def evaluate_actions(
        self,
        candidate_actions: List[Action],
        active_hypotheses: List[Hypothesis],
        current_beliefs: Dict[str, str],
        oracle_best_action_id: Optional[str] = None,
    ) -> Tuple[List[Action], Dict[str, List[BranchOutcome]]]:
        """
        Calculates expected information gain, action cost discipline, and branch outcomes.
        Returns ranked actions and simplified branch previews.
        """
        branches_map: Dict[str, List[BranchOutcome]] = {}
        unresolved_hyps = [
            h for h in active_hypotheses
            if h.status in (EpistemicStatus.HYPOTHESIZED, EpistemicStatus.UNRESOLVED)
        ]
        num_unresolved = max(1, len(unresolved_hyps))

        for act in candidate_actions:
            # Determine relevant hypotheses targeted by this action
            op_id = getattr(act, "operation_id", None) or act.parameters.get("operation_id") or act.parameters.get("recipe_id")
            if op_id and op_id != "default":
                targeted_hyps = [
                    h for h in unresolved_hyps
                    if (h.metadata.get("operation_id") == op_id or op_id in h.id or 
                        ((h.subject == act.target or h.target == act.target) and (not h.metadata.get("operation_id") or h.metadata.get("operation_id") == op_id)))
                ]
                cand_key = getattr(act, "candidate_id", f"{act.action_type}:{act.target}:{op_id}")
                is_unknown_probe = (current_beliefs.get(cand_key, "UNKNOWN") == "UNKNOWN" or 
                                    current_beliefs.get(op_id, "UNKNOWN") == "UNKNOWN" or
                                    current_beliefs.get(act.target, "UNKNOWN") == "UNKNOWN")
            else:
                targeted_hyps = [
                    h for h in unresolved_hyps
                    if h.subject == act.target or h.target == act.target or act.target in h.id
                ]
                is_unknown_probe = (current_beliefs.get(act.target, "UNKNOWN") == "UNKNOWN")

            
            # Estimate entropy reduction
            if targeted_hyps:
                # Disambiguation value: action directly tests one or more hypotheses
                dist_ids = [h.id for h in targeted_hyps]
                act.distinguishes_hypotheses = dist_ids
                base_gain = math.log2(1 + len(dist_ids))
            elif is_unknown_probe:
                # Exploratory observation of an unknown entity
                base_gain = 0.60
                act.distinguishes_hypotheses = []
            else:
                base_gain = 0.10
                act.distinguishes_hypotheses = []

            # Simulate binary counterfactual outcomes for branch visualization
            sup_h1 = [h.id for h in targeted_hyps[:2]]
            rej_h1 = [h.id for h in targeted_hyps[2:]]
            sup_h2 = [h.id for h in targeted_hyps[2:]]
            rej_h2 = [h.id for h in targeted_hyps[:2]]

            branches = [
                BranchOutcome(
                    branch_name=f"{act.target} = 1 / SUCCESS",
                    probability=0.50,
                    hypotheses_supported=sup_h1,
                    hypotheses_rejected=rej_h1,
                    resulting_uncertainty=max(0.0, 1.0 - (len(sup_h1) + len(rej_h1)) / num_unresolved),
                ),
                BranchOutcome(
                    branch_name=f"{act.target} = 0 / INACTIVE",
                    probability=0.50,
                    hypotheses_supported=sup_h2,
                    hypotheses_rejected=rej_h2,
                    resulting_uncertainty=max(0.0, 1.0 - (len(sup_h2) + len(rej_h2)) / num_unresolved),
                ),
            ]
            branches_map[act.id] = branches

            # Passive observation trap mitigation
            effective_cost = act.cost
            if act.action_type in ("observe", "query") and self.consecutive_passive_observations >= 2:
                # Apply saturation penalty to encourage active intervention
                effective_cost = int(act.cost * (1.5 ** (self.consecutive_passive_observations - 1)))

            # VOI formula: Expected information gain per unit effective cost
            act.entropy_reduction = base_gain
            act.expected_voi = (base_gain + self.exploration_bonus) / max(1, effective_cost)

        # Sort actions descending by expected VOI
        ranked_actions = sorted(candidate_actions, key=lambda a: a.expected_voi, reverse=True)
        return ranked_actions, branches_map

    def record_action_taken(self, action: Action, information_yielded: bool):
        """Updates internal state to track observation saturation."""
        if action.action_type in ("observe", "query") and not information_yielded:
            self.consecutive_passive_observations += 1
        elif action.action_type not in ("observe", "query"):
            self.consecutive_passive_observations = 0
        else:
            self.consecutive_passive_observations = max(0, self.consecutive_passive_observations - 1)
