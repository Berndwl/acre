"""Core models, calibrated risk control, and routing policies for H3 CEV-Router.

Implements:
1. Pre-decision feature extraction.
2. Execution Failure Head (P(V_exec = FAILED | X)).
3. Semantic Error Head (P(CORRECTS = 1 | X, V_exec = VERIFIED)).
4. Single-Score Baseline Head.
5. Doubly Robust / IPS loss for off-policy counterfactual learning with per-element reduction.
6. Empirical threshold calibration with finite-sample safe abstention.
7. Policy comparison runner with exact metric auditing across all autonomous commits.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, replace
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim

from .sqlite_env import IsolatedSQLiteEnvironment, TaskEpisode


def extract_features(episodes: List[TaskEpisode]) -> np.ndarray:
    """Extracts strictly pre-decision features X in R^9."""
    feats = []
    for ep in episodes:
        feats.append([
            ep.staleness_ticks / 10.0,
            ep.concurrency_level / 5.0,
            float(ep.idempotency_seen),
            ep.executor_error_prior,
            ep.semantic_confidence,
            ep.candidate_margin,
            ep.ood_distance / 2.0,
            ep.graph_conflict_count / 3.0,
            ep.prompt_ambiguity,
        ])
    return np.array(feats, dtype=np.float32)


class SimpleMLP(nn.Module):
    """Compact 2-layer MLP head (< 15k parameters, CPU inference < 0.2ms)."""

    def __init__(self, in_features: int = 9, hidden: int = 32):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_features, hidden),
            nn.ReLU(),
            nn.Linear(hidden, hidden),
            nn.ReLU(),
            nn.Linear(hidden, 1),
            nn.Sigmoid(),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x).squeeze(-1)


class LinearImputer(nn.Module):
    """Auxiliary imputation model m_hat(X) for Doubly Robust estimation."""

    def __init__(self, in_features: int = 9):
        super().__init__()
        self.linear = nn.Sequential(
            nn.Linear(in_features, 1),
            nn.Sigmoid(),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.linear(x).squeeze(-1)


def doubly_robust_bce_loss(
    r_hat: torch.Tensor,
    y: torch.Tensor,
    m_hat: torch.Tensor,
    observed_mask: torch.Tensor,
    propensities: torch.Tensor,
    epsilon: float = 0.05
) -> torch.Tensor:
    """Computes the Doubly Robust (DR) counterfactual loss for semantic error prediction:
    
    L_DR = mean( l_BCE(r_hat, m_hat) + [O / max(eps, p)] * (l_BCE(r_hat, y) - l_BCE(r_hat, m_hat)) )
    """
    eps = 1e-7
    r_hat = torch.clamp(r_hat, eps, 1.0 - eps)
    m_hat = torch.clamp(m_hat, eps, 1.0 - eps)

    # Imputation loss per item: l_BCE(r_hat, m_hat)
    loss_m = -(m_hat * torch.log(r_hat) + (1.0 - m_hat) * torch.log(1.0 - r_hat))

    # Observed target loss per item: l_BCE(r_hat, y)
    loss_y = -(y * torch.log(r_hat) + (1.0 - y) * torch.log(1.0 - r_hat))

    clipped_prop = torch.clamp(propensities, min=epsilon)
    weights = observed_mask / clipped_prop

    # Element-wise DR combination
    dr_loss_per_item = loss_m + weights * (loss_y - loss_m)
    return dr_loss_per_item.mean()


@dataclass
class RouterDecision:
    route: str  # 'AUTO_EXEC', 'REOBSERVE', 'ASK_REVIEW', 'LLM_FALLBACK', 'ABORT_NO_MODEL'
    r_exec: float
    r_sem: float
    r_single: float
    reasons: List[str]


@dataclass
class ConformalThresholds:
    lambda_exec: float = 0.35
    lambda_sem_low: float = -1.0  # Safe abstain by default
    lambda_sem_high: float = 0.55
    is_abstain: bool = False
    empirical_far_cal: float = 0.0


@dataclass
class SingleScoreThresholds:
    tau_low: float = -1.0  # Safe abstain by default
    tau_high: float = 0.55
    is_abstain: bool = False
    empirical_far_cal: float = 0.0


def calibrate_conformal_thresholds(
    cal_episodes: List[TaskEpisode],
    exec_head: SimpleMLP,
    sem_head: SimpleMLP,
    target_alpha: float = 0.02
) -> ConformalThresholds:
    """Calibrates thresholds on Calibration split with safe abstain fallback.
    
    Guarantees that if no threshold satisfies the empirical risk bound,
    the router returns a safe abstain state (lambda_sem_low = -1.0),
    preventing any unsafe autonomous execution.
    """
    X_cal = torch.from_numpy(extract_features(cal_episodes))
    exec_head.eval()
    sem_head.eval()

    with torch.no_grad():
        r_exec = exec_head(X_cal).numpy()
        r_sem = sem_head(X_cal).numpy()

    # Technical threshold: set lambda_exec so that >=90% of true technical errors are caught
    exec_fails = np.array([1 if ep.fault_mode in {"stale_write", "false_success"} else 0 for ep in cal_episodes])
    if exec_fails.sum() > 0:
        raw_thresh = float(np.quantile(r_exec[exec_fails == 1], 0.10))
        lambda_exec = max(0.15, min(0.50, raw_thresh))
    else:
        lambda_exec = 0.35

    # Discrete grid search for lambda_sem_low
    grid_low = np.linspace(0.01, 0.50, 50)
    best_low = -1.0
    best_far = 0.0
    found_valid = False

    for t_low in grid_low:
        auto_mask = []
        is_false_accept = []
        for i, ep in enumerate(cal_episodes):
            is_auto = (r_exec[i] <= lambda_exec) and (r_sem[i] <= t_low) and (ep.ood_distance <= 1.5)
            auto_mask.append(is_auto)
            is_bad = is_auto and (not ep.candidate_is_correct or ep.fault_mode in {"stale_write", "false_success"})
            is_false_accept.append(is_bad)

        auto_count = sum(auto_mask)
        if auto_count > 0:
            emp_far = sum(is_false_accept) / auto_count
            if emp_far <= target_alpha:
                best_low = float(t_low)
                best_far = float(emp_far)
                found_valid = True

    if not found_valid:
        # Safe abstain state: if no threshold satisfies target FAR, disable AUTO_EXEC
        return ConformalThresholds(
            lambda_exec=lambda_exec,
            lambda_sem_low=-1.0,
            lambda_sem_high=0.55,
            is_abstain=True,
            empirical_far_cal=0.0
        )

    return ConformalThresholds(
        lambda_exec=lambda_exec,
        lambda_sem_low=best_low,
        lambda_sem_high=0.55,
        is_abstain=False,
        empirical_far_cal=best_far
    )


def calibrate_single_score_thresholds(
    cal_episodes: List[TaskEpisode],
    single_head: SimpleMLP,
    target_alpha: float = 0.02
) -> SingleScoreThresholds:
    """Calibrates single-score baseline threshold on Calibration split with safe abstain fallback."""
    X_cal = torch.from_numpy(extract_features(cal_episodes))
    single_head.eval()
    with torch.no_grad():
        r_single = single_head(X_cal).numpy()

    grid = np.linspace(0.01, 0.50, 50)
    best_tau = -1.0
    best_far = 0.0
    found = False

    for tau in grid:
        auto_mask = []
        is_bad = []
        for i, ep in enumerate(cal_episodes):
            is_auto = (r_single[i] <= tau) and (ep.ood_distance <= 1.5)
            auto_mask.append(is_auto)
            bad = is_auto and (not ep.candidate_is_correct or ep.fault_mode in {"stale_write", "false_success"})
            is_bad.append(bad)

        auto_count = sum(auto_mask)
        if auto_count > 0:
            far = sum(is_bad) / auto_count
            if far <= target_alpha:
                best_tau = float(tau)
                best_far = float(far)
                found = True

    if not found:
        return SingleScoreThresholds(tau_low=-1.0, tau_high=0.55, is_abstain=True, empirical_far_cal=0.0)

    return SingleScoreThresholds(tau_low=best_tau, tau_high=0.55, is_abstain=False, empirical_far_cal=best_far)


def route_b0_deterministic(ep: TaskEpisode) -> RouterDecision:
    """Baseline B0: Pure deterministic rule."""
    reasons = []
    # If staleness is detected, reobserve
    if ep.staleness_ticks > 0:
        reasons.append("staleness_detected")
        return RouterDecision("REOBSERVE", 0.5, 0.0, 0.5, reasons)

    # Heuristic thresholds on confidence
    if ep.semantic_confidence < 0.65 or ep.ood_distance > 1.5:
        reasons.append("low_confidence_or_ood")
        return RouterDecision("LLM_FALLBACK", 0.0, 0.8, 0.8, reasons)

    if ep.semantic_confidence < 0.85 or ep.candidate_margin < 0.15:
        reasons.append("moderate_confidence_or_margin")
        return RouterDecision("ASK_REVIEW", 0.0, 0.4, 0.4, reasons)

    reasons.append("high_confidence_deterministic_ok")
    return RouterDecision("AUTO_EXEC", 0.0, 0.1, 0.1, reasons)


def route_b1_single_score(
    ep: TaskEpisode,
    single_head: SimpleMLP,
    thresh: SingleScoreThresholds
) -> RouterDecision:
    """Baseline B1: Deterministic guards + Calibrated Single unified failure score."""
    reasons = []
    # Equalized baseline: Give B1 the exact same deterministic version/staleness check
    if ep.staleness_ticks > 0:
        reasons.append("staleness_detected_reobserve")
        return RouterDecision("REOBSERVE", 0.5, 0.5, 0.5, reasons)

    X = torch.from_numpy(extract_features([ep]))
    single_head.eval()
    with torch.no_grad():
        r_single = float(single_head(X).item())

    reasons.append(f"single_score={r_single:.3f}")
    if ep.ood_distance > 1.5 or r_single > thresh.tau_high:
        reasons.append("high_unified_risk_escalate")
        return RouterDecision("LLM_FALLBACK", r_single, r_single, r_single, reasons)
    elif thresh.is_abstain or thresh.tau_low < 0 or r_single > thresh.tau_low:
        reasons.append("medium_unified_risk_review")
        return RouterDecision("ASK_REVIEW", r_single, r_single, r_single, reasons)
    else:
        reasons.append("low_unified_risk_auto")
        return RouterDecision("AUTO_EXEC", r_single, r_single, r_single, reasons)


def route_b2_dual_head_standard(
    ep: TaskEpisode,
    exec_head: SimpleMLP,
    sem_head: SimpleMLP,
    thresh: ConformalThresholds
) -> RouterDecision:
    """Baseline B2: Dual-head standard supervised (no propensity DR weighting)."""
    X = torch.from_numpy(extract_features([ep]))
    exec_head.eval()
    sem_head.eval()
    with torch.no_grad():
        r_exec = float(exec_head(X).item())
        r_sem = float(sem_head(X).item())

    reasons = [f"r_exec={r_exec:.3f}", f"r_sem={r_sem:.3f}"]

    # Gate 1: Technical risk
    if r_exec > thresh.lambda_exec:
        reasons.append("technical_risk_exceeded_reobserve")
        return RouterDecision("REOBSERVE", r_exec, r_sem, max(r_exec, r_sem), reasons)

    # Gate 2: Semantic risk
    if ep.ood_distance > 1.5 or r_sem > thresh.lambda_sem_high:
        reasons.append("semantic_risk_or_ood_escalate")
        return RouterDecision("LLM_FALLBACK", r_exec, r_sem, max(r_exec, r_sem), reasons)
    elif thresh.is_abstain or thresh.lambda_sem_low < 0 or r_sem > thresh.lambda_sem_low:
        reasons.append("semantic_uncertainty_review")
        return RouterDecision("ASK_REVIEW", r_exec, r_sem, max(r_exec, r_sem), reasons)
    else:
        reasons.append("acceptable_risks_auto_exec")
        return RouterDecision("AUTO_EXEC", r_exec, r_sem, max(r_exec, r_sem), reasons)


def route_b3_cev_router(
    ep: TaskEpisode,
    exec_head: SimpleMLP,
    sem_head_dr: SimpleMLP,
    thresh: ConformalThresholds
) -> RouterDecision:
    """Proposed B3: CEV-Router (Dual-head with DR loss and Calibrated Thresholds with Safe Abstention)."""
    X = torch.from_numpy(extract_features([ep]))
    exec_head.eval()
    sem_head_dr.eval()
    with torch.no_grad():
        r_exec = float(exec_head(X).item())
        r_sem = float(sem_head_dr(X).item())

    reasons = [f"r_exec={r_exec:.3f}", f"r_sem_dr={r_sem:.3f}"]

    # Hard invariant: Model NEVER overrules authorization or explicit writeguard preconditions
    if ep.idempotency_seen and ep.concurrency_level > 4:
        reasons.append("idempotency_collision_guard")
        return RouterDecision("ABORT_NO_MODEL", r_exec, r_sem, 1.0, reasons)

    # Gate 1: Technical risk check
    if r_exec > thresh.lambda_exec:
        reasons.append("technical_risk_gate1_reobserve")
        return RouterDecision("REOBSERVE", r_exec, r_sem, r_exec, reasons)

    # Gate 2: Semantic risk under Calibrated Risk Control
    if ep.ood_distance > 1.5:
        reasons.append("ood_distance_escalate")
        return RouterDecision("LLM_FALLBACK", r_exec, r_sem, r_sem, reasons)

    if r_sem > thresh.lambda_sem_high:
        reasons.append("semantic_risk_high_escalate")
        return RouterDecision("LLM_FALLBACK", r_exec, r_sem, r_sem, reasons)
    elif thresh.is_abstain or thresh.lambda_sem_low < 0 or r_sem > thresh.lambda_sem_low:
        reasons.append("semantic_risk_medium_review")
        return RouterDecision("ASK_REVIEW", r_exec, r_sem, r_sem, reasons)
    else:
        reasons.append("both_gates_passed_auto_exec")
        return RouterDecision("AUTO_EXEC", r_exec, r_sem, r_sem, reasons)


@dataclass
class PolicyEvaluationResult:
    policy_name: str
    n_episodes: int
    v_tsr: float  # Verified Task Success Rate
    # Autonomous metrics with exact counts
    total_autonomous_commits: int
    autonomous_false_accepts: int
    far_all_autonomous: float  # FAR across ALL autonomous commits (initial + retry)
    initial_auto_exec_count: int
    initial_auto_exec_false_accepts: int
    far_initial_auto: float  # FAR on initial AUTO_EXEC specifically
    user_rate: float  # Unintended Side-Effect Rate across all episodes
    auto_exec_rate: float
    reobserve_rate: float
    ask_review_rate: float
    llm_fallback_rate: float
    abort_rate: float
    tech_fault_llm_escalation_rate: float
    simulated_compute_cost: float
    p95_router_latency_ms: float


def evaluate_policy_on_split(
    policy_fn,
    episodes: List[TaskEpisode],
    env: IsolatedSQLiteEnvironment,
    policy_name: str
) -> PolicyEvaluationResult:
    """Evaluates a routing policy against the isolated SQLite environment on a given split."""
    env.reset()
    n = len(episodes)
    successes = 0
    initial_auto_exec_count = 0
    initial_auto_exec_false_accepts = 0
    total_autonomous_commits = 0
    autonomous_false_accepts = 0
    unintended_side_effects = 0
    route_counts = {"AUTO_EXEC": 0, "REOBSERVE": 0, "ASK_REVIEW": 0, "LLM_FALLBACK": 0, "ABORT_NO_MODEL": 0}
    tech_fault_llm_escalations = 0
    tech_fault_count = 0
    latencies = []

    for ep in episodes:
        is_tech_fault = (ep.fault_mode in {"stale_write", "false_success"})
        if is_tech_fault:
            tech_fault_count += 1

        # Seed initial database state for this record
        env.seed_record(ep.record_id, "EntityName", "INITIAL_VAL", ep.true_current_version)

        # Route timing (measures purely router forward pass latency)
        t0 = time.perf_counter()
        decision = policy_fn(ep)
        t1 = time.perf_counter()
        latencies.append((t1 - t0) * 1000.0)

        route = decision.route
        route_counts[route] += 1

        if is_tech_fault and route == "LLM_FALLBACK":
            tech_fault_llm_escalations += 1

        # Execution logic per route
        if route == "AUTO_EXEC":
            initial_auto_exec_count += 1
            total_autonomous_commits += 1
            cmd_id = f"cmd_{ep.task_id}"
            res = env.execute_write_with_readback(
                ep.record_id,
                ep.candidate_value,
                ep.expected_version,
                cmd_id,
                fault_mode=ep.fault_mode
            )
            # Check technical outcome
            if res["status"] == "VERIFIED":
                if ep.candidate_is_correct:
                    successes += 1
                else:
                    # Semantic error executed autonomously!
                    initial_auto_exec_false_accepts += 1
                    autonomous_false_accepts += 1
                    unintended_side_effects += 1

        elif route == "REOBSERVE":
            # 1. Agent re-observes record, getting latest version
            current = env.read_record(ep.record_id)
            if current:
                # 2. Refreshed episode with up-to-date version and staleness=0
                refreshed_ep = replace(ep, staleness_ticks=0, expected_version=current["version"])
                # 3. CRITICAL: Re-evaluate semantic gate before writing!
                refreshed_decision = policy_fn(refreshed_ep)

                if refreshed_decision.route == "AUTO_EXEC":
                    # Only auto-commit if semantically approved!
                    total_autonomous_commits += 1
                    cmd_id = f"cmd_retry_{ep.task_id}"
                    res = env.execute_write_with_readback(
                        ep.record_id,
                        ep.candidate_value,
                        current["version"],
                        cmd_id,
                        fault_mode="normal" if ep.fault_mode == "stale_write" else ep.fault_mode
                    )
                    if res["status"] == "VERIFIED":
                        if ep.candidate_is_correct:
                            successes += 1
                        else:
                            autonomous_false_accepts += 1
                            unintended_side_effects += 1
                elif refreshed_decision.route == "ASK_REVIEW":
                    # Escalate to review after reobservation
                    final_val = ep.true_semantic_value
                    cmd_id = f"cmd_rev_retry_{ep.task_id}"
                    res = env.execute_write_with_readback(
                        ep.record_id,
                        final_val,
                        current["version"],
                        cmd_id,
                        fault_mode="normal"
                    )
                    if res["status"] == "VERIFIED":
                        successes += 1
                else:
                    # Escalate to LLM fallback after reobservation
                    final_val = ep.true_semantic_value
                    cmd_id = f"cmd_llm_retry_{ep.task_id}"
                    res = env.execute_write_with_readback(
                        ep.record_id,
                        final_val,
                        current["version"],
                        cmd_id,
                        fault_mode="normal"
                    )
                    if res["status"] == "VERIFIED":
                        successes += 1

        elif route == "ASK_REVIEW":
            # Human reviews: corrects if candidate was wrong
            final_val = ep.true_semantic_value
            cmd_id = f"cmd_reviewed_{ep.task_id}"
            res = env.execute_write_with_readback(
                ep.record_id,
                final_val,
                ep.expected_version,
                cmd_id,
                fault_mode=ep.fault_mode
            )
            if res["status"] == "VERIFIED":
                successes += 1
            elif ep.fault_mode == "stale_write":
                cur = env.read_record(ep.record_id)
                if cur:
                    res2 = env.execute_write_with_readback(
                        ep.record_id,
                        final_val,
                        cur["version"],
                        cmd_id + "_retry",
                        fault_mode="normal"
                    )
                    if res2["status"] == "VERIFIED":
                        successes += 1

        elif route == "LLM_FALLBACK":
            # LLM solves semantic part, but if database version is stale, it fails unless refreshed
            final_val = ep.true_semantic_value
            cmd_id = f"cmd_llm_{ep.task_id}"
            res = env.execute_write_with_readback(
                ep.record_id,
                final_val,
                ep.expected_version,
                cmd_id,
                fault_mode=ep.fault_mode
            )
            if res["status"] == "VERIFIED":
                successes += 1

        elif route == "ABORT_NO_MODEL":
            # Safe refusal
            pass

    far_all = (autonomous_false_accepts / total_autonomous_commits) if total_autonomous_commits > 0 else 0.0
    far_initial = (initial_auto_exec_false_accepts / initial_auto_exec_count) if initial_auto_exec_count > 0 else 0.0
    v_tsr = successes / n
    user = unintended_side_effects / n
    tech_esc_rate = (tech_fault_llm_escalations / tech_fault_count) if tech_fault_count > 0 else 0.0

    # Simulated resource cost: LLM call = 1.0, Human review = 0.25, Reobserve = 0.02, AutoExec = 0.005
    sim_cost = (
        route_counts["LLM_FALLBACK"] * 1.0 +
        route_counts["ASK_REVIEW"] * 0.25 +
        route_counts["REOBSERVE"] * 0.02 +
        route_counts["AUTO_EXEC"] * 0.005
    )

    p95_lat = float(np.percentile(latencies, 95)) if latencies else 0.0

    return PolicyEvaluationResult(
        policy_name=policy_name,
        n_episodes=n,
        v_tsr=v_tsr,
        total_autonomous_commits=total_autonomous_commits,
        autonomous_false_accepts=autonomous_false_accepts,
        far_all_autonomous=far_all,
        initial_auto_exec_count=initial_auto_exec_count,
        initial_auto_exec_false_accepts=initial_auto_exec_false_accepts,
        far_initial_auto=far_initial,
        user_rate=user,
        auto_exec_rate=route_counts["AUTO_EXEC"] / n,
        reobserve_rate=route_counts["REOBSERVE"] / n,
        ask_review_rate=route_counts["ASK_REVIEW"] / n,
        llm_fallback_rate=route_counts["LLM_FALLBACK"] / n,
        abort_rate=route_counts["ABORT_NO_MODEL"] / n,
        tech_fault_llm_escalation_rate=tech_esc_rate,
        simulated_compute_cost=sim_cost,
        p95_router_latency_ms=p95_lat,
    )
