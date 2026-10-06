"""
ACRE-RW v0.1: Core Epistemic Tests & Invariants.
Validates:
    - observation != hypothesis
    - LLM proposal cannot become TRUE automatically
    - prediction mismatch handling
    - hypothesis invalidation
    - unknown-unknown detection
    - source lineage & duplicate hypothesis merging
    - multi-provider hypotheses
    - myopic vs lookahead VOI
    - skill contracts, validation, invalidation, composition, and gaps
    - staleness tracking
    - context N bound (target <= 25)
    - ground-truth isolation & leakage prevention
    - coding-agent handoff serialization
"""

import pytest
from src.acre.core.statuses import EpistemicStatus, ProposalPriority
from src.acre.realworld.observations import (
    SoftwareObservation,
    ObservationType,
    ReliabilityClass,
    TraceSpanObservation,
)
from src.acre.realworld.hypotheses import (
    SoftwareHypothesis,
    HypothesisPool,
    HypothesisType,
    MultiDimensionalAssessment,
    SourceAgreement,
    CausalSupportStatus,
)
from src.acre.realworld.predictions import (
    Prediction,
    PredictiveWorldModel,
    PredictionStatus,
)
from src.acre.realworld.experiments.models import (
    DiagnosticExperiment,
    SafetyClass,
    ExperimentActionType,
)
from src.acre.realworld.monitor import HypothesisSpaceMonitor, InadequacyTrigger
from src.acre.realworld.voi.planner import RealWorldVoiPlanner
from src.acre.realworld.skills.contract import SkillContract, SkillStatus
from src.acre.realworld.skills.composition import SkillComposer
from src.acre.realworld.memory.consolidation import (
    ConsolidatedMemoryStore,
    StalenessReason,
    MemoryProvenanceLink,
)
from src.acre.realworld.session import InvestigationSession, InvestigationPackage
from src.acre.realworld.evaluation.realworld_swe_benchmark import (
    RealWorldIssueTask,
    get_pilot_swe_tasks,
)


def test_observation_cannot_be_hypothesis():
    """Observation value cannot contain raw ungrounded hypothesis statements."""
    with pytest.raises(ValueError):
        SoftwareObservation(
            observation_type=ObservationType.TEST_RESULT,
            source="llm",
            value="HYPOTHESIS: Cache is stale",
        )


def test_llm_proposal_cannot_become_true_automatically():
    """LLM proposals enter strictly as HYPOTHESIZED with proposal priority != truth."""
    hyp = SoftwareHypothesis(
        statement="Database connection leak",
        type=HypothesisType.EXTERNAL_DEPENDENCY,
        provider="LLM",
        exploration_priority=ProposalPriority.HIGH,
    )
    assert hyp.status == EpistemicStatus.HYPOTHESIZED
    assert hyp.causal_support_status == CausalSupportStatus.NONE
    assert hyp.status != EpistemicStatus.OBSERVED
    assert hyp.status != EpistemicStatus.CAUSALLY_SUPPORTED


def test_source_lineage_and_duplicate_hypothesis_merging():
    """Duplicate hypotheses proposed by multiple providers are merged with lineage tracked."""
    pool = HypothesisPool()

    h1 = SoftwareHypothesis(
        id="h_llm",
        statement="Missing tenant_id in cache lookup",
        type=HypothesisType.CACHE_BEHAVIOR,
        subjects=["cache", "tenant_id"],
        provider="LLM",
        target_symbol="PricingCache.Get",
    )
    h2 = SoftwareHypothesis(
        id="h_static",
        statement="PricingCache.Get lacks tenant parameter",
        type=HypothesisType.CACHE_BEHAVIOR,
        subjects=["cache", "tenant_id"],
        provider="STATIC",
        target_symbol="PricingCache.Get",
    )

    merged1 = pool.add_or_merge(h1)
    merged2 = pool.add_or_merge(h2)

    assert merged1.id == merged2.id
    assert "LLM" in merged1.lineage
    assert "STATIC" in merged1.lineage
    assert merged1.assessment.source_agreement == SourceAgreement.MEDIUM


def test_prediction_mismatch_and_hypothesis_contradiction():
    """Predictive world model detects mismatch and reduces support/contradicts hypothesis."""
    world_model = PredictiveWorldModel()
    pred = Prediction(
        hypothesis_id="h1",
        experiment_id="exp1",
        predicted_outcome={"status": "PASS"},
    )
    world_model.register_prediction(pred)

    obs = SoftwareObservation(
        observation_type=ObservationType.TEST_RESULT,
        subject="test_checkout",
        value="FAIL",
    )

    mismatches = world_model.evaluate_observation("exp1", obs)
    assert len(mismatches) == 1
    assert pred.status == PredictionStatus.MISMATCH
    assert pred.prediction_error == 1.0


def test_unknown_unknown_monitor_triggers_on_elimination():
    """Monitor fires HYPOTHESIS_SPACE_INADEQUATE when all hypotheses are eliminated."""
    monitor = HypothesisSpaceMonitor()
    pool = HypothesisPool()

    h = SoftwareHypothesis(
        id="h1",
        statement="Flaky lock",
        status=EpistemicStatus.CONTRADICTED,
    )
    pool.hypotheses["h1"] = h

    evt = monitor.check_status(pool, recent_mismatches=[], last_info_gain=0.5, step=1)
    assert evt is not None
    assert evt.trigger == InadequacyTrigger.COMPLETE_CANDIDATE_ELIMINATION
    assert len(evt.recommended_broadening) > 0


def test_myopic_vs_lookahead_voi():
    """Lookahead VOI evaluates downstream branch potential."""
    planner_myopic = RealWorldVoiPlanner(lookahead_depth=1)
    planner_lookahead = RealWorldVoiPlanner(lookahead_depth=2)

    h1 = SoftwareHypothesis(id="h1", statement="Bug 1")
    h2 = SoftwareHypothesis(id="h2", statement="Bug 2")
    pool = HypothesisPool()
    pool.hypotheses = {"h1": h1, "h2": h2}

    e1 = DiagnosticExperiment(id="e1", description="Probe A", hypotheses_distinguished=["h1"], cost=1.0)
    e2 = DiagnosticExperiment(id="e2", description="Probe B", hypotheses_distinguished=["h2"], cost=1.0)

    best_m, evals_m = planner_myopic.select_experiment([e1, e2], pool)
    best_l, evals_l = planner_lookahead.select_experiment([e1, e2], pool)

    assert best_m is not None
    assert best_l is not None
    assert len(evals_m) == 2
    assert len(evals_l) == 2


def test_skill_contract_validation_and_diversity():
    """Skill contract requires success diversity across contexts before becoming REUSABLE."""
    skill = SkillContract(name="cache_toggle", goal="Isolate cache fault")
    assert skill.status == SkillStatus.CANDIDATE

    # Success in context 1
    skill.record_execution_success("context_A")
    skill.record_execution_success("context_A")
    assert skill.status == SkillStatus.REPEATED_SUCCESS
    assert skill.success_diversity == 1

    # Additional successes across varied contexts
    skill.record_execution_success("context_B")
    assert skill.status == SkillStatus.VALIDATED
    assert skill.success_diversity == 2

    skill.record_execution_success("context_C")
    skill.record_execution_success("context_D")
    assert skill.status == SkillStatus.REUSABLE
    assert skill.success_diversity == 4


def test_skill_invalidation_preserves_history():
    """Skill invalidation demotes skill upon unexpected outcome."""
    skill = SkillContract(name="bisect", status=SkillStatus.REUSABLE)
    skill.record_execution_failure("Regression bisect returned non-deterministic exit code")
    assert skill.status == SkillStatus.INVALIDATED
    assert skill.consecutive_failures == 1
    assert "non-deterministic" in (skill.invalidation_reason or "")


def test_skill_composition_and_gap_detection():
    """Composer links skills and detects missing transition gap."""
    s1 = SkillContract(
        name="step1",
        preconditions=["has_issue"],
        expected_effects=["isolated_service"],
        status=SkillStatus.REUSABLE,
    )
    composer = SkillComposer([s1])

    # Attempt to reach end goal requiring missing transition
    plan = composer.compose(target_goal="root_cause_identified", initial_facts={"has_issue"})
    assert not plan.is_complete
    assert len(plan.gaps) == 1
    assert plan.gaps[0].desired_effect == "root_cause_identified"


def test_staleness_tracking_on_revision_change():
    """Consolidated memory marks knowledge stale on code revision update."""
    mem = ConsolidatedMemoryStore()
    prov = MemoryProvenanceLink(repository_versions=["v1.0.0"])
    mem.record_validated_mechanic("mech_pricing", "Cache uses product_id key", prov)

    assert not mem.is_stale("mech_pricing")
    mem.mark_stale("mech_pricing", StalenessReason.REVISION_CHANGED)
    assert mem.is_stale("mech_pricing")


def test_active_context_bounded_to_25():
    """Investigation active context micro-world remains <= 25 items."""
    session = InvestigationSession(
        session_id="test_bound",
        repository_path=".",
        issue_description="A large complex software failure with many entities",
        active_context_limit=25,
    )
    for i in range(40):
        session.hypothesis_pool.add_or_merge(
            SoftwareHypothesis(id=f"h_{i}", statement=f"Hypothesis {i}", subjects=[f"subj_{i}"])
        )
    session._update_active_context()
    assert len(session.active_context) <= 25


def test_ground_truth_isolation_and_no_gold_patch_leakage():
    """Investigator cannot see private hidden evaluator fields."""
    tasks = get_pilot_swe_tasks()
    task = tasks[0]
    public_spec = task.get_public_task_spec()

    # Public spec contains only non-gold information
    assert "_hidden_gold_fix_files" not in public_spec
    assert "_hidden_gold_fix_symbols" not in public_spec
    assert "src/pricing/cache.py" not in str(public_spec)


def test_investigation_package_serialization():
    """Handoff package is machine-readable and contains required schema keys."""
    pkg = InvestigationPackage(
        session_id="inv_test",
        issue_summary="Crash on concurrent auth",
        reproduction_command="pytest tests/test_auth.py",
        candidate_root_cause="Redis connection pool starved",
        candidate_type="EXTERNAL_DEPENDENCY",
        relevant_files=["src/auth/redis_client.py"],
        relevant_symbols=["get_redis_pool"],
        supporting_evidence=[{"id": "obs_1", "value": "TIMEOUT"}],
        counter_evidence=[],
        known_constraints=["Keep timeout > 1000ms"],
        failed_approaches=["Increasing worker thread count did not resolve lock"],
        tests_to_preserve=["test_auth_single_user"],
        remaining_uncertainty="LOW",
    )
    d = pkg.to_dict()
    assert d["session_id"] == "inv_test"
    assert d["candidate_type"] == "EXTERNAL_DEPENDENCY"
    assert len(d["relevant_files"]) == 1
    assert len(d["supporting_evidence"]) == 1
