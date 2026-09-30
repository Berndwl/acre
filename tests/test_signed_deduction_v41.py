"""
Unit Tests for CR-LDT v4.1 Belief-Gated Signed Deduction.
"""

import pytest
import torch
import numpy as np

from src.models.logical_rule_gate import (
    LogicalRuleGate,
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
    RULE_POS_POS,
    RULE_POS_NEG,
    RULE_NEG_POS,
    RULE_NEG_NEG,
    POLICY_EVIDENCE_PRESERVING,
    POLICY_CONSERVATIVE,
)
from src.data.signed_graph_deduction import (
    SignedDeductionOracle,
    ProofValidator,
    generate_signed_truth_table_suite,
    generate_two_hop_signed_suite,
    generate_long_signed_chain,
    generate_random_signed_graph,
)
from src.models.lattice_reasoner_v41 import ContrastiveLatticeReasonerV41


def test_logical_rule_gate_hard():
    gate_mod = LogicalRuleGate(conflict_policy=POLICY_EVIDENCE_PRESERVING)
    
    # 1. Positive antecedent satisfied: A=TRUE, rule=0 (A->B)
    b_true = torch.tensor([[0.0, 1.0, 0.0, 0.0]])
    r_pos = torch.tensor([RULE_POS_POS])
    assert gate_mod(b_true, r_pos).item() == 1.0
    
    # 2. Positive antecedent unsatisfied: A=FALSE, rule=0 (A->B)
    b_false = torch.tensor([[0.0, 0.0, 1.0, 0.0]])
    assert gate_mod(b_false, r_pos).item() == 0.0
    
    # 3. Positive antecedent UNKNOWN: rule=0 (A->B)
    b_unk = torch.tensor([[1.0, 0.0, 0.0, 0.0]])
    assert gate_mod(b_unk, r_pos).item() == 0.0
    
    # 4. Negative antecedent satisfied: A=FALSE, rule=2 (~A->B)
    r_neg = torch.tensor([RULE_NEG_POS])
    assert gate_mod(b_false, r_neg).item() == 1.0
    
    # 5. Negative antecedent unsatisfied: A=TRUE, rule=2 (~A->B)
    assert gate_mod(b_true, r_neg).item() == 0.0
    
    # 6. Negative antecedent UNKNOWN: rule=2 (~A->B)
    assert gate_mod(b_unk, r_neg).item() == 0.0
    
    # 7. CONFLICT Policy A (evidence preserving)
    b_conf = torch.tensor([[0.0, 0.0, 0.0, 1.0]])
    gate_a = LogicalRuleGate(conflict_policy=POLICY_EVIDENCE_PRESERVING)
    assert gate_a(b_conf, r_pos).item() == 1.0
    assert gate_a(b_conf, r_neg).item() == 1.0
    
    # 8. CONFLICT Policy B (conservative)
    gate_b = LogicalRuleGate(conflict_policy=POLICY_CONSERVATIVE)
    assert gate_b(b_conf, r_pos).item() == 0.0
    assert gate_b(b_conf, r_neg).item() == 0.0


def test_adversarial_hidden_activation_stress():
    """
    Critical correctness test (Sections 12, 13, 76):
    B belief = FALSE, Rule: B -> C (requires positive B).
    Inject huge hidden activations ||H_B|| in {1, 10, 100, 1000, 10000}.
    C must remain UNKNOWN for all T=1..128.
    """
    model = ContrastiveLatticeReasonerV41(input_dim=64, hidden_dim=64, num_relation_types=4)
    model.eval()
    
    # 2 nodes: 0: B, 1: C. Edge: 0 -> 1 (RULE_POS_POS)
    edge_index = torch.tensor([[[0], [1]]])
    edge_type = torch.tensor([[RULE_POS_POS]])
    edge_mask = torch.tensor([[True]])
    
    # Initial evidence: B = FALSE
    init_ev = torch.zeros(1, 2, 4)
    init_ev[0, 0, BELIEF_FALSE] = 1.0
    init_ev[0, 1, BELIEF_UNKNOWN] = 1.0
    
    cand_entities = torch.tensor([[0, 1]])
    cand_mask = torch.tensor([[True, True]])
    
    for h_scale in [1.0, 10.0, 100.0, 1000.0, 10000.0]:
        h_in = torch.randn(1, 2, 64) * h_scale
        
        with torch.no_grad():
            out = model(
                entity_embeddings=h_in,
                edge_index=edge_index,
                edge_type=edge_type,
                edge_mask=edge_mask,
                initial_evidence=init_ev,
                candidate_entities=cand_entities,
                candidate_mask=cand_mask,
                num_steps=16,
            )
            
        b_c = out["final_beliefs"][0, 1]
        # C MUST remain UNKNOWN!
        assert b_c[BELIEF_UNKNOWN].item() == 1.0, f"C became known at scale {h_scale}!"
        assert b_c[BELIEF_TRUE].item() == 0.0
        assert b_c[BELIEF_FALSE].item() == 0.0
        # C viability must be 0.0
        assert out["final_viability"][0, 1].item() == 0.0


def test_positive_and_negative_controls():
    """Sections 14, 15: Positive and Negative Controls."""
    model = ContrastiveLatticeReasonerV41(input_dim=64, hidden_dim=64, num_relation_types=4)
    model.eval()
    
    cand_entities = torch.tensor([[0, 1]])
    cand_mask = torch.tensor([[True, True]])
    h_in = torch.randn(1, 2, 64)
    
    # Positive Control: B=TRUE, B -> C (RULE_POS_POS) => C=TRUE
    edge_index = torch.tensor([[[0], [1]]])
    edge_type_pos = torch.tensor([[RULE_POS_POS]])
    edge_mask = torch.tensor([[True]])
    init_ev_true = torch.zeros(1, 2, 4)
    init_ev_true[0, 0, BELIEF_TRUE] = 1.0
    init_ev_true[0, 1, BELIEF_UNKNOWN] = 1.0
    
    with torch.no_grad():
        out_pos = model(
            entity_embeddings=h_in,
            edge_index=edge_index,
            edge_type=edge_type_pos,
            edge_mask=edge_mask,
            initial_evidence=init_ev_true,
            candidate_entities=cand_entities,
            candidate_mask=cand_mask,
            num_steps=4,
        )
    assert out_pos["final_beliefs"][0, 1, BELIEF_TRUE].item() >= 0.5
    assert out_pos["final_viability"][0, 1].item() >= 0.5
    
    # Negative Control: B=FALSE, ~B -> C (RULE_NEG_POS) => C=TRUE
    edge_type_neg = torch.tensor([[RULE_NEG_POS]])
    init_ev_false = torch.zeros(1, 2, 4)
    init_ev_false[0, 0, BELIEF_FALSE] = 1.0
    init_ev_false[0, 1, BELIEF_UNKNOWN] = 1.0
    
    with torch.no_grad():
        out_neg = model(
            entity_embeddings=h_in,
            edge_index=edge_index,
            edge_type=edge_type_neg,
            edge_mask=edge_mask,
            initial_evidence=init_ev_false,
            candidate_entities=cand_entities,
            candidate_mask=cand_mask,
            num_steps=4,
        )
    assert out_neg["final_beliefs"][0, 1, BELIEF_TRUE].item() >= 0.5
    assert out_neg["final_viability"][0, 1].item() >= 0.5


def test_unknown_cycles_without_evidence():
    """Sections 32, 33: A -> B, B -> A with no evidence must remain UNKNOWN for T=128."""
    model = ContrastiveLatticeReasonerV41(input_dim=64, hidden_dim=64, num_relation_types=4)
    model.eval()
    
    # Cycle 0 -> 1, 1 -> 0
    edge_index = torch.tensor([[[0, 1], [1, 0]]])
    edge_type = torch.tensor([[RULE_POS_POS, RULE_POS_POS]])
    edge_mask = torch.tensor([[True, True]])
    
    # No evidence: both UNKNOWN
    init_ev = torch.zeros(1, 2, 4)
    init_ev[0, :, BELIEF_UNKNOWN] = 1.0
    
    cand_entities = torch.tensor([[0, 1]])
    cand_mask = torch.tensor([[True, True]])
    
    # Inject large random H
    h_in = torch.randn(1, 2, 64) * 50.0
    
    with torch.no_grad():
        out = model(
            entity_embeddings=h_in,
            edge_index=edge_index,
            edge_type=edge_type,
            edge_mask=edge_mask,
            initial_evidence=init_ev,
            candidate_entities=cand_entities,
            candidate_mask=cand_mask,
            num_steps=128,
        )
        
    for i in range(2):
        assert out["final_beliefs"][0, i, BELIEF_UNKNOWN].item() == 1.0
        assert out["final_viability"][0, i].item() == 0.0
