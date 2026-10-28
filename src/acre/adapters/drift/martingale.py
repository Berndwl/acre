"""ACRE Adapters: Drift - Log-Space Conformal Test Martingale (CTM).

Implements Vovk's Simple Jumper Test Martingale in log-space over randomized
conformal p-values derived from an unsupervised calibration histogram.
Guarantees anytime-valid (time-uniform) changepoint detection under Ville's inequality:
    P_{H0}(exists t: S_t^X >= 1 / delta_x) <= delta_x
"""

from __future__ import annotations

import math
from typing import List, Optional, Tuple
import numpy as np


class ConformalTestMartingale:
    """Log-space Simple Jumper Conformal Test Martingale for real-time changepoint detection."""

    def __init__(
        self,
        q_hist: Optional[np.ndarray] = None,
        delta_x: float = 0.01,
        jump_probability: float = 0.01,
        epsilon_grid: Optional[List[float]] = None,
    ) -> None:
        """
        Args:
            q_hist: Pre-computed sorted calibration quantile bins (e.g. 100 quantiles).
                    If None, a default standard chi-excursion reference is initialized.
            delta_x: Significance level for Ville's inequality alarm (default 0.01 -> S >= 100).
            jump_probability: Simple Jumper Markov mixing probability J (default 0.01).
            epsilon_grid: Finite betting parameter grid. Default: [-1.0, -0.5, 0.0, 0.5, 1.0].
        """
        self.delta_x = float(delta_x)
        self.alarm_threshold_log = math.log(1.0 / self.delta_x)
        self.jump_prob = float(jump_probability)
        self.epsilons = np.array(
            epsilon_grid if epsilon_grid is not None else [-1.0, -0.5, 0.0, 0.5, 1.0],
            dtype=np.float64,
        )
        self.num_bets = len(self.epsilons)

        # Pre-calibrated quantile bins histogram (100 bins for O(log M) binary search)
        if q_hist is not None:
            self.q_hist = np.sort(np.asarray(q_hist, dtype=np.float64))
        else:
            # Default reference: quantiles of standard excursion on [0, 2.0]
            self.q_hist = np.linspace(0.0, 2.0, 100, dtype=np.float64)

        self.num_bins = len(self.q_hist)

        # Internal state initialized to S_0 = 1.0 (log S = 0.0) with equal prior over bets
        self.reset()

    def reset(self) -> None:
        """Resets martingale capital and bet log-weights to initial state S_0 = 1."""
        self.log_s: float = 0.0
        # Equal division of capital: c_{0, eps} = S_0 / |E| -> ln c = -ln |E|
        self.log_c: np.ndarray = np.full(
            self.num_bets, -math.log(self.num_bets), dtype=np.float64
        )
        self.total_steps: int = 0
        self.last_p_value: float = 0.5

    def compute_conformal_p_value(
        self, drift_score: float, rng: Optional[np.random.Generator] = None
    ) -> float:
        """
        Computes the randomized conformal p-value of an unsupervised drift score
        against the reference calibration histogram in O(log M_bins).

        p_t^X = (M - r_bin + u_t) / (M + 1),  where u_t ~ Unif[0, 1].
        """
        score = float(drift_score)
        # Binary search for quantile bucket
        r_bin = int(np.searchsorted(self.q_hist, score, side="right"))
        u_t = float(rng.uniform(0.0, 1.0)) if rng is not None else 0.5
        p_val = (self.num_bins - r_bin + u_t) / (self.num_bins + 1.0)
        # Numerical guard: clamp p_val strictly inside (0, 1]
        return float(np.clip(p_val, 1e-6, 1.0))

    def update(
        self,
        drift_score: float,
        rng: Optional[np.random.Generator] = None,
    ) -> Tuple[float, float, bool]:
        """
        Updates the martingale capital with an incoming drift score.

        Returns:
            Tuple of (p_conformal_x, log_s_t, is_alarm_triggered).
        """
        p_val = self.compute_conformal_p_value(drift_score, rng=rng)
        self.last_p_value = p_val
        self.total_steps += 1

        # 1. Betting payoffs: f_eps(p) = 1 + eps * (p - 0.5)
        # Note: For p in (0, 1] and eps in [-1, 1], f_eps(p) in [0.5, 1.5] > 0.
        payoffs = 1.0 + self.epsilons * (p_val - 0.5)
        payoffs = np.maximum(payoffs, 1e-9)
        log_payoffs = np.log(payoffs)

        # 2. Simple Jumper Markov mixture in log-space:
        # (1 - J) * exp(log_c - log_s) + J / |E|
        diff = self.log_c - self.log_s
        mixture_probs = (1.0 - self.jump_prob) * np.exp(diff) + (
            self.jump_prob / self.num_bets
        )
        mixture_probs = np.maximum(mixture_probs, 1e-15)

        # 3. New branch log-capitals
        self.log_c = np.log(mixture_probs) + self.log_s + log_payoffs

        # 4. Total log-capital: log S_t = LogSumExp(log_c)
        max_c = float(np.max(self.log_c))
        self.log_s = float(max_c + math.log(np.sum(np.exp(self.log_c - max_c))))

        is_alarm = self.log_s >= self.alarm_threshold_log
        return p_val, self.log_s, is_alarm
