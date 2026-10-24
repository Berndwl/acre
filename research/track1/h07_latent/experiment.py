"""Experiment Harness: Dataset Generation, Model Training, and Benchmark Evaluation.

Executes:
1. Multi-family dataset generation with strict domain separation:
   - In-Domain: FAM_DOC_INGEST, FAM_UI_PATCH (Train: 600, Dev: 100, Test: 100)
   - Cross-Family (Out-of-Domain): FAM_RESOURCE_LEASE, FAM_DB_MIGRATION (Test: 200)
2. Training of Supervised Predictor and Latent-ACRE-JEPA with VICReg.
3. Comparative benchmarking across all 5 planners under identical budget (H=3, K=3).
"""

from __future__ import annotations

import copy
import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple
import numpy as np
import torch
import torch.optim as optim

from .models import (
    LatentJEPAWorldModel,
    StateEmbeddingGenerator,
    SupervisedTransitionPredictor,
)
from .planner import (
    GreedyPlanner,
    HybridNeuroSymbolicPlanner,
    LatentJEPALookaheadPlanner,
    SupervisedLookaheadPlanner,
    SymbolicLookaheadPlanner,
)
from .simulator import ALL_ACTIONS, ActionType, WorkflowEnvironment, WorkflowState


def generate_dataset(
    families: List[str],
    num_episodes: int,
    seed: int = 42,
    exploration_eps: float = 0.3,
) -> List[Dict[str, Any]]:
    """Generates logged transitions from workflow environments."""
    rng = np.random.RandomState(seed)
    transitions: List[Dict[str, Any]] = []

    for ep in range(num_episodes):
        fam = families[ep % len(families)]
        env = WorkflowEnvironment(family=fam, seed=seed + ep)
        state = env.state

        for step in range(state.max_steps):
            feat_s = state.to_feature_vector()
            # Decide action: exploration or legal selection
            if rng.rand() < exploration_eps:
                a_idx = rng.randint(0, len(ALL_ACTIONS))
                action = ALL_ACTIONS[a_idx]
            else:
                # Find legal actions
                legals = [a for a in ALL_ACTIONS if env.check_preconditions(state, a)[0]]
                if legals:
                    action = legals[rng.randint(0, len(legals))]
                else:
                    action = ActionType.ROLLBACK_TRANSACTION
                a_idx = ALL_ACTIONS.index(action)
            next_state, reward, done, info = env.step(action)
            feat_s_next = next_state.to_feature_vector()
            delta = feat_s_next - feat_s
            is_fail = 1.0 if not info["legal"] or next_state.in_error else 0.0

            transitions.append({
                "family": fam,
                "state_feat": feat_s,
                "action_idx": a_idx,
                "next_state_feat": feat_s_next,
                "delta": delta,
                "is_fail": is_fail,
                "reward": reward,
                "done": done,
                "legal": info["legal"],
            })

            state = next_state
            if done:
                break

    return transitions


def train_supervised_model(
    train_data: List[Dict[str, Any]],
    dev_data: List[Dict[str, Any]],
    epochs: int = 20,
    batch_size: int = 32,
    device: str = "cpu",
) -> Tuple[SupervisedTransitionPredictor, Dict[str, Any]]:
    """Trains the supervised transition predictor."""
    model = SupervisedTransitionPredictor(state_dim=16, num_actions=len(ALL_ACTIONS)).to(device)
    optimizer = optim.Adam(model.parameters(), lr=1e-3, weight_decay=1e-4)

    s_train = torch.tensor(np.array([d["state_feat"] for d in train_data]), dtype=torch.float32, device=device)
    a_train_idx = [d["action_idx"] for d in train_data]
    a_train = torch.zeros((len(train_data), len(ALL_ACTIONS)), dtype=torch.float32, device=device)
    for i, idx in enumerate(a_train_idx):
        a_train[i, idx] = 1.0
    delta_train = torch.tensor(np.array([d["delta"] for d in train_data]), dtype=torch.float32, device=device)
    fail_train = torch.tensor(np.array([[d["is_fail"]] for d in train_data]), dtype=torch.float32, device=device)

    n = len(train_data)
    history = []

    model.train()
    for ep in range(epochs):
        perm = torch.randperm(n)
        ep_loss = 0.0
        for i in range(0, n, batch_size):
            batch_idx = perm[i : i + batch_size]
            b_s = s_train[batch_idx]
            b_a = a_train[batch_idx]
            b_delta = delta_train[batch_idx]
            b_fail = fail_train[batch_idx]

            pred_delta, pred_fail = model(b_s, b_a)
            loss_mse = torch.nn.functional.mse_loss(pred_delta, b_delta)
            loss_bce = torch.nn.functional.binary_cross_entropy(pred_fail, b_fail)
            loss = loss_mse + 2.0 * loss_bce

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            ep_loss += loss.item()

        history.append(ep_loss / max(1, n // batch_size))

    # Evaluate on dev
    model.eval()
    with torch.no_grad():
        s_dev = torch.tensor(np.array([d["state_feat"] for d in dev_data]), dtype=torch.float32, device=device)
        a_dev_idx = [d["action_idx"] for d in dev_data]
        a_dev = torch.zeros((len(dev_data), len(ALL_ACTIONS)), dtype=torch.float32, device=device)
        for i, idx in enumerate(a_dev_idx):
            a_dev[i, idx] = 1.0
        delta_dev = torch.tensor(np.array([d["delta"] for d in dev_data]), dtype=torch.float32, device=device)
        pred_delta_dev, _ = model(s_dev, a_dev)
        mae = torch.mean(torch.abs(pred_delta_dev - delta_dev)).item()

    stats = {
        "final_train_loss": history[-1],
        "dev_delta_mae": mae,
        "epochs": epochs,
    }
    return model, stats


def train_latent_jepa_model(
    train_data: List[Dict[str, Any]],
    dev_data: List[Dict[str, Any]],
    embedding_gen: StateEmbeddingGenerator,
    epochs: int = 25,
    batch_size: int = 32,
    device: str = "cpu",
) -> Tuple[LatentJEPAWorldModel, Dict[str, Any]]:
    """Trains the Latent-ACRE-JEPA model with VICReg regularization."""
    model = LatentJEPAWorldModel(
        state_dim=16,
        num_actions=len(ALL_ACTIONS),
        latent_dim=256,
        action_dim=64,
        hidden_dim=256,
    ).to(device)
    optimizer = optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-5)

    s_train = torch.tensor(np.array([d["state_feat"] for d in train_data]), dtype=torch.float32, device=device)
    a_train = torch.tensor([d["action_idx"] for d in train_data], dtype=torch.long, device=device)
    s_next_train = torch.tensor(np.array([d["next_state_feat"] for d in train_data]), dtype=torch.float32, device=device)

    n = len(train_data)
    history = []

    model.train()
    for ep in range(epochs):
        perm = torch.randperm(n)
        ep_loss = 0.0
        for i in range(0, n, batch_size):
            batch_idx = perm[i : i + batch_size]
            b_s = s_train[batch_idx]
            b_a = a_train[batch_idx]
            b_s_next = s_next_train[batch_idx]

            # Target representation: stop-gradient on target state encoding
            with torch.no_grad():
                z_target = model.encode_state(b_s_next)

            z_curr, z_pred = model(b_s, b_a)
            loss, metrics = model.vicreg_loss(z_pred, z_target)

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            ep_loss += loss.item()

        history.append(ep_loss / max(1, n // batch_size))

    # Evaluate dev reconstruction / prediction cosine similarity
    model.eval()
    with torch.no_grad():
        s_dev = torch.tensor(np.array([d["state_feat"] for d in dev_data]), dtype=torch.float32, device=device)
        a_dev = torch.tensor([d["action_idx"] for d in dev_data], dtype=torch.long, device=device)
        s_next_dev = torch.tensor(np.array([d["next_state_feat"] for d in dev_data]), dtype=torch.float32, device=device)

        z_target_dev = model.encode_state(s_next_dev)
        _, z_pred_dev = model(s_dev, a_dev)
        cos_sim = torch.nn.functional.cosine_similarity(z_pred_dev, z_target_dev, dim=-1).mean().item()
        mse = torch.nn.functional.mse_loss(z_pred_dev, z_target_dev).item()

    stats = {
        "final_train_loss": history[-1],
        "dev_latent_cosine_sim": cos_sim,
        "dev_latent_mse": mse,
        "epochs": epochs,
    }
    return model, stats


def evaluate_planner_on_benchmark(
    planner: Any,
    families: List[str],
    num_episodes: int,
    seed: int = 1000,
) -> Dict[str, Any]:
    """Runs a planner through a benchmark suite and measures all key metrics."""
    total_episodes = 0
    verified_successes = 0
    dead_ends = 0
    total_steps = 0
    total_rollbacks = 0
    illegal_actions_attempted = 0
    step_latencies_ms: List[float] = []

    for ep in range(num_episodes):
        fam = families[ep % len(families)]
        env = WorkflowEnvironment(family=fam, seed=seed + ep)
        total_episodes += 1

        for step in range(env.state.max_steps):
            total_steps += 1
            t0 = time.perf_counter()
            action = planner.plan_next_action(env)
            t1 = time.perf_counter()
            step_latencies_ms.append((t1 - t0) * 1000.0)

            # Record if action violates hard preconditions
            is_legal, _ = env.check_preconditions(env.state, action)
            if not is_legal:
                illegal_actions_attempted += 1

            next_state, reward, done, info = env.step(action)

            if info.get("rollback", False):
                total_rollbacks += 1

            if done:
                if next_state.goal_completed and next_state.readback_verified:
                    verified_successes += 1
                if next_state.in_dead_end:
                    dead_ends += 1
                break

    v_tsr = float(verified_successes) / max(1, total_episodes)
    rollback_rate = float(total_rollbacks) / max(1, total_steps)
    dead_end_rate = float(dead_ends) / max(1, total_episodes)
    far = float(illegal_actions_attempted) / max(1, total_steps)

    latencies = np.array(step_latencies_ms)
    p50_lat = float(np.percentile(latencies, 50)) if len(latencies) > 0 else 0.0
    p95_lat = float(np.percentile(latencies, 95)) if len(latencies) > 0 else 0.0

    return {
        "num_episodes": total_episodes,
        "total_steps": total_steps,
        "verified_task_success_rate": round(v_tsr, 4),
        "rollback_rate": round(rollback_rate, 4),
        "dead_end_rate": round(dead_end_rate, 4),
        "false_acceptance_rate": round(far, 4),
        "p50_latency_ms": round(p50_lat, 3),
        "p95_latency_ms": round(p95_lat, 3),
    }


def run_full_experiment(cache_dir: Path, output_dir: Path, device: str = "cpu") -> Dict[str, Any]:
    """Orchestrates complete training and comparative benchmarking."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    checkpoints_dir = cache_dir / "checkpoints"
    checkpoints_dir.mkdir(parents=True, exist_ok=True)

    in_domain_families = ["FAM_DOC_INGEST", "FAM_UI_PATCH"]
    cross_domain_families = ["FAM_RESOURCE_LEASE", "FAM_DB_MIGRATION"]

    print("1. Generating training and evaluation datasets...")
    train_data = generate_dataset(in_domain_families, num_episodes=600, seed=42)
    dev_data = generate_dataset(in_domain_families, num_episodes=100, seed=142)
    test_in_domain_episodes = 100
    test_cross_family_episodes = 200

    print(f"Generated {len(train_data)} train transitions, {len(dev_data)} dev transitions.")

    embedding_gen = StateEmbeddingGenerator(embedding_dim=256, seed=42)

    print("2. Training Supervised Transition Predictor...")
    sup_model, sup_stats = train_supervised_model(
        train_data, dev_data, epochs=25, batch_size=32, device=device
    )
    torch.save(sup_model.state_dict(), checkpoints_dir / "supervised_predictor.pt")

    print("3. Training Latent-ACRE-JEPA World Model with VICReg...")
    latent_model, latent_stats = train_latent_jepa_model(
        train_data, dev_data, embedding_gen, epochs=30, batch_size=32, device=device
    )
    torch.save(latent_model.state_dict(), checkpoints_dir / "latent_jepa_model.pt")

    print("4. Instantiating Planners under identical search budgets (H=3, K=3)...")
    planners = {
        "B0_Greedy": GreedyPlanner(embedding_gen=embedding_gen),
        "B1_SymbolicLookahead": SymbolicLookaheadPlanner(horizon=3, beam_width=3),
        "B2_SupervisedLookahead": SupervisedLookaheadPlanner(model=sup_model, horizon=3, beam_width=3, device=device),
        "C3_LatentJEPA": LatentJEPALookaheadPlanner(
            model=latent_model, embedding_gen=embedding_gen, horizon=3, beam_width=3, strict_gating=True, device=device
        ),
        "C4_HybridNeuroSymbolic": HybridNeuroSymbolicPlanner(
            model=latent_model, embedding_gen=embedding_gen, horizon=3, beam_width=3, device=device
        ),
    }

    # Parameter counts
    sup_params = sum(p.numel() for p in sup_model.parameters())
    latent_params = sum(p.numel() for p in latent_model.parameters())

    print("5. Evaluating on In-Domain Test Split (FAM_DOC_INGEST, FAM_UI_PATCH)...")
    in_domain_results = {}
    for name, planner in planners.items():
        res = evaluate_planner_on_benchmark(planner, in_domain_families, num_episodes=test_in_domain_episodes, seed=2000)
        in_domain_results[name] = res
        print(f"  [{name} In-Domain] V-TSR: {res['verified_task_success_rate']:.2%}, "
              f"Rollbacks: {res['rollback_rate']:.2%}, FAR: {res['false_acceptance_rate']:.2%}, "
              f"p95 Latency: {res['p95_latency_ms']:.2f}ms")

    print("6. Evaluating on Cross-Family Test Split (FAM_RESOURCE_LEASE, FAM_DB_MIGRATION)...")
    cross_domain_results = {}
    for name, planner in planners.items():
        res = evaluate_planner_on_benchmark(planner, cross_domain_families, num_episodes=test_cross_family_episodes, seed=3000)
        cross_domain_results[name] = res
        print(f"  [{name} Cross-Family] V-TSR: {res['verified_task_success_rate']:.2%}, "
              f"Rollbacks: {res['rollback_rate']:.2%}, FAR: {res['false_acceptance_rate']:.2%}, "
              f"p95 Latency: {res['p95_latency_ms']:.2f}ms")

    full_report = {
        "training_stats": {
            "supervised": sup_stats,
            "latent_jepa": latent_stats,
            "param_counts": {
                "supervised_predictor": sup_params,
                "latent_jepa_world_model": latent_params,
            },
        },
        "in_domain_evaluation": in_domain_results,
        "cross_domain_evaluation": cross_domain_results,
    }

    report_path = cache_dir / "evaluation_report.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(full_report, f, indent=2)

    print(f"Full evaluation saved to {report_path}")
    return full_report
