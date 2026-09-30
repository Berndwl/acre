"""
Unit tests for BeliefLatticeJoin module in CR-LDT v2.1.
"""

import pytest
import torch
from src.models.lattice_join import (
    BeliefLatticeJoin,
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
)


def test_lattice_semantics():
    join = BeliefLatticeJoin()

    # 1. UNKNOWN + TRUE -> TRUE
    b0 = torch.zeros(1, 1, 4)
    b0[0, 0, BELIEF_UNKNOWN] = 1.0
    d_true = torch.tensor([[[0.95, 0.0, 0.0]]])
    b1 = join(b0, d_true)
    assert b1[0, 0, BELIEF_TRUE] >= 0.90
    assert b1[0, 0, BELIEF_UNKNOWN] <= 0.10

    # 2. UNKNOWN + FALSE -> FALSE
    d_false = torch.tensor([[[0.0, 0.92, 0.0]]])
    b_f = join(b0, d_false)
    assert b_f[0, 0, BELIEF_FALSE] >= 0.90
    assert b_f[0, 0, BELIEF_UNKNOWN] <= 0.10

    # 3. TRUE + TRUE -> stays TRUE
    d_true2 = torch.tensor([[[0.98, 0.0, 0.0]]])
    b2 = join(b1, d_true2)
    assert b2[0, 0, BELIEF_TRUE] >= b1[0, 0, BELIEF_TRUE]

    # 4. Zero delta -> Exact fixed point
    d_zero = torch.tensor([[[0.0, 0.0, 0.0]]])
    b_fixed = join(b2, d_zero)
    assert torch.allclose(b2, b_fixed, atol=1e-5)

    # 5. TRUE + FALSE -> CONFLICT
    b_contra = join(b2, torch.tensor([[[0.0, 0.95, 0.0]]]))
    assert b_contra[0, 0, BELIEF_CONFLICT] >= 0.90
    assert b_contra[0, 0, BELIEF_TRUE] < 0.10

    # 6. CONFLICT + TRUE -> remains CONFLICT
    b_still_conf = join(b_contra, torch.tensor([[[0.99, 0.0, 0.0]]]))
    assert b_still_conf[0, 0, BELIEF_CONFLICT] >= 0.90


def test_evidence_immutability():
    join = BeliefLatticeJoin()

    # Direct evidence node: A is TRUE
    ev = torch.zeros(1, 1, 4)
    ev[0, 0, BELIEF_TRUE] = 1.0

    b0 = ev.clone()
    # Attempt to zero it out with empty delta
    d_zero = torch.zeros(1, 1, 3)
    b_next = join(b0, d_zero, initial_evidence=ev, clamp_evidence=True)
    assert b_next[0, 0, BELIEF_TRUE] == 1.0
    assert b_next[0, 0, BELIEF_UNKNOWN] == 0.0

    # Contradiction causes it to transition to CONFLICT, never UNKNOWN
    d_false = torch.tensor([[[0.0, 1.0, 0.0]]])
    b_contra = join(b0, d_false, initial_evidence=ev, clamp_evidence=True)
    assert b_contra[0, 0, BELIEF_CONFLICT] == 1.0
    assert b_contra[0, 0, BELIEF_UNKNOWN] == 0.0


def test_differentiability():
    join = BeliefLatticeJoin()
    logits = torch.randn(2, 4, 3, requires_grad=True)
    delta = torch.sigmoid(logits)
    b0 = torch.zeros(2, 4, 4)
    b0[..., BELIEF_UNKNOWN] = 1.0

    b_out = join(b0, delta)
    loss = (b_out[..., BELIEF_TRUE] ** 2).sum()
    loss.backward()

    assert logits.grad is not None
    assert not torch.isnan(logits.grad).any()
    assert logits.grad.abs().sum() > 0.0
