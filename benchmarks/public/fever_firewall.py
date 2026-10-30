"""Haillo Firewall (Belnap reconciliation adapter) on FEVER.

FEVER asks whether evidence SUPPORTS or REFUTES a claim, or gives NOT ENOUGH INFO.
That maps directly onto Belnap states: TRUE -> SUPPORTS, FALSE -> REFUTES,
UNKNOWN / CONFLICT -> NOT ENOUGH INFO (the firewall abstains).

Data: copenlu/fever_gold_evidence, validation split (gold evidence sentences; NEI rows
carry retrieved sentences). A stratified slice is split into a calibration part and a
disjoint test part. Systems:

  majority            always the most frequent test label
  nli_deberta_small   cross-encoder/nli-deberta-v3-small, zero-shot (off-the-shelf baseline)
  firewall_api_mode   adapter with the hashed fallback embeddings the reference API uses today
  firewall_gemma      adapter with EmbeddingGemma 2 (256d), default parameters
  firewall_gemma_cal  same, after the adapter's own calibrate() on the calibration part
"""
from __future__ import annotations

import argparse
import json
import random
from typing import Dict, List, Sequence

import numpy as np

from common import Timer, classification_report, hf_file, risk_coverage, write_result

LABELS = ["SUPPORTS", "REFUTES", "NOT ENOUGH INFO"]
STATE_TO_LABEL = {"TRUE": "SUPPORTS", "FALSE": "REFUTES", "UNKNOWN": "NOT ENOUGH INFO", "CONFLICT": "NOT ENOUGH INFO"}
LABEL_TO_STATE = {"SUPPORTS": "TRUE", "REFUTES": "FALSE", "NOT ENOUGH INFO": "UNKNOWN"}


def load(n_test_per_label: int, n_cal_per_label: int, seed: int) -> tuple[list, list]:
    path = hf_file("copenlu/fever_gold_evidence", "valid.jsonl")
    rows = [json.loads(line) for line in path.open(encoding="utf-8")]
    rng = random.Random(seed)
    rng.shuffle(rows)
    cal, test = [], []
    for lab in LABELS:
        pool = [r for r in rows if r["label"] == lab and r.get("evidence")]
        cal += pool[:n_cal_per_label]
        test += pool[n_cal_per_label : n_cal_per_label + n_test_per_label]
    rng.shuffle(test)
    return cal, test


def sentences(row) -> List[str]:
    return [ev[2] for ev in row["evidence"] if ev[2].strip()] or [row["evidence"][0][0].replace("_", " ")]


def run_nli(test) -> Dict:
    from sentence_transformers import CrossEncoder

    model = CrossEncoder("cross-encoder/nli-deberta-v3-small")
    names = ["contradiction", "entailment", "neutral"]
    preds, confs = [], []
    with Timer() as t:
        for row in test:
            premise = " ".join(sentences(row))
            logits = np.asarray(model.predict([(premise, row["claim"])]))[0]
            p = np.exp(logits - logits.max())
            p /= p.sum()
            lab = {"entailment": "SUPPORTS", "contradiction": "REFUTES", "neutral": "NOT ENOUGH INFO"}[names[int(p.argmax())]]
            preds.append(lab)
            confs.append(float(p.max()))
    return {"preds": preds, "confs": confs, "ms_per_claim": t.ms / len(test)}


def run_firewall(test, cal, engine, calibrate: bool) -> Dict:
    from src.acre.adapters.reconciliation import BelnapAtom, PolarizedBelnapProjector, TNormFamily

    # Same constructor settings as the reference API's /v1/verify/rag endpoint.
    projector = PolarizedBelnapProjector(dimensions=256, tau_act=0.50, tau_low=0.40)

    def encode(rows):
        claims = engine.encode_queries([r["claim"] for r in rows])
        srcs = [engine.encode_passages(sentences(r)) for r in rows]
        return claims, srcs

    report = None
    if calibrate:
        c_claims, c_srcs = encode(cal)
        samples = [(c_claims[i], list(c_srcs[i]), BelnapAtom(LABEL_TO_STATE[r["label"]])) for i, r in enumerate(cal)]
        rep = projector.calibrate(samples)
        report = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in vars(rep).items() if isinstance(v, (int, float, str))}

    preds, confs, states = [], [], []
    with Timer() as t:
        claims, srcs = encode(test)
        for i in range(len(test)):
            res = projector.verify_claim(claims[i], list(srcs[i]), family=TNormFamily.PRODUCT)
            state = res.belnap_state.value
            part = res.partition
            probs = {"TRUE": part.p_true, "FALSE": part.p_false, "CONFLICT": part.p_conflict, "UNKNOWN": part.p_unknown}
            states.append(state)
            preds.append(STATE_TO_LABEL[state])
            confs.append(float(probs[state]))
    out = {"preds": preds, "confs": confs, "states": states, "ms_per_claim": t.ms / len(test)}
    if report:
        out["calibration_report"] = report
    return out


def summarise(name: str, gold: Sequence[str], run: Dict, note: str) -> Dict:
    rep = classification_report(gold, run["preds"], LABELS)
    correct = [g == p for g, p in zip(gold, run["preds"])]
    rep["selective"] = risk_coverage(run["confs"], correct)
    rep["ms_per_claim"] = round(run["ms_per_claim"], 3)
    rep["note"] = note
    if "states" in run:
        from collections import Counter

        rep["belnap_states"] = dict(Counter(run["states"]))
    if "calibration_report" in run:
        rep["calibration_report"] = run["calibration_report"]
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-per-label", type=int, default=300)
    ap.add_argument("--n-cal-per-label", type=int, default=100)
    ap.add_argument("--seed", type=int, default=13)
    args = ap.parse_args()

    from src.acre.adapters.visual.embeddings import VisualEmbeddingEngine

    cal, test = load(args.n_per_label, args.n_cal_per_label, args.seed)
    gold = [r["label"] for r in test]
    systems: Dict[str, Dict] = {}

    majority = max(LABELS, key=gold.count)
    systems["majority"] = summarise("majority", gold, {"preds": [majority] * len(gold), "confs": [1.0] * len(gold), "ms_per_claim": 0.0}, "Constant prediction; the floor any system must beat.")
    print("majority done")

    systems["nli_deberta_small"] = summarise("nli", gold, run_nli(test), "Off-the-shelf 3-way NLI cross-encoder (MNLI/SNLI trained), no FEVER tuning.")
    print("nli done")

    hashed = VisualEmbeddingEngine(256)
    hashed._use_fallback = True
    systems["firewall_api_mode"] = summarise("fw_api", gold, run_firewall(test, cal, hashed, False), "Belnap adapter with the token-hashed fallback encoder that src/acre/reference_app/sota_api.py forces today.")
    print("firewall api-mode done")

    gemma = VisualEmbeddingEngine(256)
    systems["firewall_gemma"] = summarise("fw_gemma", gold, run_firewall(test, cal, gemma, False), "Belnap adapter on EmbeddingGemma 2 (256d), default untrained projector weights.")
    print("firewall gemma done")

    systems["firewall_gemma_cal"] = summarise("fw_gemma_cal", gold, run_firewall(test, cal, gemma, True), f"As above after projector.calibrate() on {len(cal)} disjoint FEVER claims (temperatures, noise floor, conformal q_hat).")
    print("firewall gemma calibrated done")

    path = write_result(
        "fever_firewall",
        {
            "dataset": "copenlu/fever_gold_evidence (validation)",
            "protocol": f"stratified, {args.n_per_label} test claims per label, {args.n_cal_per_label} per label held out for calibration, seed {args.seed}",
            "label_mapping": STATE_TO_LABEL,
            "systems": systems,
        },
    )
    for name, rep in systems.items():
        print(f"{name:22s} acc={rep['accuracy']:.3f} macroF1={rep['macro_f1']:.3f} risk@40%={rep['selective']['risk_at_coverage']['40%']:.3f} {rep['ms_per_claim']:.2f}ms")
    print("wrote", path)


if __name__ == "__main__":
    main()
