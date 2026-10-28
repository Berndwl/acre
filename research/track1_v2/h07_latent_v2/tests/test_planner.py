"""Unit tests for planners under search budget constraints."""

import pytest
import torch
from research.track1_v2.h07_latent_v2.models import LatentJEPAWorldModel, SupervisedStatePredictor
from research.track1_v2.h07_latent_v2.planner import (
    Ablation_UnguardedLatent,
    B0_ReactiveRules,
    B1_OracleSymbolic,
    B1_PartialSymbolic,
    B2_SupervisedGuarded,
    C3_LatentGuarded,
    C4_HybridRanking,
)
from research.track1_v2.h07_latent_v2.simulator import ALL_ACTIONS, ActionType, WorkflowEnvironment


def test_reactive_rules():
    planner = B0_ReactiveRules()
    env = WorkflowEnvironment("FAM_DOC_INGEST", seed=42)
    res = planner.plan_next_action(env)
    assert res.action == ActionType.VALIDATE_SCHEMA


def test_partial_vs_oracle():
    p_partial = B1_PartialSymbolic()
    p_oracle = B1_OracleSymbolic()
    env = WorkflowEnvironment("FAM_DOC_INGEST", seed=42)

    res_p = p_partial.plan_next_action(env)
    res_o = p_oracle.plan_next_action(env)
    assert res_p.action == ActionType.VALIDATE_SCHEMA
    assert res_o.action == ActionType.VALIDATE_SCHEMA


def test_guarded_latent_planner():
    model = LatentJEPAWorldModel()
    planner = C3_LatentGuarded(model)
    env = WorkflowEnvironment("FAM_DETOUR_RESOURCE", seed=42)

    res = planner.plan_next_action(env)
    # The guarded planner must NOT propose illegal actions
    is_legal, _ = env.check_preconditions(env.state, res.action)
    assert is_legal
