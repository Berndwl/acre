"""
BeliefLatticeJoin: Formal 4-valued lattice join module for CR-LDT v2.1.

Implements monotonic information accumulation over four categorical epistemic states:
- UNKNOWN: 0 facts known (unconstrained prior / bottom)
- TRUE: node proven true
- FALSE: node proven false / negated
- CONFLICT: contradiction (both true and false asserted)

Lattice Semilattice Properties:
1. UNKNOWN ⊔ TRUE = TRUE
2. UNKNOWN ⊔ FALSE = FALSE
3. TRUE ⊔ TRUE = TRUE
4. FALSE ⊔ FALSE = FALSE
5. TRUE ⊔ FALSE = CONFLICT
6. CONFLICT ⊔ anything = CONFLICT
7. Strict Monotonicity: P(UNKNOWN)^(t+1) <= P(UNKNOWN)^(t)
8. Direct Evidence Immutability: Injected direct facts cannot be erased or returned to UNKNOWN.
"""

from __future__ import annotations
import torch
import torch.nn as nn
import torch.nn.functional as F
from typing import Optional, Tuple, Dict


BELIEF_UNKNOWN = 0
BELIEF_TRUE = 1
BELIEF_FALSE = 2
BELIEF_CONFLICT = 3
NUM_BELIEF_STATES = 4


class BeliefLatticeJoin(nn.Module):
    """
    Differentiable 4-valued Belief Lattice Join.
    
    Takes previous belief state B^(t) and proposed new deductions ΔB^(t),
    and computes the accumulated belief state B^(t+1) adhering to strict lattice semantics.
    """

    def __init__(self, conflict_threshold: float = 0.5):
        super().__init__()
        self.conflict_threshold = conflict_threshold

    def forward(
        self,
        b_prev: torch.Tensor,
        delta_b: torch.Tensor,
        initial_evidence: Optional[torch.Tensor] = None,
        clamp_evidence: bool = True,
    ) -> torch.Tensor:
        """
        Args:
            b_prev: [B, N, 4] previous belief probability distribution:
                    (UNKNOWN, TRUE, FALSE, CONFLICT)
            delta_b: [B, N, 3] or [B, N, 4] proposed additions in [0, 1].
                     If [B, N, 3]: (delta_true, delta_false, delta_conf).
                     If [B, N, 4]: slices 1:4 are used.
            initial_evidence: Optional [B, N, 4] one-hot/distribution of immutable direct evidence.
            clamp_evidence: If True, locks direct evidence nodes so their belief cannot degrade.

        Returns:
            b_next: [B, N, 4] updated categorical belief distribution.
        """
        if delta_b.shape[-1] == 4:
            d_true = delta_b[..., BELIEF_TRUE]
            d_false = delta_b[..., BELIEF_FALSE]
            d_conf = delta_b[..., BELIEF_CONFLICT]
        else:
            d_true = delta_b[..., 0]
            d_false = delta_b[..., 1]
            d_conf = delta_b[..., 2]

        prev_unk = b_prev[..., BELIEF_UNKNOWN]
        prev_true = b_prev[..., BELIEF_TRUE]
        prev_false = b_prev[..., BELIEF_FALSE]
        prev_conf = b_prev[..., BELIEF_CONFLICT]

        # 1. Monotonic support accumulation:
        acc_true = torch.maximum(prev_true, d_true)
        acc_false = torch.maximum(prev_false, d_false)

        # Conflict is triggered when both TRUE and FALSE are genuinely asserted (>= conflict_threshold)
        # or when explicit contradiction is asserted. This prevents sub-threshold residual noise from triggering spurious conflicts.
        both_active = (acc_true >= self.conflict_threshold) & (acc_false >= self.conflict_threshold)
        mutual_conflict = torch.where(both_active, torch.minimum(acc_true, acc_false), torch.zeros_like(acc_true))
        direct_conf = torch.where(d_conf >= self.conflict_threshold, d_conf, torch.zeros_like(d_conf))

        acc_conf = torch.maximum(
            prev_conf,
            torch.maximum(direct_conf, mutual_conflict),
        )

        # 2. Strict Monotonicity: Total known mass can only increase or stay constant
        prev_known = 1.0 - prev_unk
        max_proposal = torch.maximum(acc_true, torch.maximum(acc_false, acc_conf))
        new_known = torch.maximum(prev_known, max_proposal)
        new_unk = torch.clamp(1.0 - new_known, min=0.0, max=1.0)

        # 3. Distribute new_known mass among CONFLICT, TRUE, FALSE
        p_conf = acc_conf * new_known
        rem = (new_known - p_conf).clamp(min=0.0)

        tf_sum = (acc_true + acc_false).clamp(min=1e-8)
        p_true = rem * (acc_true / tf_sum)
        p_false = rem * (acc_false / tf_sum)

        # 4. Strict Direct Evidence Immutability Clamping
        if clamp_evidence and initial_evidence is not None:
            ev_true = initial_evidence[..., BELIEF_TRUE] > 0.5
            ev_false = initial_evidence[..., BELIEF_FALSE] > 0.5
            ev_conf = initial_evidence[..., BELIEF_CONFLICT] > 0.5

            if ev_true.any():
                # Direct TRUE evidence cannot have pure FALSE support; contradictions become CONFLICT
                p_conf = torch.where(ev_true, torch.maximum(p_conf, p_false), p_conf)
                p_false = torch.where(ev_true, torch.zeros_like(p_false), p_false)
                new_unk = torch.where(ev_true, torch.zeros_like(new_unk), new_unk)
                p_true = torch.where(ev_true, (1.0 - p_conf).clamp(min=0.0), p_true)

            if ev_false.any():
                # Direct FALSE evidence cannot have pure TRUE support; contradictions become CONFLICT
                p_conf = torch.where(ev_false, torch.maximum(p_conf, p_true), p_conf)
                p_true = torch.where(ev_false, torch.zeros_like(p_true), p_true)
                new_unk = torch.where(ev_false, torch.zeros_like(new_unk), new_unk)
                p_false = torch.where(ev_false, (1.0 - p_conf).clamp(min=0.0), p_false)

            if ev_conf.any():
                p_conf = torch.where(ev_conf, torch.ones_like(p_conf), p_conf)
                p_true = torch.where(ev_conf, torch.zeros_like(p_true), p_true)
                p_false = torch.where(ev_conf, torch.zeros_like(p_false), p_false)
                new_unk = torch.where(ev_conf, torch.zeros_like(new_unk), new_unk)

        b_next = torch.stack([new_unk, p_true, p_false, p_conf], dim=-1)
        b_next = b_next / b_next.sum(dim=-1, keepdim=True).clamp(min=1e-8)
        return b_next

    @staticmethod
    def belief_distance(b1: torch.Tensor, b2: torch.Tensor) -> torch.Tensor:
        """
        Computes L1 / total variation distance between consecutive belief states:
        sum_k |b1_k - b2_k| / 2
        """
        return 0.5 * torch.sum(torch.abs(b1 - b2), dim=-1)
