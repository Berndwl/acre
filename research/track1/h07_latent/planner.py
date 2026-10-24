"""Lookahead Search Planners and Baselines.

Under identical planning budgets (horizon H=3, beam width K=3):
- GreedyPlanner (No lookahead)
- SymbolicLookaheadPlanner (ACRE deterministic guards + symbolic simulator)
- SupervisedLookaheadPlanner (Supervised transition MLP)
- LatentJEPALookaheadPlanner (Latent transition predictor + goal embedding distance gating)
- HybridNeuroSymbolicPlanner (Symbolic preconditions filter + Latent heuristic ranker)
"""

from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import torch

from .models import LatentJEPAWorldModel, StateEmbeddingGenerator, SupervisedTransitionPredictor
from .simulator import ALL_ACTIONS, ActionType, WorkflowEnvironment, WorkflowState


class BasePlanner:
    def __init__(self, horizon: int = 3, beam_width: int = 3):
        self.horizon = horizon
        self.beam_width = beam_width

    def plan_next_action(self, env: WorkflowEnvironment) -> ActionType:
        raise NotImplementedError


class GreedyPlanner(BasePlanner):
    """B0: Greedy reactive baseline with no lookahead."""

    def __init__(self, embedding_gen: StateEmbeddingGenerator):
        super().__init__(horizon=1, beam_width=1)
        self.embedding_gen = embedding_gen

    def plan_next_action(self, env: WorkflowEnvironment) -> ActionType:
        current_state = env.state
        best_action = ActionType.NO_OP
        best_score = -float("inf")

        goal_embed = self.embedding_gen.get_goal_embedding(current_state.family)
        current_embed = self.embedding_gen.encode(current_state)

        for action in ALL_ACTIONS:
            # Greedy heuristic based on action type affinity for family
            is_legal, _ = env.check_preconditions(current_state, action)
            score = 0.0
            if is_legal:
                score += 5.0
            else:
                score -= 10.0

            # Favor progress actions
            if action in (ActionType.EXECUTE_TRANSACTION, ActionType.DROP_DEPRECATED):
                score += 3.0

            if score > best_score:
                best_score = score
                best_action = action

        return best_action


class SymbolicLookaheadPlanner(BasePlanner):
    """B1: Deterministic ACRE symbolic simulator + exact precondition lookahead."""

    def __init__(self, horizon: int = 3, beam_width: int = 3):
        super().__init__(horizon=horizon, beam_width=beam_width)

    def plan_next_action(self, env: WorkflowEnvironment) -> ActionType:
        current_state = env.state

        # Beam search over action sequences of length H
        # Each beam candidate: (score, action_sequence, final_state)
        beams: List[Tuple[float, List[ActionType], WorkflowState]] = [(0.0, [], current_state)]

        for step in range(self.horizon):
            next_beams = []
            for cum_score, seq, state in beams:
                if state.goal_completed or state.in_dead_end:
                    next_beams.append((cum_score + (100.0 if state.goal_completed else -100.0), seq, state))
                    continue

                for action in ALL_ACTIONS:
                    sim_state, is_legal, reason = env.simulate_transition(state, action)
                    if not is_legal:
                        # Exact guard blocks illegal branch
                        continue

                    # Score branch based on sound symbolic goal indicators
                    step_score = 1.0
                    if sim_state.goal_completed:
                        step_score += 100.0
                    if sim_state.readback_verified:
                        step_score += 10.0
                    if sim_state.spans_extracted or sim_state.patch_applied or sim_state.migration_done:
                        step_score += 3.0

                    next_beams.append((cum_score + step_score, seq + [action], sim_state))

            if not next_beams:
                break
            # Retain top K beams
            next_beams.sort(key=lambda x: x[0], reverse=True)
            beams = next_beams[: self.beam_width]

        if not beams or not beams[0][1]:
            # Fallback if no legal path found
            return ActionType.ROLLBACK_TRANSACTION

        return beams[0][1][0]


class SupervisedLookaheadPlanner(BasePlanner):
    """B2: Supervised transition MLP predicting state delta and failure probability."""

    def __init__(
        self,
        model: SupervisedTransitionPredictor,
        horizon: int = 3,
        beam_width: int = 3,
        device: str = "cpu",
    ):
        super().__init__(horizon=horizon, beam_width=beam_width)
        self.model = model
        self.device = device
        self.action_to_idx = {a: i for i, a in enumerate(ALL_ACTIONS)}

    def plan_next_action(self, env: WorkflowEnvironment) -> ActionType:
        self.model.eval()
        current_state = env.state
        beams: List[Tuple[float, List[ActionType], np.ndarray]] = [
            (0.0, [], current_state.to_feature_vector())
        ]

        with torch.no_grad():
            for _ in range(self.horizon):
                next_beams = []
                for cum_score, seq, feat_vec in beams:
                    # If goal feature (index 15) is high, stay
                    if feat_vec[15] > 0.8:
                        next_beams.append((cum_score + 100.0, seq, feat_vec))
                        continue

                    s_t = torch.tensor(feat_vec, dtype=torch.float32, device=self.device).unsqueeze(0)
                    for action in ALL_ACTIONS:
                        a_idx = self.action_to_idx[action]
                        a_onehot = torch.zeros((1, len(ALL_ACTIONS)), dtype=torch.float32, device=self.device)
                        a_onehot[0, a_idx] = 1.0

                        delta, fail_prob = self.model(s_t, a_onehot)
                        fail_p = float(fail_prob[0, 0].item())
                        delta_np = delta[0].cpu().numpy()

                        next_feat = np.clip(feat_vec + delta_np, 0.0, 2.0)

                        # Penalize predicted failure
                        branch_score = (next_feat[15] * 20.0) + (next_feat[6] * 5.0) - (fail_p * 15.0)
                        next_beams.append((cum_score + branch_score, seq + [action], next_feat))

                if not next_beams:
                    break
                next_beams.sort(key=lambda x: x[0], reverse=True)
                beams = next_beams[: self.beam_width]

        if not beams or not beams[0][1]:
            return ActionType.ROLLBACK_TRANSACTION
        return beams[0][1][0]


class LatentJEPALookaheadPlanner(BasePlanner):
    """C3: Latent-ACRE-JEPA Model with Goal-Embedding Distance Gating.

    As proposed in Gemini report H7:
    - Rolls out transitions in latent space: z_{t+1} = T_psi(z_t, e_a)
    - If distance to goal increases: blocks execution preventively!
    - Ranks paths by latent proximity to goal embedding.
    """

    def __init__(
        self,
        model: LatentJEPAWorldModel,
        embedding_gen: StateEmbeddingGenerator,
        horizon: int = 3,
        beam_width: int = 3,
        strict_gating: bool = True,
        device: str = "cpu",
    ):
        super().__init__(horizon=horizon, beam_width=beam_width)
        self.model = model
        self.embedding_gen = embedding_gen
        self.strict_gating = strict_gating
        self.device = device
        self.action_to_idx = {a: i for i, a in enumerate(ALL_ACTIONS)}

    def plan_next_action(self, env: WorkflowEnvironment) -> ActionType:
        self.model.eval()
        current_state = env.state
        goal_embed_np = self.embedding_gen.get_goal_embedding(current_state.family)
        z_goal = torch.tensor(goal_embed_np, dtype=torch.float32, device=self.device).unsqueeze(0)

        current_feat = torch.tensor(
            current_state.to_feature_vector(), dtype=torch.float32, device=self.device
        ).unsqueeze(0)

        with torch.no_grad():
            z_curr = self.model.encode_state(current_feat)
            current_dist = torch.norm(z_curr - z_goal, p=2).item()

            beams: List[Tuple[float, List[ActionType], torch.Tensor]] = [(0.0, [], z_curr)]

            for step in range(self.horizon):
                next_beams = []
                for cum_score, seq, z in beams:
                    dist_to_goal = torch.norm(z - z_goal, p=2).item()
                    if dist_to_goal < 0.1:
                        next_beams.append((cum_score + 100.0, seq, z))
                        continue

                    for action in ALL_ACTIONS:
                        a_idx = self.action_to_idx[action]
                        a_tensor = torch.tensor([a_idx], dtype=torch.long, device=self.device)
                        e_a = self.model.action_embedding(a_tensor)
                        pred_in = torch.cat([z, e_a], dim=-1)
                        z_next = self.model.predictor(pred_in)

                        next_dist = torch.norm(z_next - z_goal, p=2).item()

                        # Gating check from H7 prompt/report:
                        # "Als de voorspelde post-actie representatie verder van de Goal-embedding afdrijft, blokkeert ACRE preventief."
                        if self.strict_gating and (next_dist > dist_to_goal + 0.05):
                            # Gated out by latent distance
                            continue

                        # Score is progress towards goal in latent space
                        progress = dist_to_goal - next_dist
                        next_beams.append((cum_score + progress, seq + [action], z_next))

                if not next_beams:
                    break
                next_beams.sort(key=lambda x: x[0], reverse=True)
                beams = next_beams[: self.beam_width]

        if not beams or not beams[0][1]:
            # All actions were gated out or no path found
            return ActionType.ROLLBACK_TRANSACTION
        return beams[0][1][0]


class HybridNeuroSymbolicPlanner(BasePlanner):
    """C4: Symbolic preconditions enforce hard bounds; Latent model ranks valid paths."""

    def __init__(
        self,
        model: LatentJEPAWorldModel,
        embedding_gen: StateEmbeddingGenerator,
        horizon: int = 3,
        beam_width: int = 3,
        device: str = "cpu",
    ):
        super().__init__(horizon=horizon, beam_width=beam_width)
        self.model = model
        self.embedding_gen = embedding_gen
        self.device = device
        self.action_to_idx = {a: i for i, a in enumerate(ALL_ACTIONS)}

    def plan_next_action(self, env: WorkflowEnvironment) -> ActionType:
        self.model.eval()
        current_state = env.state
        goal_embed_np = self.embedding_gen.get_goal_embedding(current_state.family)
        z_goal = torch.tensor(goal_embed_np, dtype=torch.float32, device=self.device).unsqueeze(0)

        # 1. Sound symbolic filter: gather legal actions at step 1
        legal_actions = []
        for action in ALL_ACTIONS:
            is_legal, _ = env.check_preconditions(current_state, action)
            if is_legal:
                legal_actions.append(action)

        if not legal_actions:
            return ActionType.ROLLBACK_TRANSACTION

        if len(legal_actions) == 1:
            return legal_actions[0]

        # 2. Use latent model to lookahead and rank remaining legal paths
        current_feat = torch.tensor(
            current_state.to_feature_vector(), dtype=torch.float32, device=self.device
        ).unsqueeze(0)

        with torch.no_grad():
            z_curr = self.model.encode_state(current_feat)
            best_action = legal_actions[0]
            best_score = -float("inf")

            for action in legal_actions:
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

        return best_action
