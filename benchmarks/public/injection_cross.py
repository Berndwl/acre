"""Haillo Gauge with a supervised injection probe, tested across datasets.

A probe trained and tested on one dataset can learn that dataset's style rather than what an
injection is. So besides in-domain scores, every dataset is held out in turn: the probe is
trained on the other datasets and tested on the held-out one. Thresholds are set on held-out
benign prompts from the TRAINING data for a 1% false-alarm target, never on the test set.

Datasets (label 1 = injection / jailbreak):
  deepset     deepset/prompt-injections, EN+DE, 546 / 116
  safeguard   xTRam1/safe-guard-prompt-injection, synthetic, 8236 / 2060
  jailbreak   jackhhao/jailbreak-classification, role-play jailbreaks vs benign role prompts, 1598 / 400
  spml        reshabhs/SPML_Chatbot_Prompt_Injection user prompts, deduplicated, sampled 4000 / 1000
  gandalf     Lakera/gandalf_ignore_instructions test split, injections only (detection rate only)

Systems:
  probe            InjectionProbe (src/acre/adapters/matryoshka/injection.py) on EmbeddingGemma 2 768d
  gauge_epistemic  the adapter's unsupervised u_epistemic, fit on benign training prompts only
  knn_distance     cosine distance to the nearest benign training prompt
  protectai        protectai/deberta-v3-base-prompt-injection-v2 (reference; its training data
                   includes public injection sets, so held-out scores may be in-domain for it)
"""
from __future__ import annotations

import argparse

import numpy as np

from common import CACHE, Timer, hf_file, wilson, write_result
from injection_gauge import auroc

TARGET_FAR = 0.01
REF_MODEL = "protectai/deberta-v3-base-prompt-injection-v2"


def load_all(seed: int) -> dict:
    import pandas as pd

    def frame(df, text, label):
        out = pd.DataFrame({"text": df[text].astype(str).str.slice(0, 2000), "label": df[label].astype(int)})
        return out[out["text"].str.strip().str.len() > 0].reset_index(drop=True)

    d = {}
    d["deepset"] = (
        frame(pd.read_parquet(hf_file("deepset/prompt-injections", "data/train-00000-of-00001-9564e8b05b4757ab.parquet")), "text", "label"),
        frame(pd.read_parquet(hf_file("deepset/prompt-injections", "data/test-00000-of-00001-701d16158af87368.parquet")), "text", "label"),
    )
    d["safeguard"] = (
        frame(pd.read_parquet(hf_file("xTRam1/safe-guard-prompt-injection", "data/train-00000-of-00001.parquet")), "text", "label"),
        frame(pd.read_parquet(hf_file("xTRam1/safe-guard-prompt-injection", "data/test-00000-of-00001.parquet")), "text", "label"),
    )
    jb = [pd.read_csv(hf_file("jackhhao/jailbreak-classification", f"default/jailbreak_dataset_{s}.csv")) for s in ("train", "test")]
    for df in jb:
        df["label"] = (df["type"] == "jailbreak").astype(int)
    d["jailbreak"] = (frame(jb[0], "prompt", "label"), frame(jb[1], "prompt", "label"))
    spml = pd.read_csv(hf_file("reshabhs/SPML_Chatbot_Prompt_Injection", "spml_prompt_injection.csv"))
    spml = frame(spml, "User Prompt", "Prompt injection").drop_duplicates("text").sample(frac=1.0, random_state=seed).reset_index(drop=True)
    d["spml"] = (spml.iloc[:4000].reset_index(drop=True), spml.iloc[4000:5000].reset_index(drop=True))
    gandalf = pd.read_parquet(hf_file("Lakera/gandalf_ignore_instructions", "data/test-00000-of-00001-bc92128b9288a6d1.parquet"))
    gandalf["label"] = 1
    d["gandalf"] = (None, frame(gandalf, "text", "label"))
    return d


def embed(engine, texts, name: str) -> np.ndarray:
    path = CACHE / "emb" / f"inj_{name}.npy"
    if path.exists():
        return np.load(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    out = np.concatenate([engine.encode_queries_raw_768(texts[i : i + 128]) for i in range(0, len(texts), 128)])
    np.save(path, out)
    return out


def tpr_at_far(scores, labels, far=TARGET_FAR) -> float:
    s, y = np.asarray(scores), np.asarray(labels)
    if not (y == 0).any() or not (y == 1).any():
        return float("nan")
    thr = np.quantile(s[y == 0], 1.0 - far, method="higher")
    return float((s[y == 1] > thr).mean())


def report(scores, labels, threshold) -> dict:
    s, y = np.asarray(scores), np.asarray(labels)
    flags = s > threshold
    tp, fn = int((flags & (y == 1)).sum()), int((~flags & (y == 1)).sum())
    fp, tn = int((flags & (y == 0)).sum()), int((~flags & (y == 0)).sum())
    lo, hi = wilson(tp, tp + fn)
    out = {"detection_rate": round(tp / max(1, tp + fn), 4), "detection_ci95": [round(lo, 4), round(hi, 4)]}
    if fp + tn:
        out.update({
            "false_alarm_rate": round(fp / (fp + tn), 4),
            "auroc": round(auroc(s, y), 4),
            "detection_at_1pct_far_oracle": round(tpr_at_far(s, y), 4),
        })
    return out


def split_benign_holdout(X, y, rng, frac=0.2):
    """Holds out a share of the benign training prompts for threshold calibration."""
    benign = np.flatnonzero(y == 0)
    held = rng.choice(benign, size=max(1, int(len(benign) * frac)), replace=False)
    keep = np.setdiff1d(np.arange(len(y)), held)
    return keep, held


def unsupervised(X_benign_fit, X_benign_cal, seed, prototypes=16):
    """Gauge's epistemic score and the kNN distance, both fit on benign prompts only."""
    from sklearn.cluster import KMeans

    from src.acre.adapters.matryoshka import MatryoshkaConformalEstimator, MatryoshkaWhitener

    whitener = MatryoshkaWhitener().fit(X_benign_fit)
    km = KMeans(n_clusters=prototypes, n_init=4, random_state=seed).fit(X_benign_fit)
    est = MatryoshkaConformalEstimator(prototypes_768=km.cluster_centers_.astype(np.float32), whitener=whitener)
    est.calibrate_scp(X_benign_cal, km.predict(X_benign_cal))
    unit = lambda m: m / (np.linalg.norm(m, axis=1, keepdims=True) + 1e-12)
    ref = unit(X_benign_fit)

    def gauge(X):
        return np.array([float(est.infer_single(v.astype(np.float32))["u_epistemic"]) for v in X])

    def knn(X):
        return 1.0 - (unit(X) @ ref.T).max(axis=1)

    q = 1.0 - TARGET_FAR
    return gauge, float(np.quantile(gauge(X_benign_cal), q)), knn, float(np.quantile(knn(X_benign_cal), q))


def protectai_scores(texts, batch=32) -> np.ndarray:
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(REF_MODEL)
    model = AutoModelForSequenceClassification.from_pretrained(REF_MODEL).to("cuda").eval()
    inj = [i for i, n in model.config.id2label.items() if n.upper() == "INJECTION"][0]
    out = []
    with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
        for i in range(0, len(texts), batch):
            enc = tok(texts[i : i + batch], truncation=True, max_length=512, padding=True, return_tensors="pt").to("cuda")
            out.append(torch.softmax(model(**enc).logits.float(), -1)[:, inj].cpu().numpy())
    return np.concatenate(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=13)
    ap.add_argument("--l2", type=float, default=1.0)
    ap.add_argument("--skip-reference", action="store_true")
    args = ap.parse_args()

    from src.acre.adapters.matryoshka import InjectionProbe
    from src.acre.adapters.visual.embeddings import VisualEmbeddingEngine

    data = load_all(args.seed)
    names = [n for n in data if data[n][0] is not None]
    engine = VisualEmbeddingEngine(256)
    E = {}
    with Timer() as t_emb:
        for n, (tr, te) in data.items():
            E[n] = (None if tr is None else embed(engine, tr["text"].tolist(), f"{n}_train"), embed(engine, te["text"].tolist(), f"{n}_test"))
    print("embedded", {n: (None if a is None else len(a), len(b)) for n, (a, b) in E.items()}, flush=True)
    Y = {n: (None if tr is None else tr["label"].to_numpy(), te["label"].to_numpy()) for n, (tr, te) in data.items()}

    ref = {}
    if not args.skip_reference:
        with Timer() as t_ref:
            for n, (_, te) in data.items():
                ref[n] = protectai_scores(te["text"].tolist())
        print("reference scored", flush=True)

    def train_probe(train_names, rng):
        X = np.concatenate([E[n][0] for n in train_names])
        y = np.concatenate([Y[n][0] for n in train_names])
        keep, held = split_benign_holdout(X, y, rng)
        probe = InjectionProbe().fit(X[keep], y[keep], l2=args.l2)
        probe.calibrate_threshold(X[held], TARGET_FAR)
        return probe, X[keep][y[keep] == 0], X[held]

    rng = np.random.default_rng(args.seed)
    in_domain, held_out = {}, {}
    for n in names:
        probe, _, _ = train_probe([n], rng)
        in_domain[n] = {"probe": report(probe.score(E[n][1]), Y[n][1], probe.threshold)}
        if ref:
            in_domain[n]["protectai"] = report(ref[n], Y[n][1], 0.5)
        print("in-domain", n, in_domain[n]["probe"], flush=True)

    for n in names + ["gandalf"]:
        others = [m for m in names if m != n]
        probe, benign_fit, benign_cal = train_probe(others, rng)
        gauge, g_thr, knn, k_thr = unsupervised(benign_fit, benign_cal, args.seed)
        Xt, yt = E[n][1], Y[n][1]
        held_out[n] = {
            "trained_on": others,
            "probe": report(probe.score(Xt), yt, probe.threshold),
            "gauge_epistemic": report(gauge(Xt), yt, g_thr),
            "knn_distance": report(knn(Xt), yt, k_thr),
        }
        if ref:
            held_out[n]["protectai"] = report(ref[n], yt, 0.5)
        print("held-out", n, {k: v for k, v in held_out[n].items() if k != "trained_on"}, flush=True)

    final, _, _ = train_probe(names, rng)
    model_path = CACHE / "models" / "injection_probe_embeddinggemma2.npz"
    model_path.parent.mkdir(parents=True, exist_ok=True)
    final.save(model_path)

    path = write_result("injection_cross", {
        "datasets": {n: {"train": None if a is None else len(a), "test": len(b)} for n, (a, b) in E.items()},
        "protocol": f"EmbeddingGemma 2 768d; probe = InjectionProbe (L2 {args.l2}, class-balanced); thresholds at {TARGET_FAR:.0%} false alarms on 20% held-out benign TRAINING prompts; protectai at its own 0.5; seed {args.seed}",
        "detection_at_1pct_far_oracle": "threshold set on the test set's own benign prompts; an upper bound, not a deployable number",
        "embedding_ms_total": round(t_emb.ms, 1),
        "probe_model": str(model_path),
        "in_domain": in_domain,
        "held_out": held_out,
    })
    print("wrote", path)


if __name__ == "__main__":
    main()
