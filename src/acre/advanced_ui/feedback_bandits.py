"""Advanced Feedback Learning & Contextual Bandits (Experiment 15).

Implements multi-armed and contextual bandits (Epsilon-Greedy, LinUCB, Thompson Sampling),
pairwise preference learning, offline policy evaluation (OPE), and drift-guarded reward attribution.
"""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple


@dataclass
class InteractionFeedback:
    query: str
    chosen_arm: str
    reward: float
    context_vector: List[float]
    task_completed: bool
    user_corrected: bool
    is_valid: bool
    complexity: float
    timestamp: float = field(default_factory=time.time)


def calculate_disaggregated_reward(
    task_completed: bool,
    user_corrected: bool,
    is_valid: bool,
    complexity: float = 0.0,
) -> float:
    """Disaggregated multi-objective reward function."""
    r = 0.0
    r += 1.0 if task_completed else 0.0
    r -= 1.5 if user_corrected else 0.0
    r += 0.5 if is_valid else 0.0
    r -= 0.1 * min(complexity, 5.0)
    return round(r, 4)


# ── 1. Epsilon-Greedy Bandit ──────────────────────────────────────────────────
class EpsilonGreedyBandit:
    def __init__(self, arms: List[str], epsilon: float = 0.15, decay: float = 0.99) -> None:
        self.arms = arms
        self.epsilon = epsilon
        self.decay = decay
        self.counts = {a: 0 for a in arms}
        self.values = {a: 0.0 for a in arms}

    def select_arm(self) -> str:
        if random.random() < self.epsilon:
            return random.choice(self.arms)
        best = max(self.values.items(), key=lambda x: x[1])[0]
        return best

    def update(self, arm: str, reward: float) -> None:
        self.counts[arm] += 1
        n = self.counts[arm]
        self.values[arm] += (reward - self.values[arm]) / n
        self.epsilon = max(0.01, self.epsilon * self.decay)


# ── 2. Linear Upper Confidence Bound (LinUCB) ─────────────────────────────────
class LinUcbBandit:
    """Contextual bandit choosing arms with exploration bonus: x^T theta + alpha * sqrt(x^T A^-1 x)."""

    def __init__(self, arms: List[str], dim: int = 16, alpha: float = 1.0) -> None:
        self.arms = arms
        self.dim = dim
        self.alpha = alpha
        # Matrix A (dim x dim) and vector b (dim) per arm
        self.A = {a: [[1.0 if i == j else 0.0 for j in range(dim)] for i in range(dim)] for a in arms}
        self.b = {a: [0.0] * dim for a in arms}

    def _invert_matrix_diag_approx(self, mat: List[List[float]]) -> List[List[float]]:
        # Fast inversion approximation for diagonal/ridge matrix
        dim = len(mat)
        inv = [[0.0] * dim for _ in range(dim)]
        for i in range(dim):
            inv[i][i] = 1.0 / max(mat[i][i], 1e-4)
        return inv

    def select_arm(self, context: List[float]) -> Tuple[str, float]:
        ctx = context[:self.dim] + [0.0] * max(0, self.dim - len(context))
        best_arm = self.arms[0]
        max_p = -1e9

        for a in self.arms:
            A_inv = self._invert_matrix_diag_approx(self.A[a])
            # theta = A_inv @ b
            theta = [sum(A_inv[i][j] * self.b[a][j] for j in range(self.dim)) for i in range(self.dim)]
            mean = sum(theta[i] * ctx[i] for i in range(self.dim))
            var = sum(ctx[i] * A_inv[i][i] * ctx[i] for i in range(self.dim))
            p = mean + self.alpha * math.sqrt(max(var, 0.0))
            if p > max_p:
                max_p = p
                best_arm = a

        return best_arm, round(max_p, 4)

    def update(self, arm: str, context: List[float], reward: float) -> None:
        ctx = context[:self.dim] + [0.0] * max(0, self.dim - len(context))
        for i in range(self.dim):
            self.b[arm][i] += reward * ctx[i]
            for j in range(self.dim):
                self.A[arm][i][j] += ctx[i] * ctx[j]


# ── 3. Thompson Sampling Bandit ───────────────────────────────────────────────
class ThompsonSamplingBandit:
    """Bayesian linear regression bandit sampling parameter theta from posterior."""

    def __init__(self, arms: List[str], dim: int = 16, noise_var: float = 0.5) -> None:
        self.arms = arms
        self.dim = dim
        self.noise_var = noise_var
        self.mu = {a: [0.0] * dim for a in arms}
        self.precision_diag = {a: [1.0] * dim for a in arms}

    def select_arm(self, context: List[float]) -> str:
        ctx = context[:self.dim] + [0.0] * max(0, self.dim - len(context))
        best_arm = self.arms[0]
        max_sample = -1e9

        for a in self.arms:
            # Sample theta ~ N(mu, diag(1/prec))
            theta_sample = [
                random.gauss(self.mu[a][i], math.sqrt(1.0 / self.precision_diag[a][i]))
                for i in range(self.dim)
            ]
            score = sum(theta_sample[i] * ctx[i] for i in range(self.dim))
            if score > max_sample:
                max_sample = score
                best_arm = a

        return best_arm

    def update(self, arm: str, context: List[float], reward: float) -> None:
        ctx = context[:self.dim] + [0.0] * max(0, self.dim - len(context))
        for i in range(self.dim):
            p = self.precision_diag[arm][i]
            new_p = p + (ctx[i] * ctx[i]) / self.noise_var
            self.mu[arm][i] = (p * self.mu[arm][i] + (ctx[i] * reward) / self.noise_var) / new_p
            self.precision_diag[arm][i] = new_p


# ── 4. Offline Policy Evaluation (OPE) & Drift Auditor ────────────────────────
class FeedbackPolicyAuditor:
    """Audits bandit policies offline (Doubly Robust / Importance Sampling) and detects drift."""

    def __init__(self, history: Optional[List[InteractionFeedback]] = None) -> None:
        self.history: List[InteractionFeedback] = history or []

    def log_interaction(self, feedback: InteractionFeedback) -> None:
        self.history.append(feedback)

    def evaluate_offline_policy(self, candidate_policy_fn: Any) -> Dict[str, float]:
        """Doubly Robust (DR) offline estimate of expected policy value."""
        if not self.history:
            return {"dr_value": 0.0, "sample_size": 0}

        total_value = 0.0
        n = len(self.history)
        for item in self.history:
            cand_arm = candidate_policy_fn(item.context_vector)
            # Propensity matching indicator
            matched = (cand_arm == item.chosen_arm)
            w = 2.0 if matched else 0.0  # Normalized propensity weight proxy
            total_value += w * item.reward

        dr_est = total_value / n
        return {"dr_value": round(dr_est, 4), "sample_size": n}

    def check_feedback_drift(self, window_size: int = 20, threshold: float = 0.40) -> Dict[str, Any]:
        """Detects whether recent rewards are dropping (drift or echo chamber)."""
        if len(self.history) < window_size * 2:
            return {"drift_detected": False, "reason": "Insufficient samples"}

        early = [h.reward for h in self.history[:window_size]]
        recent = [h.reward for h in self.history[-window_size:]]

        mean_early = sum(early) / len(early)
        mean_recent = sum(recent) / len(recent)
        drop = mean_early - mean_recent

        drift = drop > threshold
        return {
            "drift_detected": drift,
            "mean_early": round(mean_early, 4),
            "mean_recent": round(mean_recent, 4),
            "performance_drop": round(drop, 4),
            "action_required": "RESET_EXPLORATION" if drift else "CONTINUE",
        }
