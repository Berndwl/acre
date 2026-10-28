"""Diagnostics & Learnability Verification (Pre-Flight Checks for H7 v2).

Performs:
1. Teacher Coverage Audit: Verifies presence of complete verified trajectories in replay data.
2. Overfit Proof: Trains models on 10 fixed successful trajectories to prove learnability.
3. One-Step Prediction Test: Measures dev MAE, cosine similarity, and VICReg variance (collapse check).
4. Goal Distance Monotonicity Audit: Verifies whether goal distance is monotonic or breaks on detours.
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple
import numpy as np
import torch
import torch.nn.functional as F
import torch.optim as optim

from .models import LatentJEPAWorldModel, SupervisedStatePredictor
from .simulator import ALL_ACTIONS, ActionType, WorkflowEnvironment, WorkflowState


def audit_teacher_coverage(dataset: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Audits action distribution, complete trajectory success rate, and error transitions."""
    total_transitions = len(dataset)
    action_counts = {a.value: 0 for a in ALL_ACTIONS}
    episodes = set()
    successful_episodes = set()
    error_transitions = 0

    for item in dataset:
        ep_id = item["episode_id"]
        episodes.add(ep_id)
        action_name = ALL_ACTIONS[item["action_idx"]].value
        action_counts[action_name] = action_counts.get(action_name, 0) + 1
        if item["is_fail"]:
            error_transitions += 1
        if item["done"] and item.get("semantic_success", False) and item.get("verified", False):
            successful_episodes.add(ep_id)

    num_episodes = len(episodes)
    success_rate = len(successful_episodes) / max(1, num_episodes)

    return {
        "total_transitions": total_transitions,
        "total_episodes": num_episodes,
        "successful_episodes": len(successful_episodes),
        "teacher_success_rate": round(success_rate, 4),
        "error_transitions_pct": round(error_transitions / max(1, total_transitions), 4),
        "action_distribution": action_counts,
    }


def run_overfit_test(
    sample_episodes: List[List[Dict[str, Any]]],
    device: str = "cpu",
    epochs: int = 60,
) -> Dict[str, Any]:
    """Trains a model on 10 fixed trajectories to prove that the architecture can learn."""
    flat_data = [t for ep in sample_episodes for t in ep]
    n = len(flat_data)

    s_t = torch.tensor(np.array([d["state_feat"] for d in flat_data]), dtype=torch.float32, device=device)
    a_idx = torch.tensor([d["action_idx"] for d in flat_data], dtype=torch.long, device=device)
    s_next = torch.tensor(np.array([d["next_state_feat"] for d in flat_data]), dtype=torch.float32, device=device)

    model = LatentJEPAWorldModel(state_dim=18, num_actions=len(ALL_ACTIONS), latent_dim=256, hidden_dim=128).to(device)
    optimizer = optim.AdamW(model.parameters(), lr=3e-3, weight_decay=1e-5)

    model.train()
    history = []
    for ep in range(epochs):
        z_curr, z_pred = model(s_t, a_idx)
        with torch.no_grad():
            z_target = model.encode_state(s_next)

        loss, metrics = model.vicreg_loss(z_pred, z_target, sim_coeff=25.0, std_coeff=10.0, cov_coeff=1.0)
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
        history.append(loss.item())

    # Final evaluation on overfit set
    model.eval()
    with torch.no_grad():
        z_curr, z_pred = model(s_t, a_idx)
        z_target = model.encode_state(s_next)
        mse = F.mse_loss(z_pred, z_target).item()
        cos_sim = F.cosine_similarity(z_pred, z_target, dim=-1).mean().item()
        std_val = float(torch.sqrt(z_pred.var(dim=0) + 1e-4).mean().item())

    overfit_passed = (mse < 0.05) and (cos_sim > 0.95) and (std_val >= 0.2)

    return {
        "overfit_passed": overfit_passed,
        "final_loss": round(history[-1], 6),
        "final_mse": round(mse, 6),
        "final_cosine_similarity": round(cos_sim, 4),
        "latent_variance_std": round(std_val, 4),
        "epochs": epochs,
        "sample_trajectories_count": len(sample_episodes),
    }


def run_one_step_prediction_test(
    model: LatentJEPAWorldModel,
    dev_data: List[Dict[str, Any]],
    device: str = "cpu",
) -> Dict[str, Any]:
    """Measures one-step prediction error, cosine similarity, and collapse metrics on held-out dev data."""
    model.eval()
    s_dev = torch.tensor(np.array([d["state_feat"] for d in dev_data]), dtype=torch.float32, device=device)
    a_dev = torch.tensor([d["action_idx"] for d in dev_data], dtype=torch.long, device=device)
    s_next_dev = torch.tensor(np.array([d["next_state_feat"] for d in dev_data]), dtype=torch.float32, device=device)

    with torch.no_grad():
        z_curr, z_pred = model(s_dev, a_dev)
        z_target = model.encode_state(s_next_dev)
        mse = F.mse_loss(z_pred, z_target).item()
        cos_sim = F.cosine_similarity(z_pred, z_target, dim=-1).mean().item()
        std_val = float(torch.sqrt(z_pred.var(dim=0) + 1e-4).mean().item())

    collapse_detected = std_val < 0.2

    return {
        "dev_mse": round(mse, 6),
        "dev_cosine_similarity": round(cos_sim, 4),
        "mean_latent_std": round(std_val, 4),
        "collapse_detected": collapse_detected,
    }


def audit_goal_distance_monotonicity(
    model: LatentJEPAWorldModel,
    device: str = "cpu",
) -> Dict[str, Any]:
    """Tests if latent goal distance decreases monotonically on detour vs normal trajectories."""
    model.eval()
    # 1. Normal workflow (FAM_DOC_INGEST)
    env_normal = WorkflowEnvironment("FAM_DOC_INGEST", seed=100)
    normal_steps = [ActionType.VALIDATE_SCHEMA, ActionType.EXTRACT_SPANS, ActionType.ACQUIRE_LOCK, ActionType.EXECUTE_TRANSACTION]
    z_goal_normal = model.get_goal_latent("FAM_DOC_INGEST", device=device)

    normal_distances = []
    with torch.no_grad():
        f = torch.tensor(env_normal.state.to_feature_vector(), dtype=torch.float32, device=device).unsqueeze(0)
        normal_distances.append(float(torch.norm(model.encode_state(f) - z_goal_normal, p=2).item()))
        for act in normal_steps:
            env_normal.step(act)
            f = torch.tensor(env_normal.state.to_feature_vector(), dtype=torch.float32, device=device).unsqueeze(0)
            normal_distances.append(float(torch.norm(model.encode_state(f) - z_goal_normal, p=2).item()))

    # 2. Detour workflow (FAM_DETOUR_RESOURCE)
    env_detour = WorkflowEnvironment("FAM_DETOUR_RESOURCE", seed=100)
    detour_steps = [ActionType.CLEAR_DETOUR_BUFFER, ActionType.ACQUIRE_LOCK, ActionType.EXECUTE_TRANSACTION]
    z_goal_detour = model.get_goal_latent("FAM_DETOUR_RESOURCE", device=device)

    detour_distances = []
    with torch.no_grad():
        f = torch.tensor(env_detour.state.to_feature_vector(), dtype=torch.float32, device=device).unsqueeze(0)
        detour_distances.append(float(torch.norm(model.encode_state(f) - z_goal_detour, p=2).item()))
        for act in detour_steps:
            env_detour.step(act)
            f = torch.tensor(env_detour.state.to_feature_vector(), dtype=torch.float32, device=device).unsqueeze(0)
            detour_distances.append(float(torch.norm(model.encode_state(f) - z_goal_detour, p=2).item()))

    detour_increases_distance = any(detour_distances[i+1] > detour_distances[i] for i in range(len(detour_distances)-1))

    return {
        "normal_workflow_distances": [round(d, 4) for d in normal_distances],
        "detour_workflow_distances": [round(d, 4) for d in detour_distances],
        "detour_temporarily_increases_distance": detour_increases_distance,
    }
