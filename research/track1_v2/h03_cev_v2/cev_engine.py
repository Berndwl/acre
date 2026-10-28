"""Core models, calibrated risk control, and event-level routing engine for H3 v2.

Implements:
1. Strictly pre-decision feature extraction.
2. Lightweight PyTorch MLP heads (Execution failure, Semantic error standard & DR, Single-score).
3. Doubly Robust counterfactual loss with element-wise reduction and zero gradient leak.
4. Calibrated threshold selection with safe abstention fallback.
5. Event-level lifecycle simulation logging all reads, writes, reviews, and LLM calls.
6. Wilson score 95% confidence bounds, strict null handling on zero denominator,
   and paired statistical testing on weighted escalation burden.
"""
from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass, replace
from typing import Any, Callable, Dict, List, Optional, Tuple
import numpy as np
import scipy.stats as stats
import torch
import torch.nn as nn
import torch.optim as optim

from .sqlite_env import IsolatedSQLiteEnvironment, TaskEpisode


def extract_features(episodes: List[TaskEpisode]) -> np.ndarray:
    """Extracts strictly pre-decision features X in R^9; gold labels are completely excluded."""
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
    """Compact 2-layer MLP head (< 1.5k parameters, CPU inference < 0.2ms)."""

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
    """Auxiliary linear imputation model m_hat(X) for Doubly Robust estimation."""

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
    """Computes Doubly Robust (DR) loss with per-element reduction:
    L_DR = mean( l_BCE(r_hat, m_hat) + [O / max(eps, p)] * (l_BCE(r_hat, y) - l_BCE(r_hat, m_hat)) )
    """
    eps = 1e-7
    r_hat = torch.clamp(r_hat, eps, 1.0 - eps)
    m_hat = torch.clamp(m_hat, eps, 1.0 - eps)

    loss_m = -(m_hat * torch.log(r_hat) + (1.0 - m_hat) * torch.log(1.0 - r_hat))
    loss_y = -(y * torch.log(r_hat) + (1.0 - y) * torch.log(1.0 - r_hat))

    clipped_prop = torch.clamp(propensities, min=epsilon)
    weights = observed_mask / clipped_prop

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
    empirical_coverage_cal: float = 0.0


@dataclass
class SingleScoreThresholds:
    tau_low: float = -1.0  # Safe abstain by default
    tau_high: float = 0.55
    is_abstain: bool = False
    empirical_far_cal: float = 0.0
    empirical_coverage_cal: float = 0.0


def calibrate_conformal_thresholds(
    cal_episodes: List[TaskEpisode],
    exec_head: SimpleMLP,
    sem_head: SimpleMLP,
    target_alpha: float = 0.02,
    min_coverage: float = 0.20
) -> ConformalThresholds:
    """Calibrates dual-head thresholds on Calibration split under full event-level policy simulation.
    
    Selects threshold with maximal coverage satisfying selective semantic risk <= target_alpha.
    If no threshold satisfies the risk bound, sets lambda_sem_low = -1.0 (safe abstain).
    """
    X_cal = torch.from_numpy(extract_features(cal_episodes))
    exec_head.eval()
    sem_head.eval()

    with torch.no_grad():
        r_exec = exec_head(X_cal).numpy()
        r_sem = sem_head(X_cal).numpy()

    # Technical execution threshold
    exec_fails = np.array([1 if ep.fault_mode in {"stale_write", "false_success"} else 0 for ep in cal_episodes])
    if exec_fails.sum() > 0:
        raw_thresh = float(np.quantile(r_exec[exec_fails == 1], 0.15))
        lambda_exec = max(0.15, min(0.50, raw_thresh))
    else:
        lambda_exec = 0.35

    # Discrete grid search for semantic risk threshold under full lifecycle simulation
    grid_low = np.linspace(0.01, 0.55, 55)
    best_low = -1.0
    best_far = 0.0
    best_cov = 0.0
    found_valid = False

    for t_low in grid_low:
        n_verified = 0
        n_false = 0
        for i, ep in enumerate(cal_episodes):
            is_reobserve = (r_exec[i] > lambda_exec)
            if not is_reobserve:
                if (r_sem[i] <= t_low) and (ep.ood_distance <= 1.5):
                    if ep.fault_mode == "normal":
                        n_verified += 1
                        if not ep.candidate_is_correct:
                            n_false += 1
            else:
                if (r_sem[i] <= t_low) and (ep.ood_distance <= 1.5):
                    if ep.fault_mode in {"normal", "stale_write"}:
                        n_verified += 1
                        if not ep.candidate_is_correct:
                            n_false += 1

        if n_verified > 0:
            emp_far = n_false / n_verified
            emp_cov = n_verified / len(cal_episodes)
            if emp_far <= target_alpha and emp_cov >= best_cov:
                best_low = float(t_low)
                best_far = float(emp_far)
                best_cov = float(emp_cov)
                found_valid = True

    if not found_valid:
        return ConformalThresholds(
            lambda_exec=lambda_exec,
            lambda_sem_low=-1.0,
            lambda_sem_high=0.55,
            is_abstain=True,
            empirical_far_cal=0.0,
            empirical_coverage_cal=0.0
        )

    return ConformalThresholds(
        lambda_exec=lambda_exec,
        lambda_sem_low=best_low,
        lambda_sem_high=0.55,
        is_abstain=False,
        empirical_far_cal=best_far,
        empirical_coverage_cal=best_cov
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

    grid = np.linspace(0.01, 0.55, 55)
    best_tau = -1.0
    best_far = 0.0
    best_cov = 0.0
    found = False

    for tau in grid:
        n_verified = 0
        n_false = 0
        for i, ep in enumerate(cal_episodes):
            is_reobserve = (ep.staleness_ticks > 0)
            if not is_reobserve:
                if (r_single[i] <= tau) and (ep.ood_distance <= 1.5):
                    if ep.fault_mode == "normal":
                        n_verified += 1
                        if not ep.candidate_is_correct:
                            n_false += 1
            else:
                if (r_single[i] <= tau) and (ep.ood_distance <= 1.5):
                    if ep.fault_mode in {"normal", "stale_write"}:
                        n_verified += 1
                        if not ep.candidate_is_correct:
                            n_false += 1

        if n_verified > 0:
            far = n_false / n_verified
            cov = n_verified / len(cal_episodes)
            if far <= target_alpha and cov >= best_cov:
                best_tau = float(tau)
                best_far = float(far)
                best_cov = float(cov)
                found = True

    if not found:
        return SingleScoreThresholds(tau_low=-1.0, tau_high=0.55, is_abstain=True, empirical_far_cal=0.0, empirical_coverage_cal=0.0)

    return SingleScoreThresholds(tau_low=best_tau, tau_high=0.55, is_abstain=False, empirical_far_cal=best_far, empirical_coverage_cal=best_cov)


def route_b0_deterministic(ep: TaskEpisode) -> RouterDecision:
    """Baseline B0: Deterministische guards met vaste reviewregels."""
    reasons = []
    if ep.staleness_ticks > 0:
        reasons.append("staleness_detected")
        return RouterDecision("REOBSERVE", 0.5, 0.0, 0.5, reasons)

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
    """Baseline B1: Deterministische guards + Eén gekalibreerde score (Single-Score)."""
    reasons = []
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
    """Baseline B2: Deterministische guards + Twee naïeve heads (Supervised)."""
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
    """Proposed B3: CEV-Router (Dual-head with Doubly Robust loss and Calibrated Safe Abstention)."""
    X = torch.from_numpy(extract_features([ep]))
    exec_head.eval()
    sem_head_dr.eval()
    with torch.no_grad():
        r_exec = float(exec_head(X).item())
        r_sem = float(sem_head_dr(X).item())

    reasons = [f"r_exec={r_exec:.3f}", f"r_sem_dr={r_sem:.3f}"]

    # Hard invariant: Model never overrules idempotency or authorization guards
    if ep.idempotency_seen and ep.concurrency_level > 4:
        reasons.append("idempotency_collision_guard")
        return RouterDecision("ABORT_NO_MODEL", r_exec, r_sem, 1.0, reasons)

    # Gate 1: Technical risk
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


def compute_wilson_upper_bound(successes: int, total: int, confidence: float = 0.95) -> Optional[float]:
    """Computes the Wilson score upper confidence bound for a binomial proportion."""
    if total <= 0:
        return None
    z = stats.norm.ppf(1.0 - (1.0 - confidence) / 2.0)
    p_hat = successes / total
    denom = 1.0 + (z**2) / total
    center = p_hat + (z**2) / (2.0 * total)
    margin = z * math.sqrt((p_hat * (1.0 - p_hat) + (z**2) / (4.0 * total)) / total)
    return float((center + margin) / denom)


@dataclass
class PolicyEvaluationResult:
    policy_name: str
    n_episodes: int
    v_tsr: float
    # Autonomous metrics with exact counts
    autonomous_attempts: int
    total_autonomous_commits: int
    autonomous_false_accepts: int
    autonomous_technical_failures: int
    far_all_autonomous: Optional[float]  # None if denominator is 0
    far_upper_95: Optional[float]        # Wilson 95% upper bound
    autonomous_coverage: float           # total_autonomous_commits / n_episodes
    correct_autonomous_coverage: float   # (total - false) / n_episodes
    # Event-level totals
    n_initial_auto_exec: int
    n_initial_reobserve: int
    n_initial_review: int
    n_initial_llm: int
    n_initial_abort: int
    n_refresh_reads: int
    n_total_llm_calls: int
    n_total_review_events: int
    tech_fault_llm_escalations: int
    tech_fault_count: int
    tech_fault_llm_escalation_rate: float
    # Cost & Latency
    weighted_escalation_burden: float
    per_episode_burden: List[float]
    p50_router_latency_ms: float
    p95_router_latency_ms: float


def evaluate_policy_on_split(
    policy_fn: Callable[[TaskEpisode], RouterDecision],
    episodes: List[TaskEpisode],
    env: IsolatedSQLiteEnvironment,
    policy_name: str,
    realistic_errors: bool = False,
    rng_seed: int = 42
) -> PolicyEvaluationResult:
    """Simulates event-level execution for all episodes on the given split."""
    env.reset()
    rng = np.random.default_rng(rng_seed)
    n = len(episodes)

    successes = 0
    autonomous_attempts = 0
    total_autonomous_commits = 0
    autonomous_false_accepts = 0
    autonomous_technical_failures = 0

    n_initial_auto_exec = 0
    n_initial_reobserve = 0
    n_initial_review = 0
    n_initial_llm = 0
    n_initial_abort = 0

    n_refresh_reads = 0
    n_total_llm_calls = 0
    n_total_review_events = 0

    tech_fault_llm_escalations = 0
    tech_fault_count = 0

    per_episode_burden: List[float] = []
    latencies: List[float] = []

    for ep in episodes:
        is_tech_fault = (ep.fault_mode in {"stale_write", "false_success"})
        if is_tech_fault:
            tech_fault_count += 1

        env.seed_record(ep.record_id, "EntityName", "INITIAL_VAL", ep.true_current_version)
        env.register_semantic_audit(f"audit_{ep.task_id}", ep.task_id, ep.record_id, ep.true_semantic_value)

        # 1. Initial Router Decision
        t0 = time.perf_counter()
        decision = policy_fn(ep)
        t1 = time.perf_counter()
        latencies.append((t1 - t0) * 1000.0)

        ep_llm = 0
        ep_rev = 0
        ep_ref = 0
        ep_auto = 0

        route = decision.route
        env.log_lifecycle_event(ep.task_id, "INITIAL_ROUTE", route=route)

        if route == "AUTO_EXEC":
            n_initial_auto_exec += 1
            ep_auto += 1
            autonomous_attempts += 1
            res = env.execute_write_with_readback(
                ep.record_id,
                ep.candidate_value,
                ep.expected_version,
                f"cmd_{ep.task_id}",
                fault_mode=ep.fault_mode
            )
            env.log_lifecycle_event(ep.task_id, "WRITE_READBACK", details=json.dumps(res))
            if res["status"] == "VERIFIED":
                total_autonomous_commits += 1
                if ep.candidate_is_correct:
                    successes += 1
                else:
                    autonomous_false_accepts += 1
            else:
                autonomous_technical_failures += 1

        elif route == "REOBSERVE":
            n_initial_reobserve += 1
            ep_ref += 1
            n_refresh_reads += 1
            current = env.read_record(ep.record_id)
            env.log_lifecycle_event(ep.task_id, "REFRESH_READ", details=f"version={current['version'] if current else 'none'}")

            if current:
                # Re-evaluate Gate 2 on refreshed state
                refreshed_ep = replace(ep, staleness_ticks=0, expected_version=current["version"])
                post_decision = policy_fn(refreshed_ep)
                post_route = post_decision.route
                env.log_lifecycle_event(ep.task_id, "POST_REFRESH_ROUTE", route=post_route)

                if post_route == "AUTO_EXEC":
                    ep_auto += 1
                    autonomous_attempts += 1
                    res = env.execute_write_with_readback(
                        ep.record_id,
                        ep.candidate_value,
                        current["version"],
                        f"cmd_retry_{ep.task_id}",
                        fault_mode="normal" if ep.fault_mode == "stale_write" else ep.fault_mode
                    )
                    if res["status"] == "VERIFIED":
                        total_autonomous_commits += 1
                        if ep.candidate_is_correct:
                            successes += 1
                        else:
                            autonomous_false_accepts += 1
                    else:
                        autonomous_technical_failures += 1

                elif post_route == "ASK_REVIEW":
                    ep_rev += 1
                    n_total_review_events += 1
                    # Review corrects value
                    final_val = ep.true_semantic_value
                    if realistic_errors and rng.random() < 0.05:
                        final_val = ep.candidate_value  # 5% human review oversight
                    res = env.execute_write_with_readback(
                        ep.record_id,
                        final_val,
                        current["version"],
                        f"cmd_rev_retry_{ep.task_id}",
                        fault_mode="normal"
                    )
                    if res["status"] == "VERIFIED" and (final_val == ep.true_semantic_value):
                        successes += 1

                else:  # LLM_FALLBACK
                    ep_llm += 1
                    n_total_llm_calls += 1
                    if is_tech_fault:
                        tech_fault_llm_escalations += 1
                    final_val = ep.true_semantic_value
                    if realistic_errors and rng.random() < 0.08:
                        final_val = "LLM_ERRONEOUS_VAL"  # 8% LLM error rate
                    res = env.execute_write_with_readback(
                        ep.record_id,
                        final_val,
                        current["version"],
                        f"cmd_llm_retry_{ep.task_id}",
                        fault_mode="normal"
                    )
                    if res["status"] == "VERIFIED" and (final_val == ep.true_semantic_value):
                        successes += 1

        elif route == "ASK_REVIEW":
            n_initial_review += 1
            ep_rev += 1
            n_total_review_events += 1
            final_val = ep.true_semantic_value
            if realistic_errors and rng.random() < 0.05:
                final_val = ep.candidate_value
            res = env.execute_write_with_readback(
                ep.record_id,
                final_val,
                ep.expected_version,
                f"cmd_rev_{ep.task_id}",
                fault_mode=ep.fault_mode
            )
            if res["status"] == "VERIFIED":
                if final_val == ep.true_semantic_value:
                    successes += 1
            elif ep.fault_mode == "stale_write":
                # Stale write rejected; reviewer refreshes and retries
                n_refresh_reads += 1
                ep_ref += 1
                cur = env.read_record(ep.record_id)
                if cur:
                    res2 = env.execute_write_with_readback(
                        ep.record_id,
                        final_val,
                        cur["version"],
                        f"cmd_rev_retry_{ep.task_id}",
                        fault_mode="normal"
                    )
                    if res2["status"] == "VERIFIED" and (final_val == ep.true_semantic_value):
                        successes += 1

        elif route == "LLM_FALLBACK":
            n_initial_llm += 1
            ep_llm += 1
            n_total_llm_calls += 1
            if is_tech_fault:
                tech_fault_llm_escalations += 1
            final_val = ep.true_semantic_value
            if realistic_errors and rng.random() < 0.08:
                final_val = "LLM_ERRONEOUS_VAL"
            res = env.execute_write_with_readback(
                ep.record_id,
                final_val,
                ep.expected_version,
                f"cmd_llm_{ep.task_id}",
                fault_mode=ep.fault_mode
            )
            if res["status"] == "VERIFIED" and (final_val == ep.true_semantic_value):
                successes += 1

        elif route == "ABORT_NO_MODEL":
            n_initial_abort += 1

        # Episode burden calculation
        ep_cost = ep_llm * 1.0 + ep_rev * 0.25 + ep_ref * 0.02 + ep_auto * 0.005
        per_episode_burden.append(ep_cost)

    env.commit()

    # Compute metrics with strict null handling
    if total_autonomous_commits > 0:
        far_all = autonomous_false_accepts / total_autonomous_commits
        far_upper = compute_wilson_upper_bound(autonomous_false_accepts, total_autonomous_commits, confidence=0.95)
    else:
        far_all = None
        far_upper = None

    cov_auto = total_autonomous_commits / n
    cov_correct_auto = (total_autonomous_commits - autonomous_false_accepts) / n
    v_tsr = successes / n
    tech_llm_rate = (tech_fault_llm_escalations / tech_fault_count) if tech_fault_count > 0 else 0.0

    total_burden = sum(per_episode_burden)

    p50_lat = float(np.percentile(latencies, 50)) if latencies else 0.0
    p95_lat = float(np.percentile(latencies, 95)) if latencies else 0.0

    return PolicyEvaluationResult(
        policy_name=policy_name,
        n_episodes=n,
        v_tsr=v_tsr,
        autonomous_attempts=autonomous_attempts,
        total_autonomous_commits=total_autonomous_commits,
        autonomous_false_accepts=autonomous_false_accepts,
        autonomous_technical_failures=autonomous_technical_failures,
        far_all_autonomous=far_all,
        far_upper_95=far_upper,
        autonomous_coverage=cov_auto,
        correct_autonomous_coverage=cov_correct_auto,
        n_initial_auto_exec=n_initial_auto_exec,
        n_initial_reobserve=n_initial_reobserve,
        n_initial_review=n_initial_review,
        n_initial_llm=n_initial_llm,
        n_initial_abort=n_initial_abort,
        n_refresh_reads=n_refresh_reads,
        n_total_llm_calls=n_total_llm_calls,
        n_total_review_events=n_total_review_events,
        tech_fault_llm_escalations=tech_fault_llm_escalations,
        tech_fault_count=tech_fault_count,
        tech_fault_llm_escalation_rate=tech_llm_rate,
        weighted_escalation_burden=total_burden,
        per_episode_burden=per_episode_burden,
        p50_router_latency_ms=p50_lat,
        p95_router_latency_ms=p95_lat,
    )


@dataclass
class TrainedHeads:
    exec_head: SimpleMLP
    single_head: SimpleMLP
    sem_head_naive: SimpleMLP
    sem_head_dr: SimpleMLP
    imputer: LinearImputer


def train_heads(
    train_episodes: List[TaskEpisode],
    seed: int = 42,
    epochs: int = 60,
    lr: float = 0.015,
) -> TrainedHeads:
    """Trains all heads on the training split with strict observation masking and no label leakage."""
    torch.manual_seed(seed)
    np.random.seed(seed)

    X_np = extract_features(train_episodes)
    X = torch.from_numpy(X_np)

    y_exec = torch.tensor(
        [1.0 if ep.fault_mode in {"stale_write", "false_success"} else 0.0 for ep in train_episodes],
        dtype=torch.float32,
    )
    y_sem = torch.tensor(
        [0.0 if ep.candidate_is_correct else 1.0 for ep in train_episodes],
        dtype=torch.float32,
    )
    obs = torch.tensor(
        [1.0 if ep.is_audited else 0.0 for ep in train_episodes],
        dtype=torch.float32,
    )
    prop = torch.tensor(
        [ep.audit_propensity for ep in train_episodes],
        dtype=torch.float32,
    )

    y_any = torch.clamp(y_exec + y_sem, 0.0, 1.0)
    obs_single = torch.clamp(obs + y_exec, 0.0, 1.0)

    # 1. Technical Execution Head
    exec_head = SimpleMLP()
    opt_exec = optim.Adam(exec_head.parameters(), lr=lr)
    loss_bce_mean = nn.BCELoss()
    for _ in range(epochs):
        opt_exec.zero_grad()
        p_exec = exec_head(X)
        l_exec = loss_bce_mean(p_exec, y_exec)
        l_exec.backward()
        opt_exec.step()

    # 2. Single-Score Head
    single_head = SimpleMLP()
    opt_single = optim.Adam(single_head.parameters(), lr=lr)
    bce_none = nn.BCELoss(reduction="none")
    for _ in range(epochs):
        opt_single.zero_grad()
        p_single = single_head(X)
        l_single_per_item = bce_none(p_single, y_any)
        l_single = (l_single_per_item * obs_single).sum() / torch.clamp(obs_single.sum(), min=1.0)
        l_single.backward()
        opt_single.step()

    # 3. Naive Semantic Head (Standard Supervised on Observed Only)
    sem_head_naive = SimpleMLP()
    opt_naive = optim.Adam(sem_head_naive.parameters(), lr=lr)
    for _ in range(epochs):
        opt_naive.zero_grad()
        p_naive = sem_head_naive(X)
        l_naive_per_item = bce_none(p_naive, y_sem)
        l_naive = (l_naive_per_item * obs).sum() / torch.clamp(obs.sum(), min=1.0)
        l_naive.backward()
        opt_naive.step()

    # 4. Imputer m_hat(X) (Trained strictly on observed labels only)
    imputer = LinearImputer()
    opt_imp = optim.Adam(imputer.parameters(), lr=lr)
    for _ in range(epochs):
        opt_imp.zero_grad()
        p_imp = imputer(X)
        l_imp_per_item = bce_none(p_imp, y_sem)
        l_imp = (l_imp_per_item * obs).sum() / torch.clamp(obs.sum(), min=1.0)
        l_imp.backward()
        opt_imp.step()

    # Compute detached imputations
    imputer.eval()
    with torch.no_grad():
        m_hat = imputer(X).detach()

    # 5. Doubly Robust Semantic Head
    sem_head_dr = SimpleMLP()
    opt_dr = optim.Adam(sem_head_dr.parameters(), lr=lr)
    for _ in range(epochs):
        opt_dr.zero_grad()
        p_dr = sem_head_dr(X)
        l_dr = doubly_robust_bce_loss(p_dr, y_sem, m_hat, obs, prop)
        l_dr.backward()
        opt_dr.step()

    return TrainedHeads(
        exec_head=exec_head,
        single_head=single_head,
        sem_head_naive=sem_head_naive,
        sem_head_dr=sem_head_dr,
        imputer=imputer,
    )

