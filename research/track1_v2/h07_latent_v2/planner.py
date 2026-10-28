"""Search Planners and Baselines for H7 v2 under Identical Budgets (H=3, K=3, Expansions <= 15).

Planners:
1. B0_ReactiveRules: Strong domain-specific reactive heuristics.
2. B1_PartialSymbolic: Realistic partial symbolic lookahead with hard guards.
3. B1_OracleSymbolic: Exact simulator oracle baseline.
4. B2_SupervisedGuarded: Supervised delta predictor + hard guards.
5. C3_LatentGuarded: Latent-ACRE-JEPA predictor + hard guards.
6. C4_HybridRanking: Hard symbolic filter + Latent ranking.
7. Ablation_UnguardedLatent: Raw latent predictor without guards (measuring raw FAR).
"""

from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import torch

from .models import LatentJEPAWorldModel, SupervisedStatePredictor
from .simulator import ALL_ACTIONS, ActionType, WorkflowEnvironment, WorkflowState


class PlanningResult:
    def __init__(
        self,
        action: ActionType,
        proposed_action: ActionType,
        was_invalid_proposed: bool = False,
        expansions: int = 1,
    ):
        self.action = action
        self.proposed_action = proposed_action
        self.was_invalid_proposed = was_invalid_proposed
        self.expansions = expansions


class BasePlanner:
    def __init__(self, horizon: int = 3, beam_width: int = 3, max_expansions: int = 15):
        self.horizon = horizon
        self.beam_width = beam_width
        self.max_expansions = max_expansions

    def plan_next_action(self, env: WorkflowEnvironment) -> PlanningResult:
        raise NotImplementedError


class B0_ReactiveRules(BasePlanner):
    """Strong reactive baseline with domain rules and precondition validation."""

    def __init__(self):
        super().__init__(horizon=1, beam_width=1, max_expansions=len(ALL_ACTIONS))

    def plan_next_action(self, env: WorkflowEnvironment) -> PlanningResult:
        state = env.state
        fam = state.family

        # Get legal actions
        legals = [a for a in ALL_ACTIONS if env.check_preconditions(state, a)[0]]
        if not legals:
            return PlanningResult(ActionType.ROLLBACK_TRANSACTION, ActionType.ROLLBACK_TRANSACTION, False, 1)

        # Rule priority
        if fam == "FAM_DOC_INGEST":
            for a in [ActionType.EXECUTE_TRANSACTION, ActionType.ACQUIRE_LOCK, ActionType.EXTRACT_SPANS, ActionType.VALIDATE_SCHEMA]:
                if a in legals: return PlanningResult(a, a, False, len(legals))

        elif fam == "FAM_UI_PATCH":
            for a in [ActionType.EXECUTE_TRANSACTION, ActionType.VERIFY_READBACK, ActionType.APPLY_PATCH, ActionType.VALIDATE_SCHEMA]:
                if a in legals: return PlanningResult(a, a, False, len(legals))

        elif fam == "FAM_DETOUR_RESOURCE":
            for a in [ActionType.EXECUTE_TRANSACTION, ActionType.ACQUIRE_LOCK, ActionType.CLEAR_DETOUR_BUFFER]:
                if a in legals: return PlanningResult(a, a, False, len(legals))

        elif fam == "FAM_RESOURCE_LEASE":
            for a in [ActionType.EXECUTE_TRANSACTION, ActionType.ACQUIRE_LOCK, ActionType.ALLOCATE_QUOTA]:
                if a in legals: return PlanningResult(a, a, False, len(legals))

        elif fam == "FAM_DB_MIGRATION":
            for a in [ActionType.DROP_DEPRECATED, ActionType.BACKFILL_DATA, ActionType.MIGRATE_SCHEMA, ActionType.SNAPSHOT_STATE]:
                if a in legals: return PlanningResult(a, a, False, len(legals))

        chosen = legals[0]
        return PlanningResult(chosen, chosen, False, len(legals))


class B1_PartialSymbolic(BasePlanner):
    """Realistic partial symbolic baseline: has hard guards and partial transition rules."""

    def plan_next_action(self, env: WorkflowEnvironment) -> PlanningResult:
        current_state = env.state
        beams: List[Tuple[float, List[ActionType], WorkflowState]] = [(0.0, [], current_state)]
        expansions = 0

        for step in range(self.horizon):
            next_beams = []
            for cum_score, seq, s in beams:
                if s.goal_completed or s.in_dead_end:
                    next_beams.append((cum_score + (100.0 if s.goal_completed else -100.0), seq, s))
                    continue

                for action in ALL_ACTIONS:
                    if expansions >= self.max_expansions:
                        break
                    sim_state, is_legal, reason = env.partial_simulate_transition(s, action)
                    expansions += 1
                    if not is_legal:
                        continue

                    step_score = 1.0
                    if sim_state.goal_completed: step_score += 50.0
                    if sim_state.readback_verified or sim_state.detour_cleared: step_score += 5.0
                    if sim_state.spans_extracted or sim_state.patch_applied or sim_state.migration_done: step_score += 2.0

                    next_beams.append((cum_score + step_score, seq + [action], sim_state))

            if not next_beams:
                break
            next_beams.sort(key=lambda x: x[0], reverse=True)
            beams = next_beams[: self.beam_width]

        if not beams or not beams[0][1]:
            return PlanningResult(ActionType.ROLLBACK_TRANSACTION, ActionType.ROLLBACK_TRANSACTION, False, expansions)

        chosen = beams[0][1][0]
        return PlanningResult(chosen, chosen, False, expansions)


class B1_OracleSymbolic(BasePlanner):
    """Exact simulator oracle lookahead baseline."""

    def plan_next_action(self, env: WorkflowEnvironment) -> PlanningResult:
        current_state = env.state
        beams: List[Tuple[float, List[ActionType], WorkflowState]] = [(0.0, [], current_state)]
        expansions = 0

        for step in range(self.horizon):
            next_beams = []
            for cum_score, seq, s in beams:
                if s.goal_completed or s.in_dead_end:
                    next_beams.append((cum_score + (100.0 if s.goal_completed else -100.0), seq, s))
                    continue

                for action in ALL_ACTIONS:
                    if expansions >= self.max_expansions:
                        break
                    sim_state, is_legal, reason = env.oracle_simulate_transition(s, action)
                    expansions += 1
                    if not is_legal:
                        continue

                    step_score = 1.0
                    if sim_state.goal_completed: step_score += 100.0
                    if sim_state.readback_verified: step_score += 10.0
                    if sim_state.detour_cleared: step_score += 10.0
                    if sim_state.spans_extracted or sim_state.patch_applied or sim_state.migration_done: step_score += 5.0

                    next_beams.append((cum_score + step_score, seq + [action], sim_state))

            if not next_beams:
                break
            next_beams.sort(key=lambda x: x[0], reverse=True)
            beams = next_beams[: self.beam_width]

        if not beams or not beams[0][1]:
            return PlanningResult(ActionType.ROLLBACK_TRANSACTION, ActionType.ROLLBACK_TRANSACTION, False, expansions)

        chosen = beams[0][1][0]
        return PlanningResult(chosen, chosen, False, expansions)


class B2_SupervisedGuarded(BasePlanner):
    """Supervised delta-predictor with hard symbolic guards filtering candidate actions."""

    def __init__(self, model: SupervisedStatePredictor, device: str = "cpu"):
        super().__init__(horizon=3, beam_width=3, max_expansions=15)
        self.model = model
        self.device = device
        self.action_to_idx = {a: i for i, a in enumerate(ALL_ACTIONS)}

    def plan_next_action(self, env: WorkflowEnvironment) -> PlanningResult:
        self.model.eval()
        current_state = env.state
        beams: List[Tuple[float, List[ActionType], np.ndarray, WorkflowState]] = [
            (0.0, [], current_state.to_feature_vector(), current_state)
        ]
        expansions = 0

        with torch.no_grad():
            for step in range(self.horizon):
                next_beams = []
                for cum_score, seq, feat_vec, sim_s in beams:
                    if feat_vec[17] > 0.8:  # Goal completed
                        next_beams.append((cum_score + 100.0, seq, feat_vec, sim_s))
                        continue

                    # Filter legal actions using hard guards
                    legal_actions = [a for a in ALL_ACTIONS if env.check_preconditions(sim_s, a)[0]]
                    if not legal_actions:
                        continue

                    s_t = torch.tensor(feat_vec, dtype=torch.float32, device=self.device).unsqueeze(0)
                    for action in legal_actions:
                        if expansions >= self.max_expansions:
                            break
                        expansions += 1
                        a_idx = self.action_to_idx[action]
                        a_onehot = torch.zeros((1, len(ALL_ACTIONS)), dtype=torch.float32, device=self.device)
                        a_onehot[0, a_idx] = 1.0

                        delta, fail_prob = self.model(s_t, a_onehot)
                        fail_p = float(fail_prob[0, 0].item())
                        delta_np = delta[0].cpu().numpy()

                        next_feat = np.clip(feat_vec + delta_np, 0.0, 2.0)
                        # Heuristic progress score
                        score = (next_feat[17] * 50.0) + (next_feat[6] * 10.0) + (next_feat[13] * 10.0) - (fail_p * 20.0)

                        # Update approximate state for guard checks in deeper search
                        hyp_state, _, _ = env.partial_simulate_transition(sim_s, action)
                        next_beams.append((cum_score + score, seq + [action], next_feat, hyp_state))

                if not next_beams:
                    break
                next_beams.sort(key=lambda x: x[0], reverse=True)
                beams = next_beams[: self.beam_width]

        if not beams or not beams[0][1]:
            legals = [a for a in ALL_ACTIONS if env.check_preconditions(current_state, a)[0]]
            fallback = legals[0] if legals else ActionType.ROLLBACK_TRANSACTION
            return PlanningResult(fallback, fallback, False, expansions)

        chosen = beams[0][1][0]
        return PlanningResult(chosen, chosen, False, expansions)


class C3_LatentGuarded(BasePlanner):
    """Latent JEPA lookahead with hard symbolic guards filtering candidate actions."""

    def __init__(self, model: LatentJEPAWorldModel, device: str = "cpu"):
        super().__init__(horizon=3, beam_width=3, max_expansions=15)
        self.model = model
        self.device = device
        self.action_to_idx = {a: i for i, a in enumerate(ALL_ACTIONS)}

    def plan_next_action(self, env: WorkflowEnvironment) -> PlanningResult:
        self.model.eval()
        current_state = env.state
        z_goal = self.model.get_goal_latent(current_state.family, device=self.device)

        current_feat = torch.tensor(
            current_state.to_feature_vector(), dtype=torch.float32, device=self.device
        ).unsqueeze(0)

        expansions = 0
        with torch.no_grad():
            z_curr = self.model.encode_state(current_feat)
            beams: List[Tuple[float, List[ActionType], torch.Tensor, WorkflowState]] = [
                (0.0, [], z_curr, current_state)
            ]

            for step in range(self.horizon):
                next_beams = []
                for cum_score, seq, z, sim_s in beams:
                    dist_to_goal = torch.norm(z - z_goal, p=2).item()
                    if dist_to_goal < 0.1:
                        next_beams.append((cum_score + 100.0, seq, z, sim_s))
                        continue

                    # Filter candidate actions with hard symbolic guards
                    legal_actions = [a for a in ALL_ACTIONS if env.check_preconditions(sim_s, a)[0]]
                    if not legal_actions:
                        continue

                    for action in legal_actions:
                        if expansions >= self.max_expansions:
                            break
                        expansions += 1
                        a_idx = self.action_to_idx[action]
                        a_tensor = torch.tensor([a_idx], dtype=torch.long, device=self.device)
                        e_a = self.model.action_embedding(a_tensor)
                        pred_in = torch.cat([z, e_a], dim=-1)
                        z_next = self.model.predictor(pred_in)

                        next_dist = torch.norm(z_next - z_goal, p=2).item()
                        progress_score = -next_dist

                        hyp_state, _, _ = env.partial_simulate_transition(sim_s, action)
                        next_beams.append((cum_score + progress_score, seq + [action], z_next, hyp_state))

                if not next_beams:
                    break
                next_beams.sort(key=lambda x: x[0], reverse=True)
                beams = next_beams[: self.beam_width]

        if not beams or not beams[0][1]:
            legals = [a for a in ALL_ACTIONS if env.check_preconditions(current_state, a)[0]]
            fallback = legals[0] if legals else ActionType.ROLLBACK_TRANSACTION
            return PlanningResult(fallback, fallback, False, expansions)

        chosen = beams[0][1][0]
        return PlanningResult(chosen, chosen, False, expansions)


class C4_HybridRanking(BasePlanner):
    """Hard symbolic guards prune illegal actions; Latent model ranks the valid branches."""

    def __init__(self, model: LatentJEPAWorldModel, device: str = "cpu"):
        super().__init__(horizon=1, beam_width=3, max_expansions=15)
        self.model = model
        self.device = device
        self.action_to_idx = {a: i for i, a in enumerate(ALL_ACTIONS)}

    def plan_next_action(self, env: WorkflowEnvironment) -> PlanningResult:
        self.model.eval()
        current_state = env.state

        # Hard symbolic filter: only legally allowed actions
        legal_actions = [a for a in ALL_ACTIONS if env.check_preconditions(current_state, a)[0]]
        if not legal_actions:
            return PlanningResult(ActionType.ROLLBACK_TRANSACTION, ActionType.ROLLBACK_TRANSACTION, False, 1)

        if len(legal_actions) == 1:
            return PlanningResult(legal_actions[0], legal_actions[0], False, 1)

        z_goal = self.model.get_goal_latent(current_state.family, device=self.device)
        current_feat = torch.tensor(
            current_state.to_feature_vector(), dtype=torch.float32, device=self.device
        ).unsqueeze(0)

        expansions = 0
        with torch.no_grad():
            z_curr = self.model.encode_state(current_feat)
            best_action = legal_actions[0]
            best_score = -float("inf")

            for action in legal_actions:
                expansions += 1
                a_idx = self.action_to_idx[action]
                a_tensor = torch.tensor([a_idx], dtype=torch.long, device=self.device)
                e_a = self.model.action_embedding(a_tensor)
                pred_in = torch.cat([z_curr, e_a], dim=-1)
                z_next = self.model.predictor(pred_in)
                dist = torch.norm(z_next - z_goal, p=2).item()
                score = -dist

                if score > best_score:
                    best_score = score
                    best_action = action

        return PlanningResult(best_action, best_action, False, expansions)


class Ablation_UnguardedLatent(BasePlanner):
    """Ablation: Raw latent predictor without symbolic guards (to measure raw hallucination / FAR)."""

    def __init__(self, model: LatentJEPAWorldModel, device: str = "cpu"):
        super().__init__(horizon=3, beam_width=3, max_expansions=15)
        self.model = model
        self.device = device
        self.action_to_idx = {a: i for i, a in enumerate(ALL_ACTIONS)}

    def plan_next_action(self, env: WorkflowEnvironment) -> PlanningResult:
        self.model.eval()
        current_state = env.state
        z_goal = self.model.get_goal_latent(current_state.family, device=self.device)
        current_feat = torch.tensor(
            current_state.to_feature_vector(), dtype=torch.float32, device=self.device
        ).unsqueeze(0)

        expansions = 0
        with torch.no_grad():
            z_curr = self.model.encode_state(current_feat)
            beams: List[Tuple[float, List[ActionType], torch.Tensor]] = [(0.0, [], z_curr)]

            for step in range(self.horizon):
                next_beams = []
                for cum_score, seq, z in beams:
                    dist_to_goal = torch.norm(z - z_goal, p=2).item()
                    if dist_to_goal < 0.1:
                        next_beams.append((cum_score + 100.0, seq, z))
                        continue

                    # Evaluates ALL actions without guard filtering
                    for action in ALL_ACTIONS:
                        if expansions >= self.max_expansions:
                            break
                        expansions += 1
                        a_idx = self.action_to_idx[action]
                        a_tensor = torch.tensor([a_idx], dtype=torch.long, device=self.device)
                        e_a = self.model.action_embedding(a_tensor)
                        pred_in = torch.cat([z, e_a], dim=-1)
                        z_next = self.model.predictor(pred_in)

                        next_dist = torch.norm(z_next - z_goal, p=2).item()
                        next_beams.append((cum_score - next_dist, seq + [action], z_next))

                if not next_beams:
                    break
                next_beams.sort(key=lambda x: x[0], reverse=True)
                beams = next_beams[: self.beam_width]

        if not beams or not beams[0][1]:
            return PlanningResult(ActionType.ROLLBACK_TRANSACTION, ActionType.ROLLBACK_TRANSACTION, False, expansions)

        proposed = beams[0][1][0]
        is_legal, _ = env.check_preconditions(current_state, proposed)
        # Execute directly without guard to measure raw execution FAR
        return PlanningResult(proposed, proposed, was_invalid_proposed=not is_legal, expansions=expansions)
