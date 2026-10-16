"""
Training Pipeline for Contrastive Lattice Deduction Models.

Supports AdamW, gradient clipping, early stopping, checkpointing,
TensorBoard logging, and comprehensive validation evaluation.
"""

from __future__ import annotations
import os
import time
import json
import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from torch.utils.tensorboard import SummaryWriter
from typing import Dict, Any, Optional, List, Tuple
from tqdm import tqdm

from .losses import DeductionLoss
from ..evaluation.metrics import compute_metrics
from ..data.dataset import DeductionDataset, collate_deduction_batch
from ..runtime.hardware import resolve_amp_dtype


class Trainer:
    """
    Standardized trainer for all deduction models.
    """

    def __init__(
        self,
        model: nn.Module,
        train_dataset: DeductionDataset,
        val_dataset: Optional[DeductionDataset] = None,
        loss_fn: Optional[DeductionLoss] = None,
        optimizer: Optional[torch.optim.Optimizer] = None,
        batch_size: int = 32,
        lr: float = 1e-3,
        weight_decay: float = 1e-4,
        max_epochs: int = 15,
        grad_clip: float = 1.0,
        device: str = "cpu",
        use_amp: bool = False,
        amp_dtype: str = "auto",
        checkpoint_dir: str = "checkpoints",
        log_dir: str = "logs",
        patience: int = 5,
    ):
        self.device = torch.device(device)
        self.model = model.to(self.device)
        self.train_dataset = train_dataset
        self.val_dataset = val_dataset
        self.batch_size = batch_size
        self.max_epochs = max_epochs
        self.grad_clip = grad_clip
        self.use_amp = use_amp and (self.device.type == "cuda")
        self.amp_dtype = resolve_amp_dtype(self.device.type, amp_dtype)
        self.checkpoint_dir = checkpoint_dir
        self.log_dir = log_dir
        self.patience = patience

        self.loss_fn = loss_fn if loss_fn is not None else DeductionLoss().to(self.device)
        self.optimizer = optimizer if optimizer is not None else torch.optim.AdamW(
            self.model.parameters(), lr=lr, weight_decay=weight_decay
        )

        self.train_loader = DataLoader(
            train_dataset,
            batch_size=batch_size,
            shuffle=True,
            collate_fn=collate_deduction_batch,
        )

        self.val_loader = None
        if val_dataset is not None:
            self.val_loader = DataLoader(
                val_dataset,
                batch_size=batch_size,
                shuffle=False,
                collate_fn=collate_deduction_batch,
            )

        os.makedirs(checkpoint_dir, exist_ok=True)
        os.makedirs(log_dir, exist_ok=True)
        self.writer = SummaryWriter(log_dir=log_dir)

    def train_epoch(self, epoch: int) -> Dict[str, float]:
        self.model.train()
        total_loss = 0.0
        loss_components: Dict[str, float] = {}
        batch_count = 0

        pbar = tqdm(self.train_loader, desc=f"Epoch {epoch}/{self.max_epochs} [Train]", leave=False)
        for batch in pbar:
            # Move batch tensors to device
            batch_device = {
                k: v.to(self.device) if isinstance(v, torch.Tensor) else v
                for k, v in batch.items()
            }

            self.optimizer.zero_grad()

            with torch.amp.autocast(
                device_type=self.device.type,
                dtype=self.amp_dtype,
                enabled=self.use_amp,
            ):
                outputs = self.model(
                    state_embeddings=batch_device["state_embeddings"],
                    candidate_embeddings=batch_device["candidate_embeddings"],
                    candidate_mask=batch_device["candidate_mask"],
                )
                loss_dict = self.loss_fn(outputs, batch_device)
                loss = loss_dict["loss"]

            loss.backward()
            if self.grad_clip > 0:
                torch.nn.utils.clip_grad_norm_(self.model.parameters(), self.grad_clip)
            self.optimizer.step()

            # Accumulate metrics
            total_loss += loss.item()
            for k, v in loss_dict.items():
                loss_components[k] = loss_components.get(k, 0.0) + v.item()

            batch_count += 1
            pbar.set_postfix({"loss": f"{loss.item():.4f}"})

        # Average losses
        avg_losses = {k: v / max(batch_count, 1) for k, v in loss_components.items()}
        for k, v in avg_losses.items():
            self.writer.add_scalar(f"train/{k}", v, epoch)

        return avg_losses

    @torch.no_grad()
    def evaluate(self, data_loader: Optional[DataLoader] = None, num_steps_override: Optional[int] = None) -> Dict[str, Any]:
        """Runs evaluation over a DataLoader and computes all benchmark metrics."""
        loader = data_loader if data_loader is not None else self.val_loader
        if loader is None:
            return {}

        self.model.eval()
        all_pred_viab = []
        all_target_viab = []
        all_masks = []
        all_pred_contra = []
        all_target_contra = []
        all_depths = []
        all_candidate_counts = []

        total_loss = 0.0
        batch_count = 0

        for batch in loader:
            batch_device = {
                k: v.to(self.device) if isinstance(v, torch.Tensor) else v
                for k, v in batch.items()
            }

            outputs = self.model(
                state_embeddings=batch_device["state_embeddings"],
                candidate_embeddings=batch_device["candidate_embeddings"],
                candidate_mask=batch_device["candidate_mask"],
                num_steps=num_steps_override,
            )
            loss_dict = self.loss_fn(outputs, batch_device)
            total_loss += loss_dict["loss"].item()
            batch_count += 1

            # Extract numpy arrays
            p_viab = outputs["final_viability"].detach().cpu().numpy()
            t_viab = batch["target_viable"].cpu().numpy()
            c_mask = batch["candidate_mask"].cpu().numpy()
            p_contra = outputs["contradiction_prob"].detach().cpu().numpy()
            t_contra = batch["target_contradiction"].cpu().numpy()

            all_pred_viab.append(p_viab)
            all_target_viab.append(t_viab)
            all_masks.append(c_mask)
            all_pred_contra.append(p_contra)
            all_target_contra.append(t_contra)

            # Metadata
            for b_idx in range(len(batch["problem_ids"])):
                all_candidate_counts.append(int(c_mask[b_idx].sum()))
                # Depth from problem record
                all_depths.append(int(batch["step_mask"][b_idx].sum().item()))

        import numpy as np
        pred_viab_np = np.concatenate(all_pred_viab, axis=0)
        target_viab_np = np.concatenate(all_target_viab, axis=0)
        mask_np = np.concatenate(all_masks, axis=0)
        pred_contra_np = np.concatenate(all_pred_contra, axis=0)
        target_contra_np = np.concatenate(all_target_contra, axis=0)

        metrics = compute_metrics(
            pred_viabilities=pred_viab_np,
            target_viabilities=target_viab_np,
            candidate_masks=mask_np,
            pred_contradictions=pred_contra_np,
            target_contradictions=target_contra_np,
            depths=np.array(all_depths),
            candidate_counts=np.array(all_candidate_counts),
        )
        metrics["val_loss"] = total_loss / max(batch_count, 1)

        return metrics

    def train(self) -> Dict[str, Any]:
        """Full training loop with early stopping."""
        print(f"[*] Starting training on {self.device} for {self.max_epochs} epochs...")
        best_val_metric = -1.0
        best_epoch = 0
        patience_counter = 0
        training_history = []

        start_time = time.time()

        for epoch in range(1, self.max_epochs + 1):
            train_metrics = self.train_epoch(epoch)

            val_metrics = {}
            if self.val_loader is not None:
                val_metrics = self.evaluate()
                for k, v in val_metrics.items():
                    if isinstance(v, (int, float)):
                        self.writer.add_scalar(f"val/{k}", v, epoch)

                exact_acc = val_metrics.get("exact_set_accuracy", 0.0)
                f1 = val_metrics.get("candidate_f1", 0.0)
                print(
                    f"[Epoch {epoch:02d}] Train Loss: {train_metrics['loss']:.4f} | "
                    f"Val Loss: {val_metrics['val_loss']:.4f} | "
                    f"Exact Acc: {exact_acc * 100:.2f}% | "
                    f"F1: {f1 * 100:.2f}% | "
                    f"Contra Acc: {val_metrics['contradiction_accuracy'] * 100:.2f}%"
                )

                # Check for improvement
                target_metric = exact_acc
                if target_metric > best_val_metric:
                    best_val_metric = target_metric
                    best_epoch = epoch
                    patience_counter = 0
                    # Save best checkpoint
                    self.save_checkpoint("best_model.pt", epoch, val_metrics)
                else:
                    patience_counter += 1
                    if patience_counter >= self.patience:
                        print(f"[*] Early stopping triggered after {epoch} epochs (Best Epoch: {best_epoch}).")
                        break

            training_history.append({
                "epoch": epoch,
                "train_metrics": train_metrics,
                "val_metrics": val_metrics,
            })

        total_time = time.time() - start_time
        print(f"[+] Training completed in {total_time:.2f}s. Best Exact Acc: {best_val_metric * 100:.2f}% (Epoch {best_epoch})")

        # Save final model
        self.save_checkpoint("final_model.pt", epoch, val_metrics)
        self.writer.close()

        return {
            "total_time": total_time,
            "best_epoch": best_epoch,
            "best_val_metric": best_val_metric,
            "history": training_history,
        }

    def save_checkpoint(self, filename: str, epoch: int, metrics: Dict[str, Any]) -> str:
        filepath = os.path.join(self.checkpoint_dir, filename)
        torch.save({
            "epoch": epoch,
            "model_state_dict": self.model.state_dict(),
            "optimizer_state_dict": self.optimizer.state_dict(),
            "metrics": metrics,
        }, filepath)
        return filepath

    def load_checkpoint(self, filepath: str) -> None:
        checkpoint = torch.load(filepath, map_location=self.device, weights_only=False)
        self.model.load_state_dict(checkpoint["model_state_dict"])
