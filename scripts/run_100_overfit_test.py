"""
100-Example Overfit Test for CR-LDT Diagnostic Milestone.

Extracts exactly 100 deterministic training examples and trains each architecture:
1. ContrastiveRanker
2. CandidateInteractionModel
3. RecurrentReasoner
4. ContrastiveLattice_NonMono
5. ContrastiveLattice_Mono

Target: >= 95% train exact-set accuracy.
Logs training loss, exact-set accuracy, candidate precision, recall, and F1 across thresholds.
Saves results to results/deduction_diagnostics/overfit_results.csv.
"""

import os
import sys
import json
import csv
import time
import torch
import torch.nn as nn
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.models import build_model
from src.training.losses import DeductionLoss
from src.data.dataset import DeductionDataset, collate_deduction_batch
from torch.utils.data import DataLoader, Subset


def extract_100_deterministic_dataset(data_path: str, emb_path: str):
    full_ds = DeductionDataset(data_path, emb_path)
    subset_indices = list(range(100))
    subset_ds = Subset(full_ds, subset_indices)
    return subset_ds


def evaluate_overfit(model, dataloader, device, threshold: float = 0.5):
    model.eval()
    total_examples = 0
    exact_matches = 0
    tp, fp, fn = 0, 0, 0
    brier_sum = 0.0
    total_cand = 0

    with torch.no_grad():
        for batch in dataloader:
            state_emb = batch["state_embeddings"].to(device)
            cand_emb = batch["candidate_embeddings"].to(device)
            cand_mask = batch["candidate_mask"].to(device)
            target_viab = batch["target_viable"].to(device)

            outputs = model(
                state_embeddings=state_emb,
                candidate_embeddings=cand_emb,
                candidate_mask=cand_mask,
            )

            viab_probs = outputs.get("final_viability", outputs.get("viability_probs"))
            pred_binary = (viab_probs >= threshold).long() & cand_mask.long()
            target_binary = target_viab.long() & cand_mask.long()

            B = state_emb.shape[0]
            total_examples += B

            for b in range(B):
                mask_b = cand_mask[b]
                p_b = pred_binary[b][mask_b]
                t_b = target_binary[b][mask_b]
                prob_b = viab_probs[b][mask_b]

                if torch.equal(p_b, t_b):
                    exact_matches += 1

                tp += ((p_b == 1) & (t_b == 1)).sum().item()
                fp += ((p_b == 1) & (t_b == 0)).sum().item()
                fn += ((p_b == 0) & (t_b == 1)).sum().item()

                brier_sum += ((prob_b - t_b.float()) ** 2).sum().item()
                total_cand += mask_b.sum().item()

    exact_acc = exact_matches / total_examples if total_examples > 0 else 0.0
    prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0.0
    brier = brier_sum / total_cand if total_cand > 0 else 0.0

    return {
        "exact_acc": exact_acc,
        "precision": prec,
        "recall": rec,
        "f1": f1,
        "brier": brier,
    }


def sweep_optimal_threshold(model, dataloader, device):
    best_exact = -1.0
    best_thresh = 0.5
    best_metrics = None
    for t_val in np.arange(0.10, 0.95, 0.05):
        m = evaluate_overfit(model, dataloader, device, threshold=float(t_val))
        if m["exact_acc"] > best_exact:
            best_exact = m["exact_acc"]
            best_thresh = float(t_val)
            best_metrics = m
    return best_thresh, best_metrics


def train_single_model(
    model_name: str,
    mono: bool,
    dataset: Subset,
    device: str,
    epochs: int = 150,
    lr: float = 3e-3,
):
    print(f"\n=======================================================")
    print(f"Starting 100-Example Overfit Test: {model_name} (mono={mono})")
    print(f"=======================================================")

    loader = DataLoader(
        dataset,
        batch_size=25,
        shuffle=True,
        collate_fn=collate_deduction_batch,
    )
    eval_loader = DataLoader(
        dataset,
        batch_size=100,
        shuffle=False,
        collate_fn=collate_deduction_batch,
    )

    kwargs = {
        "input_dim": 384,
        "hidden_dim": 128,
        "proj_dim": 128,
    }
    if model_name in ["recurrent", "lattice"]:
        kwargs["num_recurrent_steps"] = 4
    if model_name == "lattice":
        kwargs["monotonic_refinement"] = mono

    model = build_model(model_name, **kwargs).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs, eta_min=1e-5)

    # Use viability + contrastive + step loss
    loss_fn = DeductionLoss(
        weight_contrastive=0.5 if model_name in ["contrastive", "lattice"] else 0.0,
        weight_viability=1.0,
        weight_step=0.2 if model_name in ["recurrent", "lattice"] else 0.0,
        weight_monotonic=0.0,
        weight_contradiction=0.25,
    )

    for epoch in range(1, epochs + 1):
        model.train()
        total_loss = 0.0
        for batch in loader:
            for k in ["state_embeddings", "candidate_embeddings", "candidate_mask", "target_viable", "target_contradiction", "target_step_viable", "step_mask"]:
                if k in batch:
                    batch[k] = batch[k].to(device)

            optimizer.zero_grad()
            outputs = model(
                state_embeddings=batch["state_embeddings"],
                candidate_embeddings=batch["candidate_embeddings"],
                candidate_mask=batch["candidate_mask"],
            )
            losses = loss_fn(outputs, batch)
            losses["loss"].backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            total_loss += losses["loss"].item()
        
        scheduler.step()

        if epoch in [1, 25, 50, 75, 100, 125, 150]:
            metrics_50 = evaluate_overfit(model, eval_loader, device, threshold=0.5)
            print(f"Epoch {epoch:3d} | Loss: {total_loss/len(loader):.4f} | Exact@0.5: {metrics_50['exact_acc']*100:6.2f}% | F1: {metrics_50['f1']*100:5.2f}% | Brier: {metrics_50['brier']:.4f}")

    metrics_at_05 = evaluate_overfit(model, eval_loader, device, threshold=0.5)
    opt_thresh, opt_metrics = sweep_optimal_threshold(model, eval_loader, device)
    print(f"--> [Optimal Threshold: {opt_thresh:.2f}] Exact Acc: {opt_metrics['exact_acc']*100:.2f}% | F1: {opt_metrics['f1']*100:.2f}%")

    return metrics_at_05, opt_thresh, opt_metrics


def main():
    data_path = "data/tiny/train.jsonl"
    emb_path = "data/tiny/train_embeddings.pt"
    out_dir = "results/deduction_diagnostics"
    os.makedirs(out_dir, exist_ok=True)

    device = "cpu"
    dataset = extract_100_deterministic_dataset(data_path, emb_path)

    models_to_test = [
        ("ContrastiveRanker", "contrastive", False),
        ("CandidateInteractionModel", "interaction", False),
        ("RecurrentReasoner", "recurrent", False),
        ("ContrastiveLattice_NonMono", "lattice", False),
        ("ContrastiveLattice_Mono", "lattice", True),
    ]

    results = []

    for display_name, arch, mono in models_to_test:
        m_05, opt_thresh, opt_m = train_single_model(
            arch,
            mono,
            dataset,
            device,
            epochs=150,
            lr=3e-3,
        )
        passed = opt_m["exact_acc"] >= 0.95 or m_05["exact_acc"] >= 0.95
        results.append({
            "model": display_name,
            "architecture": arch,
            "monotonic": mono,
            "exact_acc_default_thresh_0.5": f"{m_05['exact_acc']*100:.2f}%",
            "f1_default_thresh_0.5": f"{m_05['f1']*100:.2f}%",
            "brier_default": f"{m_05['brier']:.4f}",
            "optimal_threshold": f"{opt_thresh:.2f}",
            "exact_acc_optimal_thresh": f"{opt_m['exact_acc']*100:.2f}%",
            "f1_optimal_thresh": f"{opt_m['f1']*100:.2f}%",
            "status": "PASS (>=95%)" if passed else "FAIL (<95%)",
        })

    # Save to CSV
    csv_file = os.path.join(out_dir, "overfit_results.csv")
    with open(csv_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "model", "architecture", "monotonic",
            "exact_acc_default_thresh_0.5", "f1_default_thresh_0.5", "brier_default",
            "optimal_threshold", "exact_acc_optimal_thresh", "f1_optimal_thresh",
            "status"
        ])
        writer.writeheader()
        writer.writerows(results)

    print("\n" + "=" * 80)
    print("100-Example Overfit Test Final Results:")
    print("=" * 80)
    for r in results:
        print(f"{r['model']:<28} | Def@0.5: {r['exact_acc_default_thresh_0.5']:<8} | Opt Thresh ({r['optimal_threshold']}): {r['exact_acc_optimal_thresh']:<8} | Status: {r['status']}")


if __name__ == "__main__":
    main()
