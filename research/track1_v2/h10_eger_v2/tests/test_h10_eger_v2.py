"""Unit tests for H10 v2 Active Clarification (EGER v2)."""

import json
from pathlib import Path
import pytest

from research.track1_v2.h10_eger_v2.benchmark import BenchmarkHarnessV2, compute_paired_diff
from research.track1_v2.h10_eger_v2.calibrator import CandidateCalibrator
from research.track1_v2.h10_eger_v2.contracts import (
    CandidateConfiguration,
    ClarificationTask,
    FieldDefinition,
    ResolutionStatus,
    SchemaDefinition,
)
from research.track1_v2.h10_eger_v2.dataset_loader import (
    build_grouped_dataset,
    get_domain_catalog,
    load_real_review_tasks,
)
from research.track1_v2.h10_eger_v2.graph_engine import ConstraintGraph
from research.track1_v2.h10_eger_v2.oracle import (
    AdversarialInconsistentUserOracle,
    NoisyUserOracle,
    RefusalUserOracle,
    UserOracle,
)
from research.track1_v2.h10_eger_v2.question_selectors import (
    CostAwareEGERSelector,
    DependencyAwareOrderSelector,
    EGERSelector,
    FixedOrderSelector,
    MostUncertainSelector,
    SymbolicCoverageSelector,
)

from research.track1_v2.h10_eger_v2.simulator import ClarificationSimulator


@pytest.fixture
def sample_task():
    fields, schemas = get_domain_catalog()
    c1 = CandidateConfiguration(
        id="c1",
        schema_id="invoice_schema",
        field_values={
            "doc_type": "invoice",
            "vendor": "Acme_BV",
            "vendor_vat": "NL123456789B01",
            "tax_regime": "standard_21",
            "iban": "NL91ABNA0417164300",
        },
        probability=0.6,
        weight_origin="learned_calibrated",
    )
    c2 = CandidateConfiguration(
        id="c2",
        schema_id="receipt_schema",
        field_values={
            "doc_type": "receipt",
            "store_id": "Filiaal_Amsterdam",
            "payment_method": "PIN_Maestro",
            "terminal_id": "TERM_01",
        },
        probability=0.4,
        weight_origin="learned_calibrated",
    )
    return ClarificationTask(
        id="sample_01",
        domain="Document_Ingestion",
        session_id="sess_1",
        schema_family="cross_schema",
        template_id="tmpl_1",
        description="Sample test task",
        true_configuration=c1,
        candidate_configurations=[c1, c2],
        fields=fields,
        schemas=schemas,
    )


def test_recalculate_historical_averages():
    """Verifies historical average recalculation: 2.06 vs 2.78 = 25.90% reduction, alpha was 1.92."""
    fixed_form_turns = 2.78
    fixed_alpha_turns = 1.92
    eger_turns = 2.06

    red_vs_form = (fixed_form_turns - eger_turns) / fixed_form_turns * 100.0
    red_vs_alpha = (fixed_alpha_turns - eger_turns) / fixed_alpha_turns * 100.0

    assert round(red_vs_form, 2) == 25.90
    assert round(red_vs_alpha, 2) == -7.29


def test_dependency_aware_selector(sample_task):
    graph = ConstraintGraph(sample_task)
    selector = DependencyAwareOrderSelector()
    unresolved = graph.get_unresolved_fields()
    q = selector.select_question(graph, unresolved)
    assert q is not None
    assert q.field_id == "doc_type"  # Top-down hierarchy asks doc_type first


def test_symbolic_coverage_gbs(sample_task):
    graph = ConstraintGraph(sample_task)
    selector = SymbolicCoverageSelector()
    unresolved = graph.get_unresolved_fields()
    q = selector.select_question(graph, unresolved)
    assert q is not None
    assert q.field_id == "doc_type"


def test_candidate_calibrator_fitting():
    fields, schemas = get_domain_catalog()
    tasks = []
    for i in range(10):
        c1 = CandidateConfiguration("c1", "invoice_schema", {"doc_type": "invoice"}, features={"span_length": 10.0, "exact_token_match": 1.0, "prior_frequency": 0.8, "format_conformity": 1.0})
        c2 = CandidateConfiguration("c2", "receipt_schema", {"doc_type": "receipt"}, features={"span_length": 25.0, "exact_token_match": 0.2, "prior_frequency": 0.2, "format_conformity": 0.5})
        t = ClarificationTask(f"t_{i}", "d", f"s_{i}", "f", "tmpl", "desc", c1, [c1, c2], fields, schemas)
        tasks.append(t)

    calibrator = CandidateCalibrator()
    calibrator.fit(tasks)
    assert calibrator.is_fitted

    test_task = tasks[0]
    calibrator.calibrate_task_candidates(test_task, mode="learned_calibrated")
    assert test_task.candidate_configurations[0].weight_origin == "learned_calibrated"
    assert test_task.candidate_configurations[0].probability > test_task.candidate_configurations[1].probability
    assert abs(sum(c.probability for c in test_task.candidate_configurations) - 1.0) < 1e-6


def test_real_review_sessions_extraction():
    tasks = load_real_review_tasks()
    # At least 10 valid review tasks extracted from sqlite
    assert len(tasks) >= 10
    assert all(t.is_real_review_session for t in tasks)
    assert all(len(t.candidate_configurations) >= 2 for t in tasks)


def test_simulator_adversarial_oracle_abstention(sample_task):
    simulator = ClarificationSimulator(max_turns=5)
    selector = SymbolicCoverageSelector()
    oracle = AdversarialInconsistentUserOracle(sample_task, contradiction_turn=1)
    res = simulator.run_task(sample_task, selector, oracle)
    assert res.status == ResolutionStatus.ABSTAINED_INCONSISTENCY
    assert not res.is_correct
    assert res.final_selected_config is None


def test_simulator_refusal_oracle(sample_task):
    simulator = ClarificationSimulator(max_turns=3)
    selector = SymbolicCoverageSelector()
    oracle = RefusalUserOracle(sample_task)
    res = simulator.run_task(sample_task, selector, oracle)
    assert res.status == ResolutionStatus.BUDGET_EXCEEDED
    assert res.turns == 3
    assert not res.is_correct


def test_raw_counters_match_aggregates():
    """Ensures raw turn and cost lists exactly match aggregated means and no metrics are masked by 0."""
    harness = BenchmarkHarnessV2(max_turns=5)
    splits, adv = build_grouped_dataset(n_synthetic=15, seed=777)
    test_tasks = splits["test"]
    harness.prepare_tasks(test_tasks, mode="uniform")

    selector = SymbolicCoverageSelector()
    results = harness.evaluate_selector_on_tasks(selector, test_tasks, UserOracle)
    metrics = harness.aggregate_metrics(results)

    raw_turns = metrics["raw_turns_list"]
    raw_costs = metrics["raw_cost_list"]

    assert len(raw_turns) == len(test_tasks)
    assert len(raw_costs) == len(test_tasks)
    assert round(sum(raw_turns) / len(raw_turns), 4) == metrics["mean_turns"]
    assert round(sum(raw_costs) / len(raw_costs), 4) == metrics["mean_cost"]
    assert metrics["accuracy_rate"] > 0.0
    assert metrics["premature_execution_rate"] == 0.0


def test_paired_diff_calculation():
    base = [2.0, 3.0, 4.0, 3.0]
    method = [1.0, 2.0, 3.0, 2.0]
    diff = compute_paired_diff(base, method)
    assert diff["mean_diff"] == 1.0
    assert diff["pct_reduction"] == round(1.0 / 3.0 * 100.0, 2)
    assert diff["p_value"] < 0.01
