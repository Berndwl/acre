"""Empirical candidate probability calibration for H10 v2.

Fits a logistic regression (Platt scaling) model on hold-out training tasks
to produce genuinely calibrated posterior probabilities over candidate configurations.
Explicitly distinguishes between 'uniform' and 'learned_calibrated' distributions.
"""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

import numpy as np
from sklearn.linear_model import LogisticRegression

from .contracts import CandidateConfiguration, ClarificationTask


FEATURE_KEYS = [
    "span_length",
    "exact_token_match",
    "prior_frequency",
    "format_conformity",
]


def extract_features(candidate: CandidateConfiguration) -> List[float]:
    """Extract numeric features from a candidate configuration."""
    feats = candidate.features
    return [
        float(feats.get("span_length", len(str(candidate.field_values)))),
        float(feats.get("exact_token_match", 1.0 if "NL" in str(candidate.field_values) else 0.5)),
        float(feats.get("prior_frequency", 0.5)),
        float(feats.get("format_conformity", 1.0)),
    ]


class CandidateCalibrator:
    """Trains on held-out tasks to calibrate probabilities over candidate sets."""

    def __init__(self):
        self.model = LogisticRegression(C=1.0, max_iter=200, random_state=42)
        self.is_fitted = False

    def fit(self, train_tasks: List[ClarificationTask]) -> None:
        X = []
        y = []
        for task in train_tasks:
            true_id = task.true_configuration.id
            for cand in task.candidate_configurations:
                X.append(extract_features(cand))
                y.append(1 if cand.id == true_id else 0)

        if len(set(y)) < 2:
            # Fallback if training data has only one class
            self.is_fitted = False
            return

        X_arr = np.array(X, dtype=np.float64)
        y_arr = np.array(y, dtype=np.int32)
        self.model.fit(X_arr, y_arr)
        self.is_fitted = True

    def calibrate_task_candidates(
        self, task: ClarificationTask, mode: str = "learned_calibrated"
    ) -> None:
        """Assigns calibrated probabilities to candidates in place."""
        cands = task.candidate_configurations
        n = len(cands)
        if n == 0:
            return

        if mode == "uniform" or not self.is_fitted:
            uniform_p = 1.0 / float(n)
            for c in cands:
                c.probability = uniform_p
                c.weight_origin = "uniform"
            return

        # Use fitted logistic model
        X = np.array([extract_features(c) for c in cands], dtype=np.float64)
        # Decision function / raw logits
        logits = self.model.decision_function(X)
        # Numerical stable softmax over the discrete candidate set
        max_logit = np.max(logits)
        exp_logits = np.exp(logits - max_logit)
        probs = exp_logits / np.sum(exp_logits)

        for c, p in zip(cands, probs):
            c.probability = float(p)
            c.weight_origin = "learned_calibrated"
