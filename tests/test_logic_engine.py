"""
Unit tests for LogicEngine and SymbolicOracle.
"""

import pytest
from src.data.logic_engine import (
    AbstractHypothesis,
    AbstractEvidence,
    SymbolicOracle,
    StepState,
)


def test_symbolic_oracle_monotonicity():
    cands = [
        AbstractHypothesis(id=f"h_{i}", name=f"H{i}", category="test")
        for i in range(5)
    ]

    ev1 = AbstractEvidence(
        id="e1",
        observation_type="test",
        target_entity="E",
        observed_value=1,
        incompatible_hypotheses={"h_0", "h_1"},
    )
    ev2 = AbstractEvidence(
        id="e2",
        observation_type="test",
        target_entity="E",
        observed_value=1,
        incompatible_hypotheses={"h_2"},
    )

    steps = SymbolicOracle.compute_trajectory(cands, [ev1, ev2])

    assert len(steps) == 3  # t=0, t=1, t=2
    # Step 0: all viable
    assert len(steps[0].viable_hypothesis_ids) == 5
    # Step 1: h_0, h_1 eliminated -> 3 remaining
    assert set(steps[1].viable_hypothesis_ids) == {"h_2", "h_3", "h_4"}
    # Step 2: h_2 eliminated -> 2 remaining
    assert set(steps[2].viable_hypothesis_ids) == {"h_3", "h_4"}

    # Verify monotonic lattice property
    assert SymbolicOracle.verify_monotonicity(steps) is True


def test_symbolic_oracle_contradiction():
    cands = [AbstractHypothesis(id="h_0", name="H0", category="test")]
    ev = AbstractEvidence(
        id="e_kill",
        observation_type="test",
        target_entity="E",
        observed_value=0,
        incompatible_hypotheses={"h_0"},
    )
    steps = SymbolicOracle.compute_trajectory(cands, [ev])
    assert steps[-1].is_contradiction is True
    assert len(steps[-1].viable_hypothesis_ids) == 0


def test_minimal_evidence():
    cands = [
        AbstractHypothesis(id=f"h_{i}", name=f"H{i}", category="test")
        for i in range(4)
    ]
    ev_useful = AbstractEvidence(
        id="e_useful",
        observation_type="test",
        target_entity="E",
        observed_value=1,
        incompatible_hypotheses={"h_0", "h_1"},
    )
    ev_useless = AbstractEvidence(
        id="e_useless",
        observation_type="test",
        target_entity="E",
        observed_value=1,
        incompatible_hypotheses=set(),
        is_distractor=True,
    )
    minimal_ids = SymbolicOracle.find_minimal_evidence(cands, [ev_useful, ev_useless])
    assert "e_useful" in minimal_ids
    assert "e_useless" not in minimal_ids
