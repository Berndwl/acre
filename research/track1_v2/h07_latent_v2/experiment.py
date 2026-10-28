"""Experiment Pipeline: Diagnostics, Multi-Seed Training, and Paired Statistical Evaluation.

Features:
- High teacher coverage replay buffer generation.
- Pre-flight diagnostic checks (overfit proof, collapse check, detour audit).
- 5 independent training seeds (101, 102, 103, 104, 105).
- Paired bootstrap 95% confidence intervals across episodes.
- Comprehensive metrics logging to metrics.json and split-manifest.json.
"""

from __future__ import annotations

import copy
import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple
import numpy as np
import scipy.stats as stats
import torch
import torch.optim as optim

from .diagnostics import (
    audit_goal_distance_monotonicity,
    audit_teacher_coverage,
    run_one_step_prediction_test,
    run_overfit_test,
)
from .models import LatentJEPAWorldModel, SupervisedStatePredictor
from .planner import (
    Ablation_UnguardedLatent,
    B0_ReactiveRules,
    B1_OracleSymbolic,
    B1_PartialSymbolic,
    B2_SupervisedGuarded,
    C3_LatentGuarded,
    C4_HybridRanking,
)
from .simulator import ALL_ACTIONS, ActionType, WorkflowEnvironment, WorkflowState


def generate_replay_dataset(
    families: List[str],
    num_episodes: int,
    seed: int = 42,
    teacher_ratio: float = 0.6,
) -> Tuple[List[Dict[str, Any]], List[List[Dict[str, Any]]]]:
    """Generates replay buffer with high teacher demonstration coverage."""
    rng = np.random.RandomState(seed)
    flat_transitions: List[Dict[str, Any]] = []
    episode_trajectories: List[List[Dict[str, Any]]] = []
    oracle_planner = B1_OracleSymbolic()

    for ep in range(num_episodes):
        fam = families[ep % len(families)]
        env = WorkflowEnvironment(family=fam, seed=seed + ep)
        ep_id = f"ep_{fam}_{ep}"
        ep_transitions = []

        is_teacher = (rng.rand() < teacher_ratio)

        for step in range(env.state.max_steps):
            feat_s = env.state.to_feature_vector()

            if is_teacher:
                # Use oracle planner for high-quality teacher demonstration
                plan_res = oracle_planner.plan_next_action(env)
                action = plan_res.action
            else:
                # Exploratory: mixture of legal and exploratory actions
                legals = [a for a in ALL_ACTIONS if env.check_preconditions(env.state, a)[0]]
                if rng.rand() < 0.25 or not legals:
                    action = ALL_ACTIONS[rng.randint(0, len(ALL_ACTIONS))]
                else:
                    action = legals[rng.randint(0, len(legals))]

            a_idx = ALL_ACTIONS.index(action)
            is_legal_pre, reason_pre = env.check_preconditions(env.state, action)
            next_state, reward, done, info = env.step(action)
            feat_s_next = next_state.to_feature_vector()
            delta = feat_s_next - feat_s

            tr = {
                "episode_id": ep_id,
                "family": fam,
                "step": step,
                "state_feat": feat_s,
                "action_idx": a_idx,
                "next_state_feat": feat_s_next,
                "delta": delta,
                "is_fail": 1.0 if not info["legal"] or next_state.in_error else 0.0,
                "reward": reward,
                "done": done,
                "legal": info["legal"],
                "verified": info["verified"],
                "semantic_success": info["semantic_success"],
            }
            ep_transitions.append(tr)
            flat_transitions.append(tr)

            if done:
                break

        episode_trajectories.append(ep_transitions)

    return flat_transitions, episode_trajectories


def train_models_for_seed(
    train_data: List[Dict[str, Any]],
    dev_data: List[Dict[str, Any]],
    seed: int,
    epochs: int = 25,
    device: str = "cpu",
) -> Tuple[SupervisedStatePredictor, LatentJEPAWorldModel, Dict[str, Any]]:
    """Trains both Supervised predictor and Latent-JEPA model for one seed."""
    torch.manual_seed(seed)
    np.random.seed(seed)

    # 1. Supervised Model
    sup_model = SupervisedStatePredictor(state_dim=18, num_actions=len(ALL_ACTIONS)).to(device)
    sup_opt = optim.Adam(sup_model.parameters(), lr=1e-3, weight_decay=1e-4)

    s_train = torch.tensor(np.array([d["state_feat"] for d in train_data]), dtype=torch.float32, device=device)
    a_train_idx = [d["action_idx"] for d in train_data]
    a_train = torch.zeros((len(train_data), len(ALL_ACTIONS)), dtype=torch.float32, device=device)
    for i, idx in enumerate(a_train_idx): a_train[i, idx] = 1.0
    delta_train = torch.tensor(np.array([d["delta"] for d in train_data]), dtype=torch.float32, device=device)
    fail_train = torch.tensor(np.array([[d["is_fail"]] for d in train_data]), dtype=torch.float32, device=device)

    n = len(train_data)
    batch_size = 32

    sup_model.train()
    for ep in range(epochs):
        perm = torch.randperm(n)
        for i in range(0, n, batch_size):
            b_idx = perm[i : i + batch_size]
            b_s, b_a, b_delta, b_fail = s_train[b_idx], a_train[b_idx], delta_train[b_idx], fail_train[b_idx]
            p_delta, p_fail = sup_model(b_s, b_a)
            loss = torch.nn.functional.mse_loss(p_delta, b_delta) + 2.0 * torch.nn.functional.binary_cross_entropy(p_fail, b_fail)
            sup_opt.zero_grad()
            loss.backward()
            sup_opt.step()

    # 2. Latent JEPA World Model
    latent_model = LatentJEPAWorldModel(state_dim=18, num_actions=len(ALL_ACTIONS), latent_dim=256, hidden_dim=256).to(device)
    latent_opt = optim.AdamW(latent_model.parameters(), lr=1e-3, weight_decay=1e-5)
    a_idx_train = torch.tensor([d["action_idx"] for d in train_data], dtype=torch.long, device=device)
    s_next_train = torch.tensor(np.array([d["next_state_feat"] for d in train_data]), dtype=torch.float32, device=device)

    latent_model.train()
    for ep in range(epochs):
        perm = torch.randperm(n)
        for i in range(0, n, batch_size):
            b_idx = perm[i : i + batch_size]
            b_s = s_train[b_idx]
            b_a = a_idx_train[b_idx]
            b_s_next = s_next_train[b_idx]

            with torch.no_grad():
                z_target = latent_model.encode_state(b_s_next)

            z_curr, z_pred = latent_model(b_s, b_a)
            loss, _ = latent_model.vicreg_loss(z_pred, z_target)
            latent_opt.zero_grad()
            loss.backward()
            latent_opt.step()

    one_step_stats = run_one_step_prediction_test(latent_model, dev_data, device=device)
    return sup_model, latent_model, one_step_stats


def evaluate_planner_episodes(
    planner: Any,
    families: List[str],
    num_episodes: int,
    base_seed: int = 5000,
) -> Dict[str, Any]:
    """Runs planner across evaluation episodes and collects per-episode and aggregate metrics."""
    episode_successes: List[int] = []
    episode_semantic_successes: List[int] = []
    episode_dead_ends: List[int] = []
    total_steps = 0
    total_rollbacks = 0
    invalid_proposals = 0
    executed_invalids = 0
    total_expansions = 0
    latencies_ms: List[float] = []

    for ep in range(num_episodes):
        fam = families[ep % len(families)]
        env = WorkflowEnvironment(family=fam, seed=base_seed + ep)
        ep_success = 0
        ep_semantic = 0
        ep_dead_end = 0

        for step in range(env.state.max_steps):
            total_steps += 1
            t0 = time.perf_counter()
            plan_res = planner.plan_next_action(env)
            t1 = time.perf_counter()
            latencies_ms.append((t1 - t0) * 1000.0)

            total_expansions += plan_res.expansions
            if plan_res.was_invalid_proposed:
                invalid_proposals += 1

            # Check if action executed is legal
            is_legal, _ = env.check_preconditions(env.state, plan_res.action)
            if not is_legal:
                executed_invalids += 1

            next_state, reward, done, info = env.step(plan_res.action)
            if info["rollback"]:
                total_rollbacks += 1

            if done:
                if next_state.goal_completed and next_state.readback_verified:
                    ep_success = 1
                if info.get("semantic_success", False):
                    ep_semantic = 1
                if next_state.in_dead_end:
                    ep_dead_end = 1
                break

        episode_successes.append(ep_success)
        episode_semantic_successes.append(ep_semantic)
        episode_dead_ends.append(ep_dead_end)

    v_tsr = float(np.mean(episode_successes))
    sem_sr = float(np.mean(episode_semantic_successes))
    dead_end_rate = float(np.mean(episode_dead_ends))
    rollback_rate = float(total_rollbacks) / max(1, total_steps)
    invalid_proposal_rate = float(invalid_proposals) / max(1, total_steps)
    executed_far = float(executed_invalids) / max(1, total_steps)
    mean_expansions = float(total_expansions) / max(1, total_steps)

    lat_arr = np.array(latencies_ms)
    p50_lat = float(np.percentile(lat_arr, 50)) if len(lat_arr) > 0 else 0.0
    p95_lat = float(np.percentile(lat_arr, 95)) if len(lat_arr) > 0 else 0.0

    return {
        "num_episodes": num_episodes,
        "total_steps": total_steps,
        "verified_task_success_rate": round(v_tsr, 4),
        "semantic_success_rate": round(sem_sr, 4),
        "rollback_rate": round(rollback_rate, 4),
        "dead_end_rate": round(dead_end_rate, 4),
        "invalid_proposal_rate": round(invalid_proposal_rate, 4),
        "false_acceptance_rate": round(executed_far, 4),
        "mean_expansions_per_step": round(mean_expansions, 2),
        "p50_latency_ms": round(p50_lat, 3),
        "p95_latency_ms": round(p95_lat, 3),
        "episode_success_vector": episode_successes,
    }


def compute_bootstrap_ci(vec_a: List[int], vec_b: List[int], n_boot: int = 1000, seed: int = 42) -> Tuple[float, float, float]:
    """Computes paired bootstrap 95% confidence interval for mean(vec_a) - mean(vec_b)."""
    rng = np.random.RandomState(seed)
    diff = np.array(vec_a) - np.array(vec_b)
    obs_diff = float(np.mean(diff))
    n = len(diff)
    if n == 0:
        return obs_diff, obs_diff, obs_diff

    boot_diffs = []
    for _ in range(n_boot):
        sample = rng.choice(diff, size=n, replace=True)
        boot_diffs.append(np.mean(sample))

    ci_lower = float(np.percentile(boot_diffs, 2.5))
    ci_upper = float(np.percentile(boot_diffs, 97.5))
    return round(obs_diff, 4), round(ci_lower, 4), round(ci_upper, 4)


def run_v2_experiment(cache_dir: Path, output_dir: Path, device: str = "cpu") -> Dict[str, Any]:
    """Coordinates full v2 research experiment."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    checkpoints_dir = cache_dir / "checkpoints"
    checkpoints_dir.mkdir(parents=True, exist_ok=True)

    in_domain_families = ["FAM_DOC_INGEST", "FAM_UI_PATCH", "FAM_DETOUR_RESOURCE"]
    cross_domain_families = ["FAM_RESOURCE_LEASE", "FAM_DB_MIGRATION"]

    print("=== Step 1: Generating Replay Datasets & Split Manifest ===")
    train_data, train_episodes = generate_replay_dataset(in_domain_families, num_episodes=600, seed=42)
    dev_data, dev_episodes = generate_replay_dataset(in_domain_families, num_episodes=120, seed=142)
    test_in_episodes = 120
    test_cross_episodes = 160

    split_manifest = {
        "train_sessions": 600,
        "dev_sessions": 120,
        "test_in_domain_sessions": test_in_episodes,
        "test_cross_family_sessions": test_cross_episodes,
        "in_domain_families": in_domain_families,
        "cross_domain_families": cross_domain_families,
        "total_train_transitions": len(train_data),
        "total_dev_transitions": len(dev_data),
    }
    with open(output_dir / "split-manifest.json", "w", encoding="utf-8") as f:
        json.dump(split_manifest, f, indent=2)

    print("=== Step 2: Pre-Flight Diagnostics & Learnability Checks ===")
    teacher_audit = audit_teacher_coverage(train_data)
    print(f"  Teacher coverage: {teacher_audit['teacher_success_rate']:.2%} complete verified successes")

    # Overfit test on 10 fixed trajectories
    overfit_sample = [ep for ep in train_episodes if ep and ep[-1].get("semantic_success", False)][:10]
    overfit_result = run_overfit_test(overfit_sample, device=device, epochs=60)
    print(f"  Overfit test passed: {overfit_result['overfit_passed']} (MSE: {overfit_result['final_mse']}, CosSim: {overfit_result['final_cosine_similarity']})")

    # Initial model for detour audit
    init_latent = LatentJEPAWorldModel(state_dim=18, num_actions=len(ALL_ACTIONS), latent_dim=256).to(device)
    detour_audit = audit_goal_distance_monotonicity(init_latent, device=device)
    print(f"  Detour increases goal distance: {detour_audit['detour_temporarily_increases_distance']}")

    diagnostics_report = {
        "teacher_audit": teacher_audit,
        "overfit_test": overfit_result,
        "detour_audit": detour_audit,
    }

    print("=== Step 3: Multi-Seed Training (5 Seeds: 101..105) ===")
    seeds = [101, 102, 103, 104, 105]
    seed_models = {}
    for s in seeds:
        print(f"  Training models for seed {s}...")
        sup_m, lat_m, one_step = train_models_for_seed(train_data, dev_data, seed=s, epochs=25, device=device)
        seed_models[s] = {"supervised": sup_m, "latent": lat_m, "one_step": one_step}

    # Save representative checkpoints
    torch.save(seed_models[101]["supervised"].state_dict(), checkpoints_dir / "supervised_seed101.pt")
    torch.save(seed_models[101]["latent"].state_dict(), checkpoints_dir / "latent_jepa_seed101.pt")

    print("=== Step 4: Comparative Benchmarking Across All Planners ===")
    # Evaluates across seeds and pools episode vectors
    benchmark_results: Dict[str, Any] = {"in_domain": {}, "cross_domain": {}}

    planner_names = [
        "B0_ReactiveRules",
        "B1_PartialSymbolic",
        "B1_OracleSymbolic",
        "B2_SupervisedGuarded",
        "C3_LatentGuarded",
        "C4_HybridRanking",
        "Ablation_UnguardedLatent",
    ]

    for domain_key, fams, n_eps in [
        ("in_domain", in_domain_families, test_in_episodes),
        ("cross_domain", cross_domain_families, test_cross_episodes),
    ]:
        print(f"  Evaluating {domain_key} ({fams})...")
        for p_name in planner_names:
            seed_runs = []
            for s in seeds:
                if p_name == "B0_ReactiveRules":
                    planner = B0_ReactiveRules()
                elif p_name == "B1_PartialSymbolic":
                    planner = B1_PartialSymbolic()
                elif p_name == "B1_OracleSymbolic":
                    planner = B1_OracleSymbolic()
                elif p_name == "B2_SupervisedGuarded":
                    planner = B2_SupervisedGuarded(seed_models[s]["supervised"], device=device)
                elif p_name == "C3_LatentGuarded":
                    planner = C3_LatentGuarded(seed_models[s]["latent"], device=device)
                elif p_name == "C4_HybridRanking":
                    planner = C4_HybridRanking(seed_models[s]["latent"], device=device)
                elif p_name == "Ablation_UnguardedLatent":
                    planner = Ablation_UnguardedLatent(seed_models[s]["latent"], device=device)

                res = evaluate_planner_episodes(planner, fams, num_episodes=n_eps, base_seed=s * 10)
                seed_runs.append(res)

            # Average metrics across the 5 seeds
            mean_vtsr = round(float(np.mean([r["verified_task_success_rate"] for r in seed_runs])), 4)
            mean_sem = round(float(np.mean([r["semantic_success_rate"] for r in seed_runs])), 4)
            mean_rb = round(float(np.mean([r["rollback_rate"] for r in seed_runs])), 4)
            mean_de = round(float(np.mean([r["dead_end_rate"] for r in seed_runs])), 4)
            mean_inv_prop = round(float(np.mean([r["invalid_proposal_rate"] for r in seed_runs])), 4)
            mean_far = round(float(np.mean([r["false_acceptance_rate"] for r in seed_runs])), 4)
            mean_exp = round(float(np.mean([r["mean_expansions_per_step"] for r in seed_runs])), 2)
            p95_lat = round(float(np.mean([r["p95_latency_ms"] for r in seed_runs])), 3)

            # Pool success vectors for bootstrap
            pooled_success = [val for r in seed_runs for val in r["episode_success_vector"]]

            benchmark_results[domain_key][p_name] = {
                "num_episodes": n_eps,
                "verified_task_success_rate": mean_vtsr,
                "semantic_success_rate": mean_sem,
                "rollback_rate": mean_rb,
                "dead_end_rate": mean_de,
                "invalid_proposal_rate": mean_inv_prop,
                "false_acceptance_rate": mean_far,
                "mean_expansions_per_step": mean_exp,
                "p95_latency_ms": p95_lat,
                "pooled_success": pooled_success,
            }
            print(f"    [{p_name} | {domain_key}] V-TSR: {mean_vtsr:.2%}, FAR: {mean_far:.2%}, p95: {p95_lat:.2f}ms")

    print("=== Step 5: Computing Paired 95% Confidence Intervals ===")
    ci_comparisons = {}
    for domain_key in ["in_domain", "cross_domain"]:
        baseline_vec = benchmark_results[domain_key]["B1_PartialSymbolic"]["pooled_success"]
        ci_comparisons[domain_key] = {}
        for target_name in ["B0_ReactiveRules", "B1_OracleSymbolic", "B2_SupervisedGuarded", "C3_LatentGuarded", "C4_HybridRanking"]:
            target_vec = benchmark_results[domain_key][target_name]["pooled_success"]
            diff, ci_l, ci_u = compute_bootstrap_ci(target_vec, baseline_vec)
            ci_comparisons[domain_key][f"{target_name}_vs_B1_PartialSymbolic"] = {
                "observed_diff": diff,
                "ci_95_lower": ci_l,
                "ci_95_upper": ci_u,
            }
            print(f"  {domain_key} {target_name} vs B1_Partial: diff={diff:+.4f} (95% CI: [{ci_l:+.4f}, {ci_u:+.4f}])")

    # Clean pooled vectors before writing JSON
    clean_benchmark_results = copy.deepcopy(benchmark_results)
    for dom in clean_benchmark_results:
        for p in clean_benchmark_results[dom]:
            clean_benchmark_results[dom][p].pop("pooled_success", None)

    full_metrics = {
        "diagnostics": diagnostics_report,
        "benchmark_results": clean_benchmark_results,
        "paired_confidence_intervals": ci_comparisons,
    }

    with open(output_dir / "metrics.json", "w", encoding="utf-8") as f:
        json.dump(full_metrics, f, indent=2)

    return full_metrics
