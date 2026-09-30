"""
System G: Statistical Causal Baseline for CR-LDT V8.

Implements classical causal inference methods on observational and interventional data:
1. Mutual Information & Conditional Mutual Information: I(X; Y | Z).
2. Confounder Detection (Common-Cause Fork: X <- Z -> Y).
3. Collider Detection (V-structure: X -> C <- Y where X indep Y, but X dep Y | C).
4. Interventional Direction Verification: do(X) vs do(Y).
5. Identifiability Awareness (abstains as UNIDENTIFIABLE when Markov equivalent).
"""

from __future__ import annotations
import math
from typing import Dict, List, Tuple, Any, Optional, Set
import numpy as np

from src.causal_discovery.types import (
    CausalHypothesisRecord,
    HypothesisType,
    EpistemicStatus,
    IdentifiabilityStatus,
    VerificationLevel,
    EvidenceLedger,
)


class StatisticalCausalBaseline:
    """
    Non-neural causal discovery engine based on conditional independence,
    information theory, and interventional invariance.
    """

    def __init__(self, independence_threshold: float = 0.02):
        self.independence_threshold = independence_threshold

    def compute_mutual_information(
        self,
        samples: List[Dict[str, int]],
        x_var: str,
        y_var: str,
    ) -> float:
        """Computes discrete mutual information I(X; Y)."""
        N = len(samples)
        if N == 0:
            return 0.0

        counts: Dict[Tuple[int, int], int] = {}
        counts_x: Dict[int, int] = {}
        counts_y: Dict[int, int] = {}

        for s in samples:
            x = s.get(x_var, 0)
            y = s.get(y_var, 0)
            counts[(x, y)] = counts.get((x, y), 0) + 1
            counts_x[x] = counts_x.get(x, 0) + 1
            counts_y[y] = counts_y.get(y, 0) + 1

        mi = 0.0
        for (x, y), n_xy in counts.items():
            p_xy = n_xy / N
            p_x = counts_x[x] / N
            p_y = counts_y[y] / N
            if p_xy > 0 and p_x > 0 and p_y > 0:
                mi += p_xy * math.log2(p_xy / (p_x * p_y))

        return max(0.0, mi)

    def compute_conditional_mutual_information(
        self,
        samples: List[Dict[str, int]],
        x_var: str,
        y_var: str,
        z_var: str,
    ) -> float:
        """Computes discrete conditional mutual information I(X; Y | Z)."""
        N = len(samples)
        if N == 0:
            return 0.0

        counts_xyz: Dict[Tuple[int, int, int], int] = {}
        counts_xz: Dict[Tuple[int, int], int] = {}
        counts_yz: Dict[Tuple[int, int], int] = {}
        counts_z: Dict[int, int] = {}

        for s in samples:
            x = s.get(x_var, 0)
            y = s.get(y_var, 0)
            z = s.get(z_var, 0)
            counts_xyz[(x, y, z)] = counts_xyz.get((x, y, z), 0) + 1
            counts_xz[(x, z)] = counts_xz.get((x, z), 0) + 1
            counts_yz[(y, z)] = counts_yz.get((y, z), 0) + 1
            counts_z[z] = counts_z.get(z, 0) + 1

        cmi = 0.0
        for (x, y, z), n_xyz in counts_xyz.items():
            p_xyz = n_xyz / N
            p_xz = counts_xz[(x, z)] / N
            p_yz = counts_yz[(y, z)] / N
            p_z = counts_z[z] / N
            if p_xyz > 0 and p_xz > 0 and p_yz > 0 and p_z > 0:
                cmi += p_xyz * math.log2((p_z * p_xyz) / (p_xz * p_yz))

        return max(0.0, cmi)

    def test_confounding(
        self,
        samples: List[Dict[str, int]],
        x_var: str,
        y_var: str,
        potential_confounders: List[str],
    ) -> Tuple[bool, Optional[str], float, float]:
        """
        Tests if X <-> Y is confounded by some variable Z in potential_confounders.
        Returns: (is_confounded, confounder_name, unconditional_mi, conditional_mi)
        """
        raw_mi = self.compute_mutual_information(samples, x_var, y_var)
        if raw_mi < self.independence_threshold:
            # Independent to begin with
            return False, None, raw_mi, raw_mi

        for z in potential_confounders:
            if z in (x_var, y_var):
                continue
            cmi = self.compute_conditional_mutual_information(samples, x_var, y_var, z)
            # If conditional MI drops substantially below threshold or drops by >75%
            if cmi < self.independence_threshold or (raw_mi > 0.05 and cmi / raw_mi < 0.20):
                return True, z, raw_mi, cmi

        return False, None, raw_mi, raw_mi

    def test_collider(
        self,
        samples: List[Dict[str, int]],
        x_var: str,
        y_var: str,
        candidate_collider: str,
    ) -> Tuple[bool, float, float]:
        """
        Tests if candidate_collider C is a collider: X -> C <- Y.
        In a collider, X and Y are unconditionally independent (I(X;Y) ~ 0),
        but conditionally dependent given C (I(X;Y | C) >> 0).
        """
        raw_mi = self.compute_mutual_information(samples, x_var, y_var)
        cmi = self.compute_conditional_mutual_information(samples, x_var, y_var, candidate_collider)

        is_collider = (raw_mi < self.independence_threshold and cmi >= self.independence_threshold * 1.5)
        return is_collider, raw_mi, cmi

    def evaluate_interventions(
        self,
        interventional_samples: List[Dict[str, Any]],
        x_var: str,
        y_var: str,
    ) -> Tuple[float, float, str]:
        """
        Evaluates causal effect using do(X) and do(Y) interventional traces.
        Returns: (effect_x_on_y, effect_y_on_x, inferred_direction: 'X->Y', 'Y->X', or 'NONE')
        """
        # Collect do(X=1) vs do(X=0)
        y_given_do_x1 = [s[y_var] for s in interventional_samples if s.get(f"do_{x_var}") == 1 and y_var in s]
        y_given_do_x0 = [s[y_var] for s in interventional_samples if s.get(f"do_{x_var}") == 0 and y_var in s]

        # Collect do(Y=1) vs do(Y=0)
        x_given_do_y1 = [s[x_var] for s in interventional_samples if s.get(f"do_{y_var}") == 1 and x_var in s]
        x_given_do_y0 = [s[x_var] for s in interventional_samples if s.get(f"do_{y_var}") == 0 and x_var in s]

        effect_x_on_y = 0.0
        if y_given_do_x1 and y_given_do_x0:
            effect_x_on_y = float(np.mean(y_given_do_x1) - np.mean(y_given_do_x0))

        effect_y_on_x = 0.0
        if x_given_do_y1 and x_given_do_y0:
            effect_y_on_x = float(np.mean(x_given_do_y1) - np.mean(x_given_do_y0))

        if abs(effect_x_on_y) > 0.20 and abs(effect_y_on_x) < 0.10:
            direction = "X->Y"
        elif abs(effect_y_on_x) > 0.20 and abs(effect_x_on_y) < 0.10:
            direction = "Y->X"
        elif abs(effect_x_on_y) > 0.20 and abs(effect_y_on_x) > 0.20:
            direction = "BIDIRECTIONAL_OR_FEEDBACK"
        else:
            direction = "NONE"

        return effect_x_on_y, effect_y_on_x, direction
