"""
Loss functions for Contrastive Lattice Deduction.

Includes:
1. Multi-label Candidate Viability Loss (BCE)
2. Contrastive State-Candidate Alignment Loss (Multi-positive InfoNCE)
3. Step-by-Step Intermediate Trajectory Supervision Loss
4. Monotonicity Refinement Penalty (for soft/ablation testing)
5. Contradiction State Loss (Empty set / Bottom state detection)
"""

from __future__ import annotations
import torch
import torch.nn as nn
import torch.nn.functional as F
from typing import Dict, Any, Optional, Tuple


class DeductionLoss(nn.Module):
    """
    Unified loss module for all deduction models with configurable weights.
    """

    def __init__(
        self,
        weight_contrastive: float = 1.0,
        weight_viability: float = 1.0,
        weight_step: float = 0.5,
        weight_monotonic: float = 0.1,
        weight_contradiction: float = 0.25,
        eps: float = 1e-7,
    ):
        super().__init__()
        self.w_contrast = weight_contrastive
        self.w_viab = weight_viability
        self.w_step = weight_step
        self.w_mono = weight_monotonic
        self.w_contra = weight_contradiction
        self.eps = eps

    def compute_viability_loss(
        self,
        pred_viability: torch.Tensor,   # [B, K] in [0, 1]
        target_viable: torch.Tensor,    # [B, K] in {0, 1}
        mask: torch.Tensor,             # [B, K] bool
    ) -> torch.Tensor:
        """Masked binary cross-entropy on candidate viability."""
        pred = torch.clamp(pred_viability, min=self.eps, max=1.0 - self.eps)
        bce = -(target_viable * torch.log(pred) + (1.0 - target_viable) * torch.log(1.0 - pred))
        masked_bce = bce * mask.float()
        total_valid = torch.clamp(mask.float().sum(), min=1.0)
        return masked_bce.sum() / total_valid

    def compute_contrastive_loss(
        self,
        logits: torch.Tensor,          # [B, K]
        target_viable: torch.Tensor,   # [B, K] in {0, 1}
        mask: torch.Tensor,            # [B, K] bool
    ) -> torch.Tensor:
        """
        Multi-positive InfoNCE loss:
        Aligns state representation with all currently viable candidates.
        """
        B, K = logits.shape
        masked_logits = logits.masked_fill(~mask, -1e4)

        # Log-sum-exp over all valid candidates for denominator
        log_denom = torch.logsumexp(masked_logits, dim=-1, keepdim=True)  # [B, 1]
        log_probs = masked_logits - log_denom                            # [B, K]

        # Multi-positive numerator: sum log-probs of viable candidates
        pos_mask = (target_viable > 0.5) & mask
        num_pos_per_sample = pos_mask.sum(dim=-1).float()  # [B]

        # Samples with at least 1 positive candidate
        has_pos = num_pos_per_sample > 0
        if not has_pos.any():
            return torch.tensor(0.0, device=logits.device, requires_grad=True)

        sample_loss = -(log_probs * pos_mask.float()).sum(dim=-1) / torch.clamp(num_pos_per_sample, min=1.0)
        return sample_loss[has_pos].mean()

    def compute_step_supervision_loss(
        self,
        trajectory_viability: torch.Tensor,  # [B, T_model, K]
        target_step_viable: torch.Tensor,    # [B, T_data, K]
        candidate_mask: torch.Tensor,        # [B, K]
        step_mask: torch.Tensor,             # [B, T_data]
    ) -> torch.Tensor:
        """
        Supervises intermediate deduction steps across the reasoning trajectory.
        Aligns model steps with available data steps.
        """
        B, T_m, K = trajectory_viability.shape
        _, T_d, _ = target_step_viable.shape

        T_comp = min(T_m, T_d)
        if T_comp <= 0:
            return torch.tensor(0.0, device=trajectory_viability.device)

        total_loss = torch.tensor(0.0, device=trajectory_viability.device)
        count = 0

        for t in range(T_comp):
            active_samples = step_mask[:, t]  # [B]
            if not active_samples.any():
                continue

            pred_t = trajectory_viability[active_samples, t, :]
            target_t = target_step_viable[active_samples, t, :]
            mask_t = candidate_mask[active_samples, :]

            step_loss = self.compute_viability_loss(pred_t, target_t, mask_t)
            total_loss = total_loss + step_loss
            count += 1

        return total_loss / max(count, 1)

    def compute_monotonicity_penalty(
        self,
        trajectory_viability: torch.Tensor,  # [B, T, K]
        candidate_mask: torch.Tensor,        # [B, K]
    ) -> torch.Tensor:
        """
        Penalizes any increase in candidate viability: v^(t) > v^(t-1).
        """
        B, T, K = trajectory_viability.shape
        if T <= 1:
            return torch.tensor(0.0, device=trajectory_viability.device)

        # Viability differences between adjacent steps
        diff = trajectory_viability[:, 1:, :] - trajectory_viability[:, :-1, :]  # [B, T-1, K]
        resurrection = F.relu(diff)  # Only positive diffs are violations

        mask_exp = candidate_mask.unsqueeze(1).float()  # [B, 1, K]
        masked_resurrection = resurrection * mask_exp
        total_elements = torch.clamp(mask_exp.sum() * (T - 1), min=1.0)
        return masked_resurrection.sum() / total_elements

    def compute_contradiction_loss(
        self,
        contradiction_prob: torch.Tensor,    # [B]
        target_contradiction: torch.Tensor,  # [B]
    ) -> torch.Tensor:
        """BCE loss for contradiction / bottom state."""
        prob = torch.clamp(contradiction_prob, min=self.eps, max=1.0 - self.eps)
        bce = -(target_contradiction * torch.log(prob) + (1.0 - target_contradiction) * torch.log(1.0 - prob))
        return bce.mean()

    def forward(
        self,
        model_outputs: Dict[str, Any],
        batch: Dict[str, Any],
    ) -> Dict[str, torch.Tensor]:
        """
        Compute aggregate loss and constituent terms.
        """
        final_viab = model_outputs["final_viability"]        # [B, K]
        target_viab = batch["target_viable"]                 # [B, K]
        cand_mask = batch["candidate_mask"]                  # [B, K]
        target_contra = batch["target_contradiction"]        # [B]

        # 1. Viability loss
        loss_viab = self.compute_viability_loss(final_viab, target_viab, cand_mask)

        # 2. Contrastive loss
        logits = model_outputs.get("logits", None)
        if logits is not None and self.w_contrast > 0:
            loss_contrast = self.compute_contrastive_loss(logits, target_viab, cand_mask)
        else:
            loss_contrast = torch.tensor(0.0, device=final_viab.device)

        # 3. Step supervision loss
        traj_viab = model_outputs.get("trajectory_viability", None)
        if traj_viab is not None and "target_step_viable" in batch and self.w_step > 0:
            loss_step = self.compute_step_supervision_loss(
                traj_viab,
                batch["target_step_viable"],
                cand_mask,
                batch["step_mask"],
            )
        else:
            loss_step = torch.tensor(0.0, device=final_viab.device)

        # 4. Monotonicity penalty
        if traj_viab is not None and self.w_mono > 0:
            loss_mono = self.compute_monotonicity_penalty(traj_viab, cand_mask)
        else:
            loss_mono = torch.tensor(0.0, device=final_viab.device)

        # 5. Contradiction loss
        contra_prob = model_outputs.get("contradiction_prob", None)
        if contra_prob is not None and self.w_contra > 0:
            loss_contra = self.compute_contradiction_loss(contra_prob, target_contra)
        else:
            loss_contra = torch.tensor(0.0, device=final_viab.device)

        # Total weighted loss
        total_loss = (
            self.w_viab * loss_viab
            + self.w_contrast * loss_contrast
            + self.w_step * loss_step
            + self.w_mono * loss_mono
            + self.w_contra * loss_contra
        )

        return {
            "loss": total_loss,
            "loss_viability": loss_viab,
            "loss_contrastive": loss_contrast,
            "loss_step": loss_step,
            "loss_monotonic": loss_mono,
            "loss_contradiction": loss_contra,
        }
