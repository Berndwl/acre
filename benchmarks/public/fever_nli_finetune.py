"""Firewall experiment, step 2: fine-tune the per-source judge on FEVER, keep the Belnap layer.

The NLI cross-encoder (cross-encoder/nli-deberta-v3-small, MNLI/SNLI trained) is fine-tuned on
FEVER train pairs (evidence, claim) -> SUPPORTS / REFUTES / NOT ENOUGH INFO, mapped onto its
existing entailment / contradiction / neutral head. Evaluated on the same 900 test claims as
fever_firewall.json:

  nli_fever_concat   the fine-tuned model on all evidence sentences joined (3-way argmax)
  nli_fever_belnap   the fine-tuned model per source, t_i = P(entail), f_i = P(contradict),
                     through the unmodified Belnap aggregation and decision matrix (API thresholds)
"""
from __future__ import annotations

import argparse
import random

import numpy as np

from common import CACHE, Timer, write_result
from fever_firewall import LABELS, load, sentences, summarise
from fever_firewall_trained import load_train, run_nli_belnap

BASE = "cross-encoder/nli-deberta-v3-small"
LABEL_ID = {"REFUTES": 0, "SUPPORTS": 1, "NOT ENOUGH INFO": 2}  # contradiction, entailment, neutral
ID_LABEL = {v: k for k, v in LABEL_ID.items()}


def premise(row) -> str:
    return " ".join(s[:1000] for s in sentences(row)[:5])


def finetune(train_rows, cal_rows, out_dir, epochs: int, batch: int, lr: float, max_len: int, seed: int) -> dict:
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

    torch.manual_seed(seed)
    dev = "cuda"
    tok = AutoTokenizer.from_pretrained(BASE)
    model = AutoModelForSequenceClassification.from_pretrained(BASE).to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    steps = epochs * ((len(train_rows) + batch - 1) // batch)
    sched = get_linear_schedule_with_warmup(opt, int(0.06 * steps), steps)

    def encode(rows):
        enc = tok([premise(r) for r in rows], [r["claim"] for r in rows], truncation="only_first", max_length=max_len, padding=True, return_tensors="pt")
        return {k: v.to(dev) for k, v in enc.items()}

    def cal_accuracy():
        model.eval()
        correct = 0
        with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
            for i in range(0, len(cal_rows), 64):
                rows = cal_rows[i : i + 64]
                pred = model(**encode(rows)).logits.argmax(-1).tolist()
                correct += sum(ID_LABEL[p] == r["label"] for p, r in zip(pred, rows))
        model.train()
        return correct / len(cal_rows)

    history = {"cal_accuracy_before": round(cal_accuracy(), 4)}
    rng = random.Random(seed)
    model.train()
    with Timer() as t:
        for ep in range(epochs):
            order = list(range(len(train_rows)))
            rng.shuffle(order)
            for n, i in enumerate(range(0, len(order), batch), 1):
                rows = [train_rows[j] for j in order[i : i + batch]]
                labels = torch.tensor([LABEL_ID[r["label"]] for r in rows], device=dev)
                with torch.autocast("cuda", dtype=torch.bfloat16):
                    loss = torch.nn.functional.cross_entropy(model(**encode(rows)).logits.float(), labels)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                opt.step()
                sched.step()
                opt.zero_grad()
                if n % 200 == 0:
                    print(f"epoch {ep + 1} step {n} loss {loss.item():.3f}", flush=True)
            history[f"cal_accuracy_epoch{ep + 1}"] = round(cal_accuracy(), 4)
            print(history, flush=True)
    model.save_pretrained(out_dir)
    tok.save_pretrained(out_dir)
    history["train_minutes"] = round(t.ms / 60000, 1)
    return history


def predict(model_dir, test, max_len: int):
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(model_dir)
    model = AutoModelForSequenceClassification.from_pretrained(model_dir).to("cuda").eval()

    def probs(premises, claims):
        out = []
        with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
            for i in range(0, len(claims), 64):
                enc = tok(premises[i : i + 64], claims[i : i + 64], truncation="only_first", max_length=max_len, padding=True, return_tensors="pt").to("cuda")
                out.append(torch.softmax(model(**enc).logits.float(), -1).cpu().numpy())
        return np.concatenate(out)

    with Timer() as t:
        p = probs([premise(r) for r in test], [r["claim"] for r in test])
    concat = {"preds": [ID_LABEL[int(i)] for i in p.argmax(1)], "confs": list(p.max(1)), "ms_per_claim": t.ms / len(test)}

    pairs = [(s[:1000], r["claim"], i) for i, r in enumerate(test) for s in sentences(r)[:5]]
    with Timer() as t:
        ps = probs([a for a, _, _ in pairs], [b for _, b, _ in pairs])
    per_source = [[] for _ in test]
    for (_, _, i), row in zip(pairs, ps):
        per_source[i].append((float(row[1]), float(row[0])))
    return concat, per_source, t.ms / len(test)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-train-per-label", type=int, default=16667)
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--max-len", type=int, default=256)
    ap.add_argument("--seed", type=int, default=13)
    args = ap.parse_args()

    cal, test = load(300, 100, args.seed)
    train = load_train(args.n_train_per_label, args.seed)
    out_dir = CACHE / "models" / f"nli-deberta-v3-small-fever-{len(train)}"
    training = finetune(train, cal, out_dir, args.epochs, args.batch, args.lr, args.max_len, args.seed)

    gold = [r["label"] for r in test]
    concat, per_source, ms_src = predict(out_dir, test, args.max_len)
    systems = {
        "nli_fever_concat": summarise("c", gold, concat, f"{BASE} fine-tuned on {len(train)} FEVER train pairs; all evidence joined, 3-way argmax."),
        "nli_fever_belnap": summarise("b", gold, {**run_nli_belnap(per_source, 0.50, 0.40), "ms_per_claim": ms_src},
                                      "Same fine-tuned model per source; Belnap aggregation and decision matrix of the adapter, API thresholds. Latency is the per-source NLI time."),
    }
    path = write_result("fever_nli_finetune", {
        "dataset": "copenlu/fever_gold_evidence: train for fine-tuning, same validation test/calibration slice as fever_firewall.json",
        "protocol": f"{len(train)} train pairs, {args.epochs} epochs, batch {args.batch}, lr {args.lr}, max_len {args.max_len}, bf16, seed {args.seed}",
        "model_dir": str(out_dir),
        "training": training,
        "systems": systems,
    })
    for name, r in systems.items():
        print(f"{name:18s} acc={r['accuracy']:.3f} macroF1={r['macro_f1']:.3f} risk@40%={r['selective']['risk_at_coverage']['40%']:.3f} {r['ms_per_claim']:.1f}ms states={r.get('belnap_states')}")
    print("wrote", path)


if __name__ == "__main__":
    main()
