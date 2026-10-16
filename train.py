"""
Main Training Entrypoint for Contrastive Lattice Deduction.

Usage:
  python train.py --model contrastive --config configs/tiny.yaml
  python train.py --model interaction --config configs/tiny.yaml
  python train.py --model recurrent --config configs/tiny.yaml
  python train.py --model lattice --config configs/tiny.yaml
"""

from __future__ import annotations
import os
import sys
import yaml
import json
import argparse
import torch

from src.models import build_model
from src.training.losses import DeductionLoss
from src.training.trainer import Trainer
from src.data.dataset import DeductionDataset, collate_deduction_batch
from src.runtime.hardware import configure_cuda, recommended_batch_size, select_device


def check_cuda_device(requested: str) -> str:
    """Safe device selection with graceful CPU fallback."""
    device = select_device(requested)
    if device == "cuda":
        configure_cuda()
        print(f"[+] CUDA device verified: {torch.cuda.get_device_name(0)}")
    elif requested.lower() != "cpu":
        print("[!] CUDA not usable. Falling back to CPU.")
    return device


def main():
    parser = argparse.ArgumentParser(description="Train Hypothesis Deduction Models")
    parser.add_argument(
        "--model",
        type=str,
        required=True,
        choices=["contrastive", "interaction", "recurrent", "lattice"],
        help="Architecture variant to train",
    )
    parser.add_argument("--config", type=str, default="configs/tiny.yaml", help="Path to YAML config")
    parser.add_argument("--data_dir", type=str, default=None, help="Override dataset directory")
    parser.add_argument("--epochs", type=int, default=None, help="Override epoch count")
    parser.add_argument("--batch_size", type=int, default=None, help="Override batch size")
    parser.add_argument("--lr", type=float, default=None, help="Override learning rate")
    parser.add_argument("--recurrent_steps", type=int, default=None, help="Override recurrent steps T")
    parser.add_argument("--monotonic", type=str, default=None, choices=["true", "false"], help="Override monotonicity")
    parser.add_argument("--device", type=str, default=None, help="Override execution device ('auto', 'cuda', 'cpu')")
    parser.add_argument("--out_dir", type=str, default=None, help="Output directory for checkpoints and logs")
    args = parser.parse_args()

    # Load configuration
    with open(args.config, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    # Overrides
    if args.epochs is not None:
        cfg["training"]["max_epochs"] = args.epochs
    batch_size_explicit = args.batch_size is not None
    if args.batch_size is not None:
        cfg["training"]["batch_size"] = args.batch_size
    if args.lr is not None:
        cfg["training"]["lr"] = args.lr
    if args.recurrent_steps is not None:
        cfg["model"]["num_recurrent_steps"] = args.recurrent_steps
    if args.monotonic is not None:
        cfg["model"]["monotonic_refinement"] = args.monotonic.lower() == "true"
    if args.data_dir is not None:
        cfg["data"]["data_dir"] = args.data_dir

    data_dir = cfg["data"]["data_dir"]
    req_device = args.device or cfg["training"].get("device", "auto")
    device = check_cuda_device(req_device)
    batch_size = int(cfg["training"].get("batch_size", 32))
    if not batch_size_explicit and cfg["training"].get("auto_batch_size", True):
        safe_batch_size = recommended_batch_size(batch_size, device)
        if safe_batch_size != batch_size:
            print(f"[*] Adjusting batch size for {device}: {batch_size} -> {safe_batch_size}")
        batch_size = safe_batch_size

    run_name = f"{args.model}_steps{cfg['model'].get('num_recurrent_steps', 4)}"
    if args.model == "lattice":
        mono_str = "mono" if cfg["model"].get("monotonic_refinement", True) else "nonmono"
        run_name += f"_{mono_str}"

    out_dir = args.out_dir or os.path.join("results", run_name)
    checkpoint_dir = os.path.join(out_dir, "checkpoints")
    log_dir = os.path.join(out_dir, "logs")

    print("=" * 65)
    print(f"[*] TRAINING EXPERIMENT: {run_name.upper()}")
    print(f"[*] Config: {args.config} | Device: {device} | Data: {data_dir}")
    print("=" * 65)

    # Prepare datasets
    train_jsonl = os.path.join(data_dir, "train.jsonl")
    val_jsonl = os.path.join(data_dir, "val.jsonl")
    train_emb = os.path.join(data_dir, "train_embeddings.pt") if cfg["data"].get("use_cached", True) else None
    val_emb = os.path.join(data_dir, "val_embeddings.pt") if cfg["data"].get("use_cached", True) else None

    if not os.path.exists(train_jsonl):
        print(f"[!] Error: Training data not found at {train_jsonl}. Please run generator first.")
        sys.exit(1)

    train_dataset = DeductionDataset(train_jsonl, cached_embeddings_path=train_emb)
    val_dataset = DeductionDataset(val_jsonl, cached_embeddings_path=val_emb) if os.path.exists(val_jsonl) else None

    # Build model
    model = build_model(
        model_type=args.model,
        input_dim=cfg["model"].get("input_dim", 384),
        proj_dim=cfg["model"].get("proj_dim", 256),
        hidden_dim=cfg["model"].get("hidden_dim", 256),
        nhead=cfg["model"].get("nhead", 4),
        num_recurrent_steps=cfg["model"].get("num_recurrent_steps", 4),
        monotonic_refinement=cfg["model"].get("monotonic_refinement", True),
        dropout=cfg["model"].get("dropout", 0.1),
    )

    total_params = sum(p.numel() for p in model.parameters())
    trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    print(f"[+] Model constructed: {model.__class__.__name__}")
    print(f"    Total Parameters: {total_params:,} | Trainable: {trainable_params:,}")

    # Build loss
    loss_weights = cfg.get("loss", {})
    loss_fn = DeductionLoss(
        weight_contrastive=loss_weights.get("contrastive", 1.0),
        weight_viability=loss_weights.get("viability", 1.0),
        weight_step=loss_weights.get("step", 0.5),
        weight_monotonic=loss_weights.get("monotonic", 0.1),
        weight_contradiction=loss_weights.get("contradiction", 0.25),
    )

    # Build trainer
    trainer = Trainer(
        model=model,
        train_dataset=train_dataset,
        val_dataset=val_dataset,
        loss_fn=loss_fn,
        batch_size=batch_size,
        lr=cfg["training"].get("lr", 1e-3),
        weight_decay=cfg["training"].get("weight_decay", 1e-4),
        max_epochs=cfg["training"].get("max_epochs", 10),
        grad_clip=cfg["training"].get("grad_clip", 1.0),
        device=device,
        use_amp=cfg["training"].get("use_amp", False),
        amp_dtype=cfg["training"].get("amp_dtype", "auto"),
        checkpoint_dir=checkpoint_dir,
        log_dir=log_dir,
        patience=cfg["training"].get("patience", 4),
    )

    # Run training
    train_results = trainer.train()

    # Evaluate on Test ID
    test_jsonl = os.path.join(data_dir, "test_id.jsonl")
    test_emb = os.path.join(data_dir, "test_id_embeddings.pt") if cfg["data"].get("use_cached", True) else None
    if os.path.exists(test_jsonl):
        print("[*] Running Test ID evaluation with best checkpoint...")
        best_ckpt = os.path.join(checkpoint_dir, "best_model.pt")
        if os.path.exists(best_ckpt):
            trainer.load_checkpoint(best_ckpt)

        test_dataset = DeductionDataset(test_jsonl, cached_embeddings_path=test_emb)
        from torch.utils.data import DataLoader
        test_loader = DataLoader(
            test_dataset,
            batch_size=batch_size,
            shuffle=False,
            collate_fn=collate_deduction_batch,
        )
        test_metrics = trainer.evaluate(test_loader)
        print(f"[+] Test ID Results:")
        print(f"    Exact Set Accuracy: {test_metrics['exact_set_accuracy'] * 100:.2f}%")
        print(f"    Candidate F1:       {test_metrics['candidate_f1'] * 100:.2f}%")
        print(f"    Precision:          {test_metrics['candidate_precision'] * 100:.2f}%")
        print(f"    Recall:             {test_metrics['candidate_recall'] * 100:.2f}%")
        print(f"    Contradiction Acc:  {test_metrics['contradiction_accuracy'] * 100:.2f}%")
        print(f"    Brier Score:        {test_metrics['brier_score']:.4f}")
        print(f"    ECE:                {test_metrics['ece']:.4f}")

        # Save metrics to disk
        metrics_out = {
            "model": args.model,
            "config": cfg,
            "train_summary": train_results,
            "test_id_metrics": test_metrics,
            "trainable_parameters": trainable_params,
        }
        with open(os.path.join(out_dir, "metrics.json"), "w", encoding="utf-8") as f:
            json.dump(metrics_out, f, indent=2)

    return out_dir


if __name__ == "__main__":
    main()
