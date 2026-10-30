"""Firewall experiment, step 3: EmbeddingGemma 2 as a cross-encoder judge.

Same task and data as fever_nli_finetune.py, but the backbone is EmbeddingGemma 2 (multilingual)
reading claim and evidence together in one sequence, instead of encoding them apart. Only the
text tower's transformer layers and a new 3-way head are trained; token/per-layer embedding
tables and the vision/audio towers stay frozen (they do not fit in 8 GB with Adam otherwise).

  gemma_ce_concat   all evidence joined, 3-way argmax
  gemma_ce_belnap   per source, t_i = P(SUPPORTS), f_i = P(REFUTES), through the adapter's
                    Belnap aggregation and decision matrix (API thresholds)
"""
from __future__ import annotations

import argparse
import random

import numpy as np

from common import CACHE, Timer, write_result
from fever_firewall import load, sentences, summarise
from fever_firewall_trained import load_train, run_nli_belnap
from fever_nli_finetune import ID_LABEL, LABEL_ID, premise

GEMMA = r"C:\Users\bernd\.cache\huggingface\hub\models--google--embeddinggemma-2\snapshots\914f7f89142e33e77833254d9c9b90c3cef7303b"


def build(dev):
    import torch
    from transformers import AutoModel, EmbeddingGemma2Processor

    tok = EmbeddingGemma2Processor.from_pretrained(GEMMA).tokenizer
    enc = AutoModel.from_pretrained(GEMMA, dtype=torch.bfloat16).to(dev)
    for name, p in enc.named_parameters():
        train_it = "language_model.layers." in name
        p.requires_grad = train_it
        if train_it:
            p.data = p.data.float()
    head = torch.nn.Sequential(torch.nn.Dropout(0.1), torch.nn.Linear(enc.config.text_config.embedding_dim, 3)).to(dev)
    return tok, enc, head


def logits(tok, enc, head, premises, claims, max_len, dev):
    import torch

    batch = tok(premises, claims, truncation="only_first", max_length=max_len, padding=True, return_tensors="pt").to(dev)
    with torch.autocast("cuda", dtype=torch.bfloat16):
        h = enc(input_ids=batch["input_ids"], attention_mask=batch["attention_mask"]).last_hidden_state
    m = batch["attention_mask"].unsqueeze(-1).float()
    pooled = (h.float() * m).sum(1) / m.sum(1).clamp(min=1.0)
    return head(pooled)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-train-per-label", type=int, default=16667)
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--head-lr", type=float, default=1e-3)
    ap.add_argument("--max-len", type=int, default=256)
    ap.add_argument("--seed", type=int, default=13)
    args = ap.parse_args()

    import torch
    from transformers import get_linear_schedule_with_warmup

    torch.manual_seed(args.seed)
    dev = "cuda"
    cal, test = load(300, 100, args.seed)
    train = load_train(args.n_train_per_label, args.seed)
    tok, enc, head = build(dev)
    trainable = [p for p in enc.parameters() if p.requires_grad]
    opt = torch.optim.AdamW([{"params": trainable, "lr": args.lr}, {"params": head.parameters(), "lr": args.head_lr}], weight_decay=0.01)
    steps = args.epochs * ((len(train) + args.batch - 1) // args.batch)
    sched = get_linear_schedule_with_warmup(opt, int(0.06 * steps), steps)

    def probs(prem, claims):
        enc.eval(), head.eval()
        out = []
        with torch.no_grad():
            for i in range(0, len(claims), 32):
                out.append(torch.softmax(logits(tok, enc, head, prem[i : i + 32], claims[i : i + 32], args.max_len, dev), -1).cpu().numpy())
        enc.train(), head.train()
        return np.concatenate(out)

    def cal_accuracy():
        p = probs([premise(r) for r in cal], [r["claim"] for r in cal])
        return round(float(np.mean([ID_LABEL[int(i)] == r["label"] for i, r in zip(p.argmax(1), cal)])), 4)

    training = {"trainable_params_millions": round(sum(p.numel() for p in trainable) / 1e6, 1), "cal_accuracy_before": cal_accuracy()}
    rng = random.Random(args.seed)
    enc.train(), head.train()
    with Timer() as t:
        for ep in range(args.epochs):
            order = list(range(len(train)))
            rng.shuffle(order)
            for n, i in enumerate(range(0, len(order), args.batch), 1):
                rows = [train[j] for j in order[i : i + args.batch]]
                y = torch.tensor([LABEL_ID[r["label"]] for r in rows], device=dev)
                loss = torch.nn.functional.cross_entropy(logits(tok, enc, head, [premise(r) for r in rows], [r["claim"] for r in rows], args.max_len, dev), y)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(trainable + list(head.parameters()), 1.0)
                opt.step()
                sched.step()
                opt.zero_grad()
                if n % 200 == 0:
                    print(f"epoch {ep + 1} step {n} loss {loss.item():.3f}", flush=True)
            training[f"cal_accuracy_epoch{ep + 1}"] = cal_accuracy()
            print(training, flush=True)
    training["train_minutes"] = round(t.ms / 60000, 1)

    gold = [r["label"] for r in test]
    with Timer() as tc:
        p = probs([premise(r) for r in test], [r["claim"] for r in test])
    concat = {"preds": [ID_LABEL[int(i)] for i in p.argmax(1)], "confs": list(p.max(1)), "ms_per_claim": tc.ms / len(test)}
    pairs = [(s[:1000], r["claim"], i) for i, r in enumerate(test) for s in sentences(r)[:5]]
    with Timer() as ts:
        ps = probs([a for a, _, _ in pairs], [b for _, b, _ in pairs])
    per_source = [[] for _ in test]
    for (_, _, i), row in zip(pairs, ps):
        per_source[i].append((float(row[LABEL_ID["SUPPORTS"]]), float(row[LABEL_ID["REFUTES"]])))

    systems = {
        "gemma_ce_concat": summarise("c", gold, concat, f"EmbeddingGemma 2 text tower fine-tuned as a cross-encoder on {len(train)} FEVER pairs; all evidence joined."),
        "gemma_ce_belnap": summarise("b", gold, {**run_nli_belnap(per_source, 0.50, 0.40), "ms_per_claim": ts.ms / len(test)},
                                     "Same model per source through the adapter's Belnap aggregation and decision matrix, API thresholds."),
    }
    path = write_result("fever_gemma_crossenc", {
        "dataset": "copenlu/fever_gold_evidence: train for fine-tuning, same validation test/calibration slice as fever_firewall.json",
        "protocol": f"{len(train)} train pairs, {args.epochs} epochs, batch {args.batch}, lr {args.lr} (layers) / {args.head_lr} (head), max_len {args.max_len}, bf16 autocast, seed {args.seed}; embedding tables and vision/audio towers frozen",
        "training": training,
        "systems": systems,
    })
    for name, r in systems.items():
        print(f"{name:16s} acc={r['accuracy']:.3f} macroF1={r['macro_f1']:.3f} risk@40%={r['selective']['risk_at_coverage']['40%']:.3f} {r['ms_per_claim']:.1f}ms states={r.get('belnap_states')}")
    print("wrote", path)


if __name__ == "__main__":
    main()
