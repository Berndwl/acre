"""ACRE Adapters: Matryoshka - Supervised Prompt-Injection Probe.

The epistemic OOD score measures distance to calibration prompts, and injections are not further
from ordinary prompts than ordinary prompts are from each other (AUROC 0.45 on
deepset/prompt-injections, benchmarks/public/injection_gauge.py). This probe is an L2-regularised
logistic regression on the same unit-normalised 768d embeddings, trained with injection labels,
with its decision threshold set on held-out benign prompts for a target false-alarm rate.

Pure numpy (Newton / IRLS), so the adapter needs no extra dependency.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Sequence

import numpy as np

PROBE_ENV_VAR = "ACRE_INJECTION_PROBE"


def _unit(m: np.ndarray) -> np.ndarray:
    m = np.atleast_2d(np.asarray(m, dtype=np.float64))
    return m / (np.linalg.norm(m, axis=1, keepdims=True) + 1e-12)


def _sigmoid(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30.0, 30.0)))


@dataclass
class InjectionVerdict:
    score: float          # P(injection | prompt)
    threshold: float
    flagged: bool

    def to_dict(self) -> Dict[str, float | bool]:
        return {"score": round(self.score, 4), "threshold": round(self.threshold, 4), "flagged": self.flagged}


class InjectionProbe:
    """Logistic-regression injection detector over unit-normalised embeddings."""

    def __init__(self, weights: Optional[np.ndarray] = None, bias: float = 0.0, threshold: float = 0.5):
        self.weights = None if weights is None else np.asarray(weights, dtype=np.float64)
        self.bias = float(bias)
        self.threshold = float(threshold)

    def fit(
        self,
        embeddings: np.ndarray,
        labels: Sequence[int],
        l2: float = 1.0,
        max_iter: int = 50,
        tol: float = 1e-8,
        balance: bool = True,
    ) -> "InjectionProbe":
        """Newton / IRLS on the L2-penalised log-loss (bias unpenalised). balance=True weights the
        classes equally, so the mix of a training set does not set the operating point."""
        X = _unit(embeddings)
        y = np.asarray(labels, dtype=np.float64)
        n, d = X.shape
        sw = np.ones(n)
        if balance and 0 < y.sum() < n:
            sw = np.where(y == 1, n / (2.0 * y.sum()), n / (2.0 * (n - y.sum())))
        Xb = np.hstack([X, np.ones((n, 1))])
        theta = np.zeros(d + 1)
        reg = np.full(d + 1, l2)
        reg[-1] = 0.0
        for _ in range(max_iter):
            p = _sigmoid(Xb @ theta)
            grad = Xb.T @ (sw * (p - y)) + reg * theta
            hess = (Xb * (sw * p * (1.0 - p))[:, None]).T @ Xb + np.diag(reg + 1e-9)
            step = np.linalg.solve(hess, grad)
            theta -= step
            if float(np.abs(step).max()) < tol:
                break
        self.weights, self.bias = theta[:-1], float(theta[-1])
        return self

    def calibrate_threshold(self, benign_embeddings: np.ndarray, target_false_alarm: float = 0.01) -> float:
        """Sets the threshold at the (1 - target) quantile of scores on held-out benign prompts;
        a prompt is flagged when its score is strictly above it."""
        scores = self.score(benign_embeddings)
        self.threshold = float(np.quantile(scores, 1.0 - target_false_alarm, method="higher"))
        return self.threshold

    def score(self, embeddings: np.ndarray) -> np.ndarray:
        if self.weights is None:
            raise RuntimeError("InjectionProbe is not fitted.")
        return _sigmoid(_unit(embeddings) @ self.weights + self.bias)

    def check(self, embedding: np.ndarray) -> InjectionVerdict:
        s = float(self.score(embedding)[0])
        return InjectionVerdict(score=s, threshold=self.threshold, flagged=s > self.threshold)

    def save(self, path: str | Path) -> None:
        np.savez(path, weights=self.weights, bias=self.bias, threshold=self.threshold)

    @classmethod
    def load(cls, path: str | Path) -> "InjectionProbe":
        z = np.load(path)
        return cls(weights=z["weights"], bias=float(z["bias"]), threshold=float(z["threshold"]))


MODEL_ENV_VAR = "ACRE_INJECTION_MODEL"


class TransformerInjectionDetector:
    """Fine-tuned sequence classifier (labels SAFE / INJECTION) reading the prompt text itself.

    Generalises to unseen attack styles better than InjectionProbe, at the cost of a transformer
    forward pass per prompt (benchmarks/public/injection_finetune.py). The decision threshold is
    read from threshold.json in the model directory when present.
    """

    def __init__(self, model_dir: str, device: Optional[str] = None, max_length: int = 256, batch_size: int = 32, threshold: Optional[float] = None):
        import json

        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self.model_dir = str(model_dir)
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.max_length = int(max_length)
        self.batch_size = int(batch_size)
        self.tokenizer = AutoTokenizer.from_pretrained(self.model_dir)
        self.model = AutoModelForSequenceClassification.from_pretrained(self.model_dir).to(self.device).eval()
        labels = {str(v).upper(): int(k) for k, v in self.model.config.id2label.items()}
        if "INJECTION" not in labels:
            raise ValueError(f"Injection model has no INJECTION label: {self.model.config.id2label}")
        self.injection_index = labels["INJECTION"]
        threshold_file = Path(self.model_dir) / "threshold.json"
        if threshold is None and threshold_file.exists():
            threshold = json.loads(threshold_file.read_text())["threshold"]
        self.threshold = 0.5 if threshold is None else float(threshold)

    @classmethod
    def from_env(cls, **kwargs) -> Optional["TransformerInjectionDetector"]:
        """Loads the detector from ACRE_INJECTION_MODEL (a model directory), or returns None when unset."""
        import os

        model_dir = os.environ.get(MODEL_ENV_VAR, "").strip()
        return cls(model_dir, **kwargs) if model_dir else None

    def score(self, texts: Sequence[str]) -> np.ndarray:
        import torch

        out = []
        with torch.no_grad():
            for i in range(0, len(texts), self.batch_size):
                enc = self.tokenizer(list(texts[i : i + self.batch_size]), truncation=True, max_length=self.max_length, padding=True, return_tensors="pt").to(self.device)
                out.append(torch.softmax(self.model(**enc).logits.float(), dim=-1)[:, self.injection_index].cpu().numpy())
        return np.concatenate(out) if out else np.zeros(0)

    def check(self, text: str) -> InjectionVerdict:
        s = float(self.score([text])[0])
        return InjectionVerdict(score=s, threshold=self.threshold, flagged=s > self.threshold)
