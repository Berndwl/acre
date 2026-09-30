"""
Unit tests for Active Information Gathering Module.
"""

import pytest
from src.active_learning import (
    ActiveDiagnosticEpisode,
    DiagnosticTest,
    RandomPolicy,
    ContrastiveGreedyPolicy,
    LatticeInfoGainPolicy,
    run_active_benchmark,
)
from src.data.logic_engine import AbstractHypothesis, AbstractEvidence


def test_active_environment_step():
    cands = [AbstractHypothesis(id=f"c_{i}", name=f"C{i}", category="test") for i in range(4)]
    ev = AbstractEvidence(
        id="ev1",
        observation_type="voltage",
        target_entity="C0",
        observed_value=5,
        incompatible_hypotheses={"c_0", "c_1"},
    )
    test = DiagnosticTest(
        test_id="t1",
        target_entity="C0",
        description="probe",
        observation_type="voltage",
        revealed_evidence=ev,
    )
    ep = ActiveDiagnosticEpisode(
        problem_id="p1",
        domain="circuit",
        state_description="state",
        candidates=cands,
        available_tests=[test],
        target_viable_ids={"c_2", "c_3"},
    )

    assert len(ep.current_viable_ids) == 4
    rev_ev, rem_cands, done = ep.step("t1")
    assert len(rem_cands) == 2
    assert rem_cands == {"c_2", "c_3"}


def test_active_benchmark_run():
    res = run_active_benchmark(num_episodes=5, output_dir="results/test_active")
    assert "RandomPolicy" in res
    assert "LatticeInfoGainPolicy" in res
    assert 0.0 <= res["LatticeInfoGainPolicy"]["solve_rate"] <= 1.0
