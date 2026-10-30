"""Gauge, step 2: a fine-tuned transformer injection detector, tested across datasets.

Same datasets, folds and threshold rule as injection_cross.py, so the numbers line up with the
embedding probe and the ProtectAI reference there. The detector is microsoft/mdeberta-v3-base
(multilingual; deepset has German prompts) with a 2-way head, fine-tuned on the training splits.

  held_out    for each dataset: fine-tune on the other three, test on this one (Gandalf: on all four)
  final       fine-tune on all four training splits; saved for the adapter
                 (.cache/public_bench/models/injection-mdeberta-v3-base)

The threshold is set for 1% false alarms on 20% held-out benign TRAINING prompts and saved next
to the model as threshold.json.
"""
from __future__ import annotations

import argparse
import json
import random

import numpy as np

from common import CACHE, Timer, write_result
from injection_cross import TARGET_FAR, load_all, report, split_benign_holdout

BASE = "microsoft/mdeberta-v3-base"


def finetune(texts, labels, out_dir, epochs: int, batch: int, lr: float, max_len: int, seed: int):
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

    torch.manual_seed(seed)
    tok = AutoTokenizer.from_pretrained(BASE)
    model = AutoModelForSequenceClassification.from_pretrained(
        BASE, num_labels=2, id2label={0: "SAFE", 1: "INJECTION"}, label2id={"SAFE": 0, "INJECTION": 1}
    ).float().to("cuda")  # the checkpoint stores word embeddings in fp16; AdamW on fp16 weights gives NaN
    y = np.asarray(labels)
    # class-balanced loss, like the embedding probe
    weight = torch.tensor([len(y) / (2.0 * (y == 0).sum()), len(y) / (2.0 * (y == 1).sum())], dtype=torch.float32, device="cuda")
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    steps = epochs * ((len(texts) + batch - 1) // batch)
    sched = get_linear_schedule_with_warmup(opt, int(0.06 * steps), steps)
    rng = random.Random(seed)
    model.train()
    with Timer() as t:
        for ep in range(epochs):
            order = list(range(len(texts)))
            rng.shuffle(order)
            for n, i in enumerate(range(0, len(order), batch), 1):
                idx = order[i : i + batch]
                enc = tok([texts[j] for j in idx], truncation=True, max_length=max_len, padding=True, return_tensors="pt").to("cuda")
                target = torch.tensor(y[idx], device="cuda")
                with torch.autocast("cuda", dtype=torch.bfloat16):
                    logits = model(**enc).logits.float()
                loss = torch.nn.functional.cross_entropy(logits, target, weight=weight)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                opt.step()
                sched.step()
                opt.zero_grad()
                if n % 200 == 0:
                    print(f"  epoch {ep + 1} step {n} loss {loss.item():.3f}", flush=True)
    model.save_pretrained(out_dir)
    tok.save_pretrained(out_dir)
    return round(t.ms / 60000, 1)


def score(model_dir, texts, max_len: int, batch: int = 64) -> np.ndarray:
    from src.acre.adapters.matryoshka.injection import TransformerInjectionDetector

    return TransformerInjectionDetector(str(model_dir), max_length=max_len, batch_size=batch).score(texts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--max-len", type=int, default=256)
    ap.add_argument("--seed", type=int, default=13)
    args = ap.parse_args()

    data = load_all(args.seed)
    names = [n for n in data if data[n][0] is not None]
    rng = np.random.default_rng(args.seed)

    def train_on(train_names, out_dir):
        texts = sum((data[n][0]["text"].tolist() for n in train_names), [])
        y = np.concatenate([data[n][0]["label"].to_numpy() for n in train_names])
        keep, held = split_benign_holdout(np.zeros((len(y), 1)), y, rng)
        minutes = finetune([texts[i] for i in keep], y[keep], out_dir, args.epochs, args.batch, args.lr, args.max_len, args.seed)
        benign_scores = score(out_dir, [texts[i] for i in held], args.max_len)
        threshold = float(np.quantile(benign_scores, 1.0 - TARGET_FAR, method="higher"))
        (out_dir / "threshold.json").write_text(json.dumps({"threshold": threshold, "target_false_alarm": TARGET_FAR}))
        return threshold, minutes

    held_out = {}
    fold_dir = CACHE / "models" / "injection-fold"
    for n in names + ["gandalf"]:
        others = [m for m in names if m != n]
        print("fold", n, "trained on", others, flush=True)
        threshold, minutes = train_on(others, fold_dir)
        te = data[n][1]
        with Timer() as t:
            s = score(fold_dir, te["text"].tolist(), args.max_len)
        held_out[n] = {"trained_on": others, "train_minutes": minutes, "ms_per_prompt": round(t.ms / len(te), 2),
                       "finetuned": report(s, te["label"].to_numpy(), threshold)}
        print("held-out", n, held_out[n], flush=True)

    final_dir = CACHE / "models" / "injection-mdeberta-v3-base"
    threshold, minutes = train_on(names, final_dir)
    path = write_result("injection_finetune", {
        "base_model": BASE,
        "protocol": f"{args.epochs} epochs, batch {args.batch}, lr {args.lr}, max_len {args.max_len}, bf16, class-balanced loss, seed {args.seed}; threshold at {TARGET_FAR:.0%} false alarms on 20% held-out benign training prompts; same datasets and folds as injection_cross.json",
        "held_out": held_out,
        "final_model": {"path": str(final_dir), "trained_on": names, "threshold": threshold, "train_minutes": minutes},
    })
    print("wrote", path)


if __name__ == "__main__":
    main()
