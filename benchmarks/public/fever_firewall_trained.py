"""Firewall experiment: can the Belnap adapter score well on FEVER once it is trained?

Same 900 test claims and 300 calibration claims as fever_firewall.py (same seed). New systems:

  firewall_trained     the adapter's own PolarizedBelnapProjector, its 74K parameters trained
                       on FEVER train claims (the adapter ships without a training loop, so the
                       forward pass is mirrored in torch, trained, and copied back). Inference
                       and routing are the unmodified adapter code.
  probe_logreg         ceiling check for frozen embeddings: logistic regression on
                       [u, v, |u-v|, u*v]; no Belnap structure.
  nli_belnap           per source: cross-encoder NLI gives t_i = P(entail), f_i = P(contradict);
                       the adapter's aggregation and decision matrix turn those into a Belnap
                       state. Default thresholds, and thresholds tuned on the calibration claims.
"""
from __future__ import annotations

import argparse
import json
import random
from typing import Dict, List

import numpy as np

from common import CACHE, Timer, hf_file, write_result
from fever_firewall import LABELS, LABEL_TO_STATE, STATE_TO_LABEL, load, sentences, summarise

TARGET = {"SUPPORTS": (1.0, 0.0), "REFUTES": (0.0, 1.0), "NOT ENOUGH INFO": (0.0, 0.0)}


def load_train(n_per_label: int, seed: int) -> List[dict]:
    rows = [json.loads(l) for l in hf_file("copenlu/fever_gold_evidence", "train.jsonl").open(encoding="utf-8")]
    rng = random.Random(seed)
    rng.shuffle(rows)
    out = []
    for lab in LABELS:
        out += [r for r in rows if r["label"] == lab and r.get("evidence")][:n_per_label]
    rng.shuffle(out)
    return out


def embed(rows, engine, name: str):
    """Claim and source vectors, cached on disk per row set."""
    path = CACHE / f"fever_emb_{name}.npz"
    srcs = [[s[:1000] for s in sentences(r)[:5]] for r in rows]  # a few FEVER "sentences" run to 38k chars
    if path.exists():
        z = np.load(path)
        return z["claims"], z["sents"], z["offsets"]
    texts = [r["claim"] for r in rows]
    claims = np.concatenate([engine.encode_queries(texts[i : i + 256]) for i in range(0, len(texts), 256)])
    flat = [s for ss in srcs for s in ss]
    sents = np.concatenate([engine.encode_passages(flat[i : i + 256]) for i in range(0, len(flat), 256)])
    offsets = np.cumsum([0] + [len(ss) for ss in srcs])
    np.savez(path, claims=claims, sents=sents, offsets=offsets)
    return claims, sents, offsets


def padded(claims, sents, offsets, max_src=5):
    n, d = claims.shape
    V = np.zeros((n, max_src, d), dtype=np.float32)
    M = np.zeros((n, max_src), dtype=np.float32)
    for i in range(n):
        s = sents[offsets[i] : offsets[i + 1]][:max_src]
        V[i, : len(s)] = s
        M[i, : len(s)] = 1.0
    return V, M


def train_projector(projector, train_emb, train_rows, dev_emb, dev_rows, epochs: int, seed: int) -> Dict:
    """Mirrors PolarizedBelnapProjector.evaluate_pair + PRODUCT aggregation in torch (no anchors:
    de-projection is identity, attribute gate 1, polarity 0) and trains every parameter."""
    import torch

    torch.manual_seed(seed)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    P = {k: torch.tensor(np.asarray(getattr(projector, k), dtype=np.float32), device=dev, requires_grad=True)
         for k in ("U_pos", "V_pos", "U_neg", "V_neg", "w_diag_pos", "w_diag_neg", "b_pos", "b_neg", "tau_pos_raw", "tau_neg_raw")}

    def forward(u, V, M):
        uu = u[:, None, :]
        lp = (uu * P["w_diag_pos"] * V).sum(-1) + ((u @ P["U_pos"])[:, None, :] * (V @ P["V_pos"])).sum(-1) + P["b_pos"]
        ln = (uu * P["w_diag_neg"] * V).sum(-1) + ((u @ P["U_neg"])[:, None, :] * (V @ P["V_neg"])).sum(-1) + P["b_neg"]
        t = torch.sigmoid(lp / (torch.nn.functional.softplus(P["tau_pos_raw"]) + 1e-3))
        f = torch.sigmoid(ln / (torch.nn.functional.softplus(P["tau_neg_raw"]) + 1e-3))
        # With TNormFamily.PRODUCT (what the API uses) verify_claim aggregates g_attr * t_raw, so the
        # relevance gate and noise floor do not enter; g_attr is 1 without registered anchors.
        t = t.clamp(0, 1 - 1e-6) * M
        f = f.clamp(0, 1 - 1e-6) * M
        T = 1 - torch.exp(torch.log1p(-t).sum(-1))
        F = 1 - torch.exp(torch.log1p(-f).sum(-1))
        return T, F

    def tensors(emb, rows):
        V, M = padded(*emb)
        y = np.array([TARGET[r["label"]] for r in rows], dtype=np.float32)
        return [torch.tensor(x, device=dev) for x in (emb[0].astype(np.float32), V, M, y)]

    u, V, M, y = tensors(train_emb, train_rows)
    du, dV, dM, dy = tensors(dev_emb, dev_rows)
    opt = torch.optim.Adam(P.values(), lr=3e-3)
    best, best_state, history = 1e9, None, []
    for ep in range(epochs):
        perm = torch.randperm(len(u), device=dev)
        for i in range(0, len(u), 256):
            b = perm[i : i + 256]
            T, F = forward(u[b], V[b], M[b])
            loss = torch.nn.functional.binary_cross_entropy(T.clamp(1e-6, 1 - 1e-6), y[b, 0]) + torch.nn.functional.binary_cross_entropy(F.clamp(1e-6, 1 - 1e-6), y[b, 1])
            opt.zero_grad()
            loss.backward()
            opt.step()
        with torch.no_grad():
            T, F = forward(du, dV, dM)
            dl = float(torch.nn.functional.binary_cross_entropy(T.clamp(1e-6, 1 - 1e-6), dy[:, 0]) + torch.nn.functional.binary_cross_entropy(F.clamp(1e-6, 1 - 1e-6), dy[:, 1]))
        history.append(round(dl, 4))
        if dl < best:
            best, best_state = dl, {k: v.detach().cpu().numpy().copy() for k, v in P.items()}
    for k, v in best_state.items():
        setattr(projector, k, float(v) if v.ndim == 0 else v.astype(np.float64))
    return {"dev_loss_per_epoch": history, "best_dev_loss": round(best, 4)}


def run_projector(projector, emb, n) -> Dict:
    from src.acre.adapters.reconciliation import TNormFamily

    claims, sents, offsets = emb
    preds, confs, states = [], [], []
    with Timer() as t:
        for i in range(n):
            res = projector.verify_claim(claims[i], list(sents[offsets[i] : offsets[i + 1]]), family=TNormFamily.PRODUCT)
            p = res.partition
            probs = {"TRUE": p.p_true, "FALSE": p.p_false, "CONFLICT": p.p_conflict, "UNKNOWN": p.p_unknown}
            states.append(res.belnap_state.value)
            preds.append(STATE_TO_LABEL[res.belnap_state.value])
            confs.append(float(probs[res.belnap_state.value]))
    return {"preds": preds, "confs": confs, "states": states, "ms_per_claim": t.ms / n}


def nli_source_scores(rows) -> List[List[tuple]]:
    from sentence_transformers import CrossEncoder

    model = CrossEncoder("cross-encoder/nli-deberta-v3-small")
    pairs, owner = [], []
    for i, r in enumerate(rows):
        for s in sentences(r)[:5]:
            pairs.append((s, r["claim"]))
            owner.append(i)
    logits = np.asarray(model.predict(pairs, batch_size=64))
    p = np.exp(logits - logits.max(1, keepdims=True))
    p /= p.sum(1, keepdims=True)
    out: List[List[tuple]] = [[] for _ in rows]
    for i, (c, e) in zip(owner, p[:, :2]):  # label order: contradiction, entailment, neutral
        out[i].append((float(e), float(c)))
    return out


def run_nli_belnap(scores, tau_act: float, tau_low: float) -> Dict:
    """Feeds per-source NLI (t_i, f_i) through the adapter's own aggregation and decision matrix."""
    from src.acre.adapters.reconciliation import PolarizedBelnapProjector, TNormFamily
    from src.acre.adapters.reconciliation.contracts import SourcePassageEvaluation

    class NLISourceProjector(PolarizedBelnapProjector):
        def evaluate_pair(self, u_claim, v_passage, source_index=0, source_id=None):
            t, f = self._scores[int(v_passage[0])]
            return SourcePassageEvaluation(source_index=source_index, source_id=source_id, logit_pos=0.0, logit_neg=0.0,
                                           t_raw=t, f_raw=f, g_attr=1.0, g_rel=1.0, g_combined=1.0, t_gated=t, f_gated=f, rho_attr=0.0, gamma_pol=0.0)

    proj = NLISourceProjector(dimensions=256, tau_act=tau_act, tau_low=tau_low)
    preds, confs, states = [], [], []
    with Timer() as t:
        for per_source in scores:
            proj._scores = per_source
            res = proj.verify_claim(np.zeros(1), [np.array([j]) for j in range(len(per_source))], family=TNormFamily.PRODUCT)
            p = res.partition
            probs = {"TRUE": p.p_true, "FALSE": p.p_false, "CONFLICT": p.p_conflict, "UNKNOWN": p.p_unknown}
            states.append(res.belnap_state.value)
            preds.append(STATE_TO_LABEL[res.belnap_state.value])
            confs.append(float(probs[res.belnap_state.value]))
    return {"preds": preds, "confs": confs, "states": states, "ms_per_claim": t.ms / len(scores)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-train-per-label", type=int, default=6000)
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--seed", type=int, default=13)
    args = ap.parse_args()

    from src.acre.adapters.reconciliation import PolarizedBelnapProjector
    from src.acre.adapters.visual.embeddings import VisualEmbeddingEngine

    cal, test = load(300, 100, args.seed)
    train = load_train(args.n_train_per_label, args.seed)
    gold = [r["label"] for r in test]
    engine = VisualEmbeddingEngine(256)
    e_train = embed(train, engine, f"train{args.n_train_per_label}_s{args.seed}")
    e_cal = embed(cal, engine, f"cal_s{args.seed}")
    e_test = embed(test, engine, f"test_s{args.seed}")
    print("embedded", len(train), len(cal), len(test), flush=True)

    systems = {}

    projector = PolarizedBelnapProjector(dimensions=256, tau_act=0.50, tau_low=0.40)
    train_report = train_projector(projector, e_train, train, e_cal, cal, args.epochs, args.seed)
    rep = summarise("fw_trained", gold, run_projector(projector, e_test, len(test)),
                    f"Adapter weights trained on {len(train)} FEVER train claims ({args.n_train_per_label} per label), best epoch by calibration-set loss; API thresholds.")
    rep["training"] = train_report
    systems["firewall_trained"] = rep
    print("firewall trained", rep["accuracy"], flush=True)

    from sklearn.linear_model import LogisticRegression

    def feats(emb):
        c, s, o = emb
        v = np.stack([s[o[i] : o[i + 1]].mean(0) for i in range(len(c))])
        return np.concatenate([c, v, np.abs(c - v), c * v], 1)

    clf = LogisticRegression(max_iter=3000, C=1.0).fit(feats(e_train), [r["label"] for r in train])
    proba = clf.predict_proba(feats(e_test))
    systems["probe_logreg"] = summarise("probe", gold, {"preds": list(clf.classes_[proba.argmax(1)]), "confs": list(proba.max(1)), "ms_per_claim": 0.0},
                                        "Logistic regression on frozen EmbeddingGemma features [u, v, |u-v|, u*v]; what the embeddings allow without Belnap structure.")
    print("probe", systems["probe_logreg"]["accuracy"], flush=True)

    s_cal, s_test = nli_source_scores(cal), nli_source_scores(test)
    systems["nli_belnap_default"] = summarise("nli_b", gold, run_nli_belnap(s_test, 0.50, 0.40), "Per-source NLI scores through the adapter's aggregation and decision matrix, API thresholds (tau_act 0.50, tau_low 0.40).")
    cal_gold = [r["label"] for r in cal]
    grid = [(a, l) for a in (0.3, 0.4, 0.5, 0.6, 0.7, 0.8) for l in (0.1, 0.2, 0.3, 0.4, 0.5) if l <= a]
    best = max(grid, key=lambda g: np.mean([p == y for p, y in zip(run_nli_belnap(s_cal, *g)["preds"], cal_gold)]))
    rep = summarise("nli_b_t", gold, run_nli_belnap(s_test, *best), f"As above with tau_act={best[0]}, tau_low={best[1]} picked on the 300 calibration claims.")
    systems["nli_belnap_tuned"] = rep
    print("nli belnap", systems["nli_belnap_default"]["accuracy"], rep["accuracy"], flush=True)

    path = write_result("fever_firewall_trained", {
        "dataset": "copenlu/fever_gold_evidence: train split for training, same validation test/calibration slice as fever_firewall.json",
        "protocol": f"{len(test)} test claims, {len(cal)} calibration claims, {len(train)} train claims, seed {args.seed}",
        "systems": systems,
    })
    for name, r in systems.items():
        print(f"{name:20s} acc={r['accuracy']:.3f} macroF1={r['macro_f1']:.3f} risk@40%={r['selective']['risk_at_coverage']['40%']:.3f} states={r.get('belnap_states')}")
    print("wrote", path)


if __name__ == "__main__":
    main()
