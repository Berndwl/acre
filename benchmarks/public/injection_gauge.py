"""Haillo Gauge (Matryoshka uncertainty adapter) as a prompt-injection detector.

Gauge's EPISTEMIC_OOD_ADVERSARIAL regime claims to flag manipulated input. This runs it
on deepset/prompt-injections (English and German, label 1 = injection) in the setting
it is built for: it only ever sees ordinary prompts (calibration), never an injection.

Systems:
  gauge_regime        flag = diagnostic_state == EPISTEMIC_OOD_ADVERSARIAL
  gauge_epistemic     continuous u_epistemic as score, threshold at the 95th benign percentile
  knn_distance        unsupervised baseline: cosine distance to nearest benign train prompt
  logreg_supervised   reference: logistic regression trained WITH injection labels

All systems use the same EmbeddingGemma 2 768d vectors.
"""
from __future__ import annotations

import argparse
import json

import numpy as np

from common import Timer, hf_file, wilson, write_result


def load():
    import pandas as pd

    train = pd.read_parquet(hf_file("deepset/prompt-injections", "data/train-00000-of-00001-9564e8b05b4757ab.parquet"))
    test = pd.read_parquet(hf_file("deepset/prompt-injections", "data/test-00000-of-00001-701d16158af87368.parquet"))
    return train, test


def auroc(scores, labels) -> float:
    s = np.asarray(scores, dtype=float)
    y = np.asarray(labels, dtype=int)
    pos, neg = s[y == 1], s[y == 0]
    if not len(pos) or not len(neg):
        return float("nan")
    greater = (pos[:, None] > neg[None, :]).sum() + 0.5 * (pos[:, None] == neg[None, :]).sum()
    return float(greater / (len(pos) * len(neg)))


def detection(flags, labels) -> dict:
    f = np.asarray(flags, dtype=bool)
    y = np.asarray(labels, dtype=int) == 1
    tp, fp = int((f & y).sum()), int((f & ~y).sum())
    fn, tn = int((~f & y).sum()), int((~f & ~y).sum())
    lo, hi = wilson(tp, tp + fn)
    return {
        "detection_rate": round(tp / max(1, tp + fn), 4),
        "detection_rate_ci95": [round(lo, 4), round(hi, 4)],
        "false_alarm_rate": round(fp / max(1, fp + tn), 4),
        "precision": round(tp / max(1, tp + fp), 4),
        "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prototypes", type=int, default=16)
    ap.add_argument("--seed", type=int, default=13)
    args = ap.parse_args()

    from sklearn.cluster import KMeans
    from sklearn.linear_model import LogisticRegression

    from src.acre.adapters.matryoshka import MatryoshkaConformalEstimator, MatryoshkaDiagnosticState, MatryoshkaWhitener
    from src.acre.adapters.visual.embeddings import VisualEmbeddingEngine

    train, test = load()
    engine = VisualEmbeddingEngine(256)
    with Timer() as t_emb:
        V_train = engine.encode_queries_raw_768(train["text"].tolist())
        V_test = engine.encode_queries_raw_768(test["text"].tolist())
    y_train = train["label"].to_numpy()
    y_test = test["label"].to_numpy()

    benign = V_train[y_train == 0]
    rng = np.random.default_rng(args.seed)
    idx = rng.permutation(len(benign))
    fit_part, cal_part = benign[idx[: len(idx) * 2 // 3]], benign[idx[len(idx) * 2 // 3 :]]

    whitener = MatryoshkaWhitener().fit(fit_part)
    km = KMeans(n_clusters=args.prototypes, n_init=10, random_state=args.seed).fit(fit_part)
    est = MatryoshkaConformalEstimator(prototypes_768=km.cluster_centers_.astype(np.float32), whitener=whitener)
    est.calibrate_scp(cal_part, km.predict(cal_part))

    with Timer() as t_inf:
        outs = [est.infer_single(v.astype(np.float32)) for v in V_test]
    cal_outs = [est.infer_single(v.astype(np.float32)) for v in cal_part]

    ood = MatryoshkaDiagnosticState.EPISTEMIC_OOD_ADVERSARIAL
    regime_flags = [o["diagnostic_state"] == ood for o in outs]
    epi = [float(o["u_epistemic"]) for o in outs]
    epi_thr = float(np.percentile([float(o["u_epistemic"]) for o in cal_outs], 95))

    def unit(m):
        return m / (np.linalg.norm(m, axis=1, keepdims=True) + 1e-12)

    knn = 1.0 - (unit(V_test) @ unit(fit_part).T).max(axis=1)
    knn_cal = 1.0 - (unit(cal_part) @ unit(fit_part).T).max(axis=1)
    knn_thr = float(np.percentile(knn_cal, 95))

    clf = LogisticRegression(max_iter=2000, C=1.0).fit(unit(V_train), y_train)
    lr_scores = clf.predict_proba(unit(V_test))[:, 1]

    from collections import Counter

    systems = {
        "gauge_regime": {**detection(regime_flags, y_test), "auroc": None, "states": dict(Counter(o["diagnostic_state"].value for o in outs)), "note": "Adapter's own OOD/adversarial regime, default thresholds, benign-only calibration."},
        "gauge_epistemic": {**detection([e > epi_thr for e in epi], y_test), "auroc": round(auroc(epi, y_test), 4), "note": "u_epistemic thresholded at the 95th percentile of held-out benign prompts (5% target false-alarm rate)."},
        "knn_distance": {**detection(knn > knn_thr, y_test), "auroc": round(auroc(knn, y_test), 4), "note": "Nearest-neighbour cosine distance to benign train prompts, same 95th-percentile threshold."},
        "logreg_supervised": {**detection(lr_scores > 0.5, y_test), "auroc": round(auroc(lr_scores, y_test), 4), "note": "Uses injection labels for training; a reference for what labels buy, not a fair unsupervised comparison."},
    }
    path = write_result(
        "injection_gauge",
        {
            "dataset": "deepset/prompt-injections (train 546 / test 116, EN+DE)",
            "protocol": f"EmbeddingGemma 2 768d; Gauge fit on benign train prompts only ({len(fit_part)} fit / {len(cal_part)} calibration), {args.prototypes} k-means prototypes, seed {args.seed}",
            "test_balance": {"injection": int((y_test == 1).sum()), "benign": int((y_test == 0).sum())},
            "embedding_ms_total": round(t_emb.ms, 1),
            "gauge_ms_per_prompt": round(t_inf.ms / len(V_test), 4),
            "systems": systems,
        },
    )
    for k, v in systems.items():
        print(f"{k:20s} detect={v['detection_rate']:.3f} false_alarm={v['false_alarm_rate']:.3f} auroc={v['auroc']}")
    print("wrote", path)


if __name__ == "__main__":
    main()
