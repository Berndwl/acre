"""
ContrastiveLatticeReasonerV41: Belief-Gated Signed Deduction Core for CR-LDT v4.1.

Architectural Principles:
- H proposes. B proves.
- Rules fire ONLY when explicit lattice beliefs satisfy their antecedents.
- LogicalRuleGate enforces hard or soft belief eligibility.
- Zeroing guarantee: unsatisfied rules carry strictly zero message activation (< 1e-8).
- Consequent polarity determines whether positive (TRUE) or negative (FALSE) support is proposed.
- Direct evidence is clamped and immutable.
- Fixed-point stability across T=1..128.
"""

from __future__ import annotations
import torch
import torch.nn as nn
import torch.nn.functional as F
from typing import Dict, List, Tuple, Optional, Any

from .lattice_join import (
    BeliefLatticeJoin,
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
    NUM_BELIEF_STATES,
)
from .logical_rule_gate import (
    LogicalRuleGate,
    RULE_POS_POS,
    RULE_POS_NEG,
    RULE_NEG_POS,
    RULE_NEG_NEG,
    NUM_SIGNED_RULES,
    POLICY_EVIDENCE_PRESERVING,
    POLICY_CONSERVATIVE,
    get_antecedent_polarity,
    get_consequent_polarity,
    POLARITY_POSITIVE,
    POLARITY_NEGATIVE,
)


class BeliefGatedDeductionBlockV41(nn.Module):
    """
    Belief-Gated Recurrent Deduction Block.
    
    Combines:
    1. LogicalRuleGate: computes rule eligibility from B_src.
    2. Message Net: computes continuous message vector from H_src, B_src, and relation embedding.
    3. Belief-Gated Message Zeroing: message(i->j) = gate * raw_message.
    4. Logical Deduction Authorization: only rules with gate > 0 propose new belief support.
    5. Node State Normalization: maintains ||H|| bounded across T=1..128.
    """

    def __init__(
        self,
        hidden_dim: int = 64,
        num_relation_types: int = 4,
        conflict_policy: str = POLICY_EVIDENCE_PRESERVING,
        gate_mode: str = "hard",
        dropout: float = 0.0,
    ):
        super().__init__()
        self.hidden_dim = hidden_dim
        self.num_relation_types = num_relation_types
        self.conflict_policy = conflict_policy
        self.gate_mode = gate_mode

        # 1. Structural Logical Rule Gate
        self.rule_gate = LogicalRuleGate(conflict_policy=conflict_policy)

        # 2. Relation embedding
        self.relation_embed = nn.Embedding(num_relation_types, hidden_dim)

        # 3. Belief state projection
        self.belief_proj = nn.Linear(NUM_BELIEF_STATES, hidden_dim)

        # 4. Message computation: [h_src || belief_proj(b_src) || rel_emb] -> message
        self.message_net = nn.Sequential(
            nn.Linear(hidden_dim * 3, hidden_dim),
            nn.GELU(),
            nn.Dropout(dropout) if dropout > 0.0 else nn.Identity(),
            nn.Linear(hidden_dim, hidden_dim),
        )

        # 5. Node representation update: [h_target || b_target || agg_message] -> delta_h
        self.update_net = nn.Sequential(
            nn.Linear(hidden_dim * 2 + NUM_BELIEF_STATES, hidden_dim),
            nn.GELU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
        )

        # 6. Identity gate for continuous representation update
        self.identity_gate = nn.Linear(hidden_dim * 2 + NUM_BELIEF_STATES, hidden_dim)
        nn.init.constant_(self.identity_gate.bias, -2.0)

        # 7. Representation norm to bound ||H|| across large T
        self.norm_h = nn.LayerNorm(hidden_dim)

    def forward(
        self,
        h_nodes: torch.Tensor,                # [B, N, D]
        b_nodes: torch.Tensor,                # [B, N, 4]
        edge_index: torch.Tensor,             # [B, 2, M]
        edge_type: torch.Tensor,              # [B, M]
        edge_mask: torch.Tensor,              # [B, M] bool
        step_t: int = 1,
        record_trace: bool = False,
    ) -> Tuple[torch.Tensor, torch.Tensor, List[Dict[str, Any]]]:
        """
        Executes one belief-gated deduction wave across all edges in the batch.
        
        Returns:
            h_next: [B, N, D] updated neural representations
            delta_b: [B, N, 3] logically authorized deduction support [delta_true, delta_false, delta_conflict]
            firing_records: list of diagnostic rule-firing records
        """
        B, N, D = h_nodes.shape
        _, _, M = edge_index.shape
        device = h_nodes.device

        bp_nodes = self.belief_proj(b_nodes)  # [B, N, D]

        src = edge_index[:, 0, :]             # [B, M]
        dst = edge_index[:, 1, :]             # [B, M]
        e_type = edge_type                    # [B, M]
        e_mask = edge_mask                    # [B, M] bool

        # Gather source representations across all batches simultaneously
        src_expand_d = src.unsqueeze(-1).expand(-1, -1, D)
        src_expand_4 = src.unsqueeze(-1).expand(-1, -1, 4)
        h_src = torch.gather(h_nodes, 1, src_expand_d)     # [B, M, D]
        b_src = torch.gather(b_nodes, 1, src_expand_4)     # [B, M, 4]
        bp_src = torch.gather(bp_nodes, 1, src_expand_d)   # [B, M, D]
        rel_emb = self.relation_embed(e_type)              # [B, M, D]

        # 1. Compute Logical Rule Gate strictly from B_src and rule_type
        gate = self.rule_gate(
            b_src=b_src.reshape(-1, 4),
            rule_type=e_type.reshape(-1),
            gate_mode=self.gate_mode,
            conflict_policy=self.conflict_policy,
        ).reshape(B, M)                                    # [B, M]
        # Inactive edges are strictly zeroed
        gate = gate * e_mask.float()

        # 2. Compute Raw Continuous Message & Apply Strict Zeroing
        msg_in = torch.cat([h_src, bp_src, rel_emb], dim=-1) # [B, M, 3*D]
        raw_msg = self.message_net(msg_in)                   # [B, M, D]
        gated_msg = raw_msg * gate.unsqueeze(-1)             # Strictly 0.0 when gate == 0

        # 3. Aggregate Incoming Messages into Target Nodes
        dst_expand_d = dst.unsqueeze(-1).expand(-1, -1, D)
        agg_msg = torch.zeros(B, N, D, device=device)
        agg_msg.scatter_add_(1, dst_expand_d, gated_msg)

        # 4. Neural Representation Update (H)
        node_state = torch.cat([h_nodes, b_nodes, agg_msg], dim=-1)
        delta_h = self.update_net(node_state)
        gate_h = torch.sigmoid(self.identity_gate(node_state))
        h_new = self.norm_h(h_nodes + gate_h * delta_h)

        # 5. Authorize Logical Deductions (Delta B) strictly from Satisfied Rules
        is_pos_cons = (e_type == RULE_POS_POS) | (e_type == RULE_NEG_POS)
        is_neg_cons = (e_type == RULE_POS_NEG) | (e_type == RULE_NEG_NEG)

        rule_prop_true = gate * is_pos_cons.float()   # [B, M]
        rule_prop_false = gate * is_neg_cons.float()  # [B, M]

        delta_b = torch.zeros(B, N, 3, device=device)
        delta_b[:, :, 0].scatter_reduce_(1, dst, rule_prop_true, reduce="amax", include_self=True)
        delta_b[:, :, 1].scatter_reduce_(1, dst, rule_prop_false, reduce="amax", include_self=True)

        all_firing_records = []
        if record_trace:
            gate_cpu = gate.cpu()
            rule_prop_true_cpu = rule_prop_true.cpu()
            rule_prop_false_cpu = rule_prop_false.cpu()
            gated_msg_norm_cpu = gated_msg.norm(dim=-1).detach().cpu()
            src_cpu = src.cpu()
            dst_cpu = dst.cpu()
            e_type_cpu = e_type.cpu()
            e_mask_cpu = e_mask.cpu()

            for b in range(B):
                for m in range(M):
                    if e_mask_cpu[b, m]:
                        all_firing_records.append({
                            "batch_idx": b,
                            "step_t": step_t,
                            "rule_idx": m,
                            "source": int(src_cpu[b, m]),
                            "target": int(dst_cpu[b, m]),
                            "rule_type": int(e_type_cpu[b, m]),
                            "gate": float(gate_cpu[b, m]),
                            "message_norm": float(gated_msg_norm_cpu[b, m]),
                            "prop_true": float(rule_prop_true_cpu[b, m]),
                            "prop_false": float(rule_prop_false_cpu[b, m]),
                            "fired": bool(gate_cpu[b, m] > 0.5),
                        })

        return h_new, delta_b, all_firing_records


class ContrastiveLatticeReasonerV41(nn.Module):
    """
    CR-LDT v4.1 Belief-Gated Signed Deduction Architecture.
    
    Guarantees:
    - Absolute separation of representation and proof.
    - Zero message leakage across unsatisfied implications (< 1e-8).
    - Monotonic lattice accumulation with explicit conflict resolution.
    - Fixed-point stability through T=1..128.
    """

    def __init__(
        self,
        input_dim: int = 64,
        hidden_dim: int = 64,
        num_relation_types: int = 4,
        num_recurrent_steps: int = 4,
        conflict_policy: str = POLICY_EVIDENCE_PRESERVING,
        gate_mode: str = "hard",
        dropout: float = 0.0,
    ):
        super().__init__()
        self.input_dim = input_dim
        self.hidden_dim = hidden_dim
        self.num_relation_types = num_relation_types
        self.num_recurrent_steps = num_recurrent_steps
        self.conflict_policy = conflict_policy
        self.gate_mode = gate_mode

        # 1. Node Initialization: fuses candidate embedding + initial evidence distribution
        self.node_init = nn.Sequential(
            nn.Linear(input_dim + NUM_BELIEF_STATES, hidden_dim),
            nn.GELU(),
            nn.LayerNorm(hidden_dim),
        )

        # 2. Shared Belief-Gated Deduction Block
        self.deduction_block = BeliefGatedDeductionBlockV41(
            hidden_dim=hidden_dim,
            num_relation_types=num_relation_types,
            conflict_policy=conflict_policy,
            gate_mode=gate_mode,
            dropout=dropout,
        )

        # 3. Formal 4-Valued Lattice Join
        self.lattice_join = BeliefLatticeJoin()

        # 4. Global Contradiction Head (Optional monitoring)
        self.contradiction_head = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.GELU(),
            nn.Linear(hidden_dim // 2, 1),
            nn.Sigmoid(),
        )

    def forward(
        self,
        entity_embeddings: torch.Tensor,       # [B, N, D_in]
        edge_index: torch.Tensor,              # [B, 2, M]
        edge_type: torch.Tensor,               # [B, M]
        edge_mask: torch.Tensor,               # [B, M] bool
        initial_evidence: torch.Tensor,        # [B, N, 4]
        candidate_entities: torch.Tensor,      # [B, K]
        candidate_mask: torch.Tensor,          # [B, K] bool
        num_steps: Optional[int] = None,
        record_trace: bool = False,
    ) -> Dict[str, Any]:
        """
        Executes T recurrent belief-gated deduction steps.
        """
        B, N, D_in = entity_embeddings.shape
        steps = num_steps if num_steps is not None else self.num_recurrent_steps

        # 1. Initial State H^(0) and B^(0)
        h_0 = self.node_init(torch.cat([entity_embeddings, initial_evidence], dim=-1))
        b_0 = initial_evidence.clone()

        h_t = h_0
        b_t = b_0

        trajectory_beliefs = [b_0]
        trajectory_h_norms = [h_0.norm(dim=-1).mean()]
        all_traces = []

        # 2. Recurrent Deduction Loop
        for t in range(1, steps + 1):
            h_next, delta_b, step_trace = self.deduction_block(
                h_nodes=h_t,
                b_nodes=b_t,
                edge_index=edge_index,
                edge_type=edge_type,
                edge_mask=edge_mask,
                step_t=t,
                record_trace=record_trace,
            )
            if record_trace:
                all_traces.extend(step_trace)

            # Monotonic Lattice Join
            b_next = self.lattice_join(
                b_prev=b_t,
                delta_b=delta_b,
                initial_evidence=initial_evidence,
                clamp_evidence=True,
            )

            h_t = h_next
            b_t = b_next

            trajectory_beliefs.append(b_t)
            trajectory_h_norms.append(h_t.norm(dim=-1).mean())

        traj_tensor = torch.stack(trajectory_beliefs, dim=1)  # [B, T+1, N, 4]

        # 3. Derive Candidate Viability directly from P(TRUE)
        B_sz, K_sz = candidate_entities.shape
        cand_viability = torch.zeros(B_sz, K_sz, device=entity_embeddings.device)
        for b in range(B_sz):
            c_idx = candidate_entities[b]
            cand_viability[b] = b_t[b, c_idx, BELIEF_TRUE]

        # Mask invalid candidates
        cand_viability = torch.where(candidate_mask, cand_viability, torch.zeros_like(cand_viability))

        # Contradiction probability
        global_h = h_t.mean(dim=1)
        p_contradiction = self.contradiction_head(global_h).squeeze(-1)

        return {
            "final_viability": cand_viability,
            "final_beliefs": b_t,
            "final_hidden": h_t,
            "trajectory_belief_probs": traj_tensor,
            "trajectory_h_norms": [n.item() if hasattr(n, "item") else float(n) for n in trajectory_h_norms],
            "p_contradiction": p_contradiction,
            "firing_traces": all_traces,
        }
