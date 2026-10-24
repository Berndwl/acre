"""Unit tests for planners and lookahead search routines."""

import pytest
from research.track1.h07_latent.models import (
    LatentJEPAWorldModel,
    StateEmbeddingGenerator,
    SupervisedTransitionPredictor,
)
from research.track1.h07_latent.planner import (
    GreedyPlanner,
    HybridNeuroSymbolicPlanner,
    LatentJEPALookaheadPlanner,
    SupervisedLookaheadPlanner,
    SymbolicLookaheadPlanner,
)
from research.track1.h07_latent.simulator import ALL_ACTIONS, ActionType, WorkflowEnvironment


def test_greedy_planner():
    embedding_gen = StateEmbeddingGenerator()
    planner = GreedyPlanner(embedding_gen=embedding_gen)
    env = WorkflowEnvironment(family="FAM_DOC_INGEST", seed=42)

    action = planner.plan_next_action(env)
    assert action in ALL_ACTIONS


def test_symbolic_lookahead_planner():
    planner = SymbolicLookaheadPlanner(horizon=3, beam_width=3)
    env = WorkflowEnvironment(family="FAM_DOC_INGEST", seed=42)

    # First action in doc ingest should be VALIDATE_SCHEMA
    action = planner.plan_next_action(env)
    assert action == ActionType.VALIDATE_SCHEMA


def test_supervised_lookahead_planner():
    sup_model = SupervisedTransitionPredictor()
    planner = SupervisedLookaheadPlanner(model=sup_model, horizon=2, beam_width=2)
    env = WorkflowEnvironment(family="FAM_DOC_INGEST", seed=42)

    action = planner.plan_next_action(env)
    assert action in ALL_ACTIONS


def test_latent_jepa_planner():
    latent_model = LatentJEPAWorldModel()
    embedding_gen = StateEmbeddingGenerator()
    planner = LatentJEPALookaheadPlanner(model=latent_model, embedding_gen=embedding_gen, horizon=2, beam_width=2)
    env = WorkflowEnvironment(family="FAM_DOC_INGEST", seed=42)

    action = planner.plan_next_action(env)
    assert action in ALL_ACTIONS


def test_hybrid_planner():
    latent_model = LatentJEPAWorldModel()
    embedding_gen = StateEmbeddingGenerator()
    planner = HybridNeuroSymbolicPlanner(model=latent_model, embedding_gen=embedding_gen, horizon=2, beam_width=2)
    env = WorkflowEnvironment(family="FAM_DOC_INGEST", seed=42)

    action = planner.plan_next_action(env)
    assert action in ALL_ACTIONS
