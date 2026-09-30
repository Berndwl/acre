"""
Model: ContrastiveLatticeReasonerV21 (CR-LDT v2.1).

Stable Lattice Deduction Architecture:
1. Dual-State Separation:
   - H^(t): continuous neural hidden state (free to evolve)
   - B^(t): explicit 4-valued logical belief lattice (monotonic knowledge accumulation)
2. Deduction Proposal vs Accumulation:
   - DeductionBlock proposes new deductions ΔB^(t) from (H^(t), B^(t), relations)
   - BeliefLatticeJoin strictly enforces semilattice join: B^(t+1) = JOIN(B^(t), ΔB^(t))
3. Immutable Evidence Clamping:
   - Injected direct evidence is permanently locked and cannot regress to UNKNOWN.
4. No-op / Fixed-point Stability:
   - When no new facts fire, ΔB ≈ 0 => B^(t+1) = B^(t) exactly.
   - Prevents unnormalized residual drift and degradation at large T (T=32, 64, 128).
"""

from __future__ import annotations
import torch
import torch.nn as nn
import torch.nn.functional as F
from typing import Dict, Any, Optional, List, Tuple

from src.models.lattice_join import (
    BeliefLatticeJoin,
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
    NUM_BELIEF_STATES,
)

# Relation types
RELATION_IMPLIES = 0        # A -> B
RELATION_NOT_IMPLIES = 1    # A -> NOT B
RELATION_CONJUNCTION = 2    # A & B -> C


class DeductionBlockV21(nn.Module):
    """
    Recurrent deduction block for V2.1.
    Performs relation-aware message passing on joint (H^(t), B^(t)) state
    and proposes new categorical deductions ΔB^(t).
    """

    def __init__(
        self,
        hidden_dim: int = 64,
        num_relation_types: int = 4,
        dropout: float = 0.0,
    ):
        super().__init__()
        self.hidden_dim = hidden_dim
        self.num_relation_types = num_relation_types

        # Relation embeddings
        self.relation_embed = nn.Embedding(num_relation_types, hidden_dim)

        # Belief projection into neural hidden space
        self.belief_proj = nn.Linear(NUM_BELIEF_STATES, hidden_dim)

        # Message computation: [h_source || belief_proj(b_source) || relation_emb] -> message
        self.message_net = nn.Sequential(
            nn.Linear(hidden_dim * 3, hidden_dim),
            nn.GELU(),
            nn.Linear(hidden_dim, hidden_dim),
        )

        # Source gate: assesses whether source node has active/certain belief
        self.source_gate = nn.Sequential(
            nn.Linear(hidden_dim + NUM_BELIEF_STATES, hidden_dim // 2),
            nn.GELU(),
            nn.Linear(hidden_dim // 2, 1),
            nn.Sigmoid(),
        )

        # Node update network: [h_target || b_target || agg_message] -> delta_h
        self.update_net = nn.Sequential(
            nn.Linear(hidden_dim * 2 + NUM_BELIEF_STATES, hidden_dim),
            nn.GELU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
        )

        # Identity gate: initialized with negative bias so zero messages => no change
        self.identity_gate = nn.Linear(hidden_dim * 2 + NUM_BELIEF_STATES, hidden_dim)
        nn.init.constant_(self.identity_gate.bias, -2.0)

        # Deduction proposal head: predicts proposed new support [delta_true, delta_false, delta_conflict] in [0, 1]
        self.proposal_head = nn.Sequential(
            nn.Linear(hidden_dim * 2 + NUM_BELIEF_STATES, hidden_dim),
            nn.GELU(),
            nn.Linear(hidden_dim, 3),
            nn.Sigmoid(),
        )
        nn.init.constant_(self.proposal_head[2].bias, -3.0)

        # Recurrent state normalization: keeps ||H|| bounded across T=1..128
        self.norm_h = nn.LayerNorm(hidden_dim)

    def forward(
        self,
        h_nodes: torch.Tensor,                # [B, N, D]
        b_nodes: torch.Tensor,                # [B, N, 4]
        edge_index: torch.Tensor,             # [B, 2, M]
        edge_type: torch.Tensor,              # [B, M]
        edge_mask: torch.Tensor,              # [B, M] bool
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        """
        Executes one step of message passing.
        Returns:
            h_next: [B, N, D] updated neural hidden state
            delta_b: [B, N, 3] proposed new deduction support
        """
        B, N, D = h_nodes.shape
        _, _, M = edge_index.shape

        b_proj = self.belief_proj(b_nodes)    # [B, N, D]

        h_next_list = []
        delta_b_list = []

        for b in range(B):
            h_b = h_nodes[b]                  # [N, D]
            b_b = b_nodes[b]                  # [N, 4]
            bp_b = b_proj[b]                  # [N, D]
            src = edge_index[b, 0]            # [M]
            dst = edge_index[b, 1]            # [M]
            e_type = edge_type[b]             # [M]
            e_mask = edge_mask[b]             # [M]

            if not e_mask.any():
                h_next_list.append(h_b)
                delta_b_list.append(torch.zeros(N, 3, device=h_nodes.device))
                continue

            active_src = src[e_mask]
            active_dst = dst[e_mask]
            active_type = e_type[e_mask]

            h_src = h_b[active_src]
            bp_src = bp_b[active_src]
            b_src_raw = b_b[active_src]
            rel_emb = self.relation_embed(active_type)

            # Source gate determines if source has active knowledge to transmit
            gate_in = torch.cat([h_src, b_src_raw], dim=-1)
            src_active = self.source_gate(gate_in)   # [M_act, 1]

            msg_in = torch.cat([h_src, bp_src, rel_emb], dim=-1)
            raw_msg = self.message_net(msg_in)
            gated_msg = raw_msg * src_active

            # Aggregate incoming messages into target nodes
            agg_msg = torch.zeros(N, D, device=h_nodes.device)
            agg_msg.index_add_(0, active_dst, gated_msg)

            # Node update with normalization to prevent activation explosion across large T
            node_state_full = torch.cat([h_b, b_b, agg_msg], dim=-1)
            delta_h = self.update_net(node_state_full)
            gate = torch.sigmoid(self.identity_gate(node_state_full))
            h_new = self.norm_h(h_b + gate * delta_h)

            # Propose new deductions, gated by incoming message presence to preserve no-op fixed points
            prop_in = torch.cat([h_new, bp_b, b_b], dim=-1)
            has_msg = (agg_msg.norm(dim=-1, keepdim=True) > 1e-4).float()
            delta_b = self.proposal_head(prop_in) * has_msg  # [N, 3] in [0, 1]

            h_next_list.append(h_new)
            delta_b_list.append(delta_b)

        return torch.stack(h_next_list, dim=0), torch.stack(delta_b_list, dim=0)



class ContrastiveLatticeReasonerV21(nn.Module):
    """
    CR-LDT v2.1 Architecture with Stable Lattice Accumulation.
    Combines:
    1. Node Initialization: Persistent H^(0) and categorical B^(0)
    2. Recurrent Deduction Loop:
       - DeductionBlockV21 proposes ΔB^(t)
       - BeliefLatticeJoin monotonically updates B^(t+1)
       - Immutable direct evidence clamping
    3. Derived Candidate Viability: v_k^(t) = B^(t)[:, cand_k, TRUE]
    4. Fixed Point Stability: No-op invariance across T=1..128
    """

    def __init__(
        self,
        input_dim: int = 64,
        hidden_dim: int = 64,
        num_relation_types: int = 4,
        num_recurrent_steps: int = 4,
        dropout: float = 0.0,
    ):
        super().__init__()
        self.input_dim = input_dim
        self.hidden_dim = hidden_dim
        self.num_recurrent_steps = num_recurrent_steps

        # 1. Node Initialization: fuses entity embedding + initial evidence one-hot
        self.node_init = nn.Sequential(
            nn.Linear(input_dim + NUM_BELIEF_STATES, hidden_dim),
            nn.GELU(),
            nn.LayerNorm(hidden_dim),
        )

        # 2. Shared Recurrent Deduction Block
        self.deduction_block = DeductionBlockV21(
            hidden_dim=hidden_dim,
            num_relation_types=num_relation_types,
            dropout=dropout,
        )

        # 3. Explicit Lattice Join
        self.lattice_join = BeliefLatticeJoin()

        # 4. Global Contradiction Head
        self.contradiction_head = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.GELU(),
            nn.Linear(hidden_dim // 2, 1),
        )

    def forward(
        self,
        entity_embeddings: torch.Tensor,      # [B, N, D]
        edge_index: torch.Tensor,             # [B, 2, M]
        edge_type: torch.Tensor,              # [B, M]
        edge_mask: torch.Tensor,              # [B, M] bool
        initial_evidence: torch.Tensor,       # [B, N, 4]
        candidate_entities: torch.Tensor,     # [B, K]
        candidate_mask: torch.Tensor,         # [B, K] bool
        num_steps: Optional[int] = None,
        clamp_evidence: bool = True,
        **kwargs,
    ) -> Dict[str, Any]:
        B, N, D = entity_embeddings.shape
        _, K = candidate_entities.shape
        T = num_steps if num_steps is not None else self.num_recurrent_steps

        # --- Step 0: Initialize Continuous State H^(0) and Belief Lattice B^(0) ---
        fused_init = torch.cat([entity_embeddings, initial_evidence], dim=-1)
        h_curr = self.node_init(fused_init)   # [B, N, H]

        # B^(0) is initialized exactly from initial evidence
        # If no evidence is provided, initial_evidence is one-hot UNKNOWN [1, 0, 0, 0]
        b_curr = initial_evidence.clone().float()

        trajectory_h = [h_curr]
        trajectory_b = [b_curr]
        trajectory_delta_b = []
        trajectory_viability = []

        # Candidate viability at t=0: v_k^(0) = B^(0)[entity_k, TRUE]
        cand_viab_0 = torch.gather(
            b_curr[:, :, BELIEF_TRUE],
            dim=1,
            index=candidate_entities,
        ).masked_fill(~candidate_mask, 0.0)
        trajectory_viability.append(cand_viab_0)

        # --- Steps 1 .. T: Recurrent Deduction Loop ---
        for t in range(1, T + 1):
            # Propose new deductions
            h_next, delta_b = self.deduction_block(
                h_nodes=h_curr,
                b_nodes=b_curr,
                edge_index=edge_index,
                edge_type=edge_type,
                edge_mask=edge_mask,
            )

            # Monotonic Lattice Accumulation with Immutable Evidence
            b_next = self.lattice_join(
                b_prev=b_curr,
                delta_b=delta_b,
                initial_evidence=initial_evidence,
                clamp_evidence=clamp_evidence,
            )

            h_curr = h_next
            b_curr = b_next

            trajectory_h.append(h_curr)
            trajectory_b.append(b_curr)
            trajectory_delta_b.append(delta_b)

            # Derive candidate viability at step t: v_k^(t) = B^(t)[entity_k, TRUE]
            cand_viab_t = torch.gather(
                b_curr[:, :, BELIEF_TRUE],
                dim=1,
                index=candidate_entities,
            ).masked_fill(~candidate_mask, 0.0)
            trajectory_viability.append(cand_viab_t)

        final_h = trajectory_h[-1]
        final_b = trajectory_b[-1]
        final_viability = trajectory_viability[-1]

        # Contradiction prediction
        global_repr = final_h.mean(dim=1)
        contra_logits = self.contradiction_head(global_repr).squeeze(-1)
        max_conflict_prob = final_b[:, :, BELIEF_CONFLICT].max(dim=-1)[0]
        contra_prob = torch.clamp(torch.sigmoid(contra_logits) + max_conflict_prob, max=1.0)

        return {
            "final_hidden": final_h,
            "final_belief_probs": final_b,
            "final_viability": final_viability,
            "viability_probs": final_viability,
            "contradiction_prob": contra_prob,
            "contradiction_logits": contra_logits,
            "trajectory_viability": torch.stack(trajectory_viability, dim=1),       # [B, T+1, K]
            "trajectory_belief_probs": torch.stack(trajectory_b, dim=1),            # [B, T+1, N, 4]
            "trajectory_delta_b": torch.stack(trajectory_delta_b, dim=1) if trajectory_delta_b else None, # [B, T, N, 3]
        }
