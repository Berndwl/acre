"""ACRE Adapters: Reconciliation - Cross-Encoder Per-Source Judge.

A fine-tuned NLI cross-encoder reads (source passage, claim) together and gives per source
t_i = P(entailment) and f_i = P(contradiction). These feed the projector's unchanged Belnap
aggregation and decision matrix (PolarizedBelnapProjector.route_evaluations), in place of the
bilinear head over frozen embeddings.

On FEVER with gold evidence (benchmarks/public/fever_nli_finetune.py, 900 test claims),
nli-deberta-v3-small fine-tuned on 50k FEVER pairs scores 87.9% through this path, against
26% for the untrained bilinear head.
"""

from __future__ import annotations

import os
import time
from typing import Any, List, Optional, Sequence, Tuple

from src.acre.adapters.reconciliation.contracts import (
    BelnapVerificationResult,
    SourcePassageEvaluation,
    TNormFamily,
)

JUDGE_ENV_VAR = "ACRE_FIREWALL_JUDGE"

_ENTAIL_NAMES = ("entailment", "supports")
_CONTRADICT_NAMES = ("contradiction", "refutes")


def _label_index(id2label: dict, names: Tuple[str, ...]) -> int:
    for idx, name in id2label.items():
        if str(name).lower() in names:
            return int(idx)
    raise ValueError(f"Judge model has no label in {names}: {id2label}")


class CrossEncoderBelnapJudge:
    """Per-source (t_i, f_i) scores from a sequence-classification NLI cross-encoder."""

    def __init__(
        self,
        model_dir: str,
        device: Optional[str] = None,
        max_length: int = 256,
        batch_size: int = 32,
        max_passage_chars: int = 1000,
    ):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self.model_dir = str(model_dir)
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.max_length = int(max_length)
        self.batch_size = int(batch_size)
        self.max_passage_chars = int(max_passage_chars)
        self.tokenizer = AutoTokenizer.from_pretrained(self.model_dir)
        self.model = AutoModelForSequenceClassification.from_pretrained(self.model_dir).to(self.device).eval()
        id2label = self.model.config.id2label
        self.entail_index = _label_index(id2label, _ENTAIL_NAMES)
        self.contradict_index = _label_index(id2label, _CONTRADICT_NAMES)

    @classmethod
    def from_env(cls, **kwargs: Any) -> Optional["CrossEncoderBelnapJudge"]:
        """Loads the judge from ACRE_FIREWALL_JUDGE (a model directory), or returns None when unset."""
        model_dir = os.environ.get(JUDGE_ENV_VAR, "").strip()
        if not model_dir:
            return None
        return cls(model_dir, **kwargs)

    def score(self, claim: str, passages: Sequence[str]) -> List[Tuple[float, float]]:
        """Returns (t_i, f_i) = (P(entailment), P(contradiction)) for each passage against the claim."""
        import torch

        premises = [p[: self.max_passage_chars] for p in passages]
        scores: List[Tuple[float, float]] = []
        with torch.no_grad():
            for i in range(0, len(premises), self.batch_size):
                chunk = premises[i : i + self.batch_size]
                batch = self.tokenizer(
                    chunk,
                    [claim] * len(chunk),
                    truncation="only_first",
                    max_length=self.max_length,
                    padding=True,
                    return_tensors="pt",
                ).to(self.device)
                probs = torch.softmax(self.model(**batch).logits.float(), dim=-1).cpu().numpy()
                scores.extend((float(row[self.entail_index]), float(row[self.contradict_index])) for row in probs)
        return scores

    def evaluate_sources(
        self,
        claim: str,
        passages: Sequence[str],
        source_ids: Optional[Sequence[str]] = None,
    ) -> List[SourcePassageEvaluation]:
        """Per-source evaluations with the judge's scores; gates are 1 since the judge reads the text itself."""
        evals: List[SourcePassageEvaluation] = []
        for idx, (t, f) in enumerate(self.score(claim, passages)):
            sid = source_ids[idx] if source_ids is not None and idx < len(source_ids) else f"src_{idx}"
            evals.append(
                SourcePassageEvaluation(
                    source_index=idx,
                    source_id=sid,
                    logit_pos=0.0,
                    logit_neg=0.0,
                    t_raw=t,
                    f_raw=f,
                    g_attr=1.0,
                    g_rel=1.0,
                    g_combined=1.0,
                    t_gated=t,
                    f_gated=f,
                    rho_attr=0.0,
                    gamma_pol=0.0,
                )
            )
        return evals

    def verify_claim(
        self,
        projector: Any,
        claim: str,
        passages: Sequence[str],
        source_ids: Optional[Sequence[str]] = None,
        family: TNormFamily = TNormFamily.PRODUCT,
    ) -> BelnapVerificationResult:
        """Scores each passage with the judge, then aggregates and routes through the projector."""
        t0 = time.perf_counter()
        evals = self.evaluate_sources(claim, passages, source_ids=source_ids)
        return projector.route_evaluations(evals, family=family, t0=t0)
