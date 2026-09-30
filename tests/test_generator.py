"""
Unit tests for Procedural Dataset Generator.
"""

import os
import pytest
from src.data.generator import generate_dataset_split, generate_benchmark_suite
from src.data.domains import ALL_DOMAINS


def test_generator_deterministic():
    domains = ["circuit", "software"]
    records1 = generate_dataset_split(domains=domains, num_samples=10, seed=123)
    records2 = generate_dataset_split(domains=domains, num_samples=10, seed=123)

    assert len(records1) == 10
    for r1, r2 in zip(records1, records2):
        assert r1["problem_id"] == r2["problem_id"]
        assert r1["candidates"] == r2["candidates"]
        assert r1["viable_candidates"] == r2["viable_candidates"]


def test_all_four_domains_present():
    assert set(ALL_DOMAINS.keys()) == {"circuit", "software", "science", "pipeline"}
    for d_name, d_cls in ALL_DOMAINS.items():
        domain = d_cls()
        import random
        rng = random.Random(42)
        prob = domain.generate_problem(rng=rng, problem_id=f"test_{d_name}")
        assert len(prob.all_candidates) >= 4
        assert len(prob.all_evidence) >= 1
        assert len(prob.steps) >= 2


def test_anti_shortcut_candidate_shuffling():
    records = generate_dataset_split(domains=["circuit"], num_samples=50, seed=999)
    # Check that viable candidates appear across different positions
    positions = [r["viable_candidates"][0] for r in records if len(r["viable_candidates"]) > 0]
    unique_positions = set(positions)
    # Positions should not be all 0 (first candidate)
    assert len(unique_positions) > 1
