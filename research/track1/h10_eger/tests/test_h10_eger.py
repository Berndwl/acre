"""Unit tests for H10 Active Clarification (EGER)."""

import pytest

from research.track1.h10_eger.contracts import (
    CandidateConfiguration,
    ClarificationTask,
    FieldDefinition,
    ResolutionStatus,
    SchemaDefinition,
)
from research.track1.h10_eger.dataset_generator import (
    generate_task_dataset,
    get_domain_catalog,
    split_dataset,
)
from research.track1.h10_eger.graph_engine import ConstraintGraph
from research.track1.h10_eger.oracle import (
    AdversarialInconsistentUserOracle,
    NoisyUserOracle,
    UserOracle,
)
from research.track1.h10_eger.selectors import (
    AblationNoConstraintsSelector,
    AblationNoDependenciesSelector,
    CostAwareEGERSelector,
    EGERCalibratedSelector,
    EGERSelector,
    FixedOrderSelector,
    MostUncertainSelector,
    SymbolicCoverageSelector,
)
from research.track1.h10_eger.simulator import ClarificationSimulator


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
        unnormalized_weight=0.6,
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
        unnormalized_weight=0.4,
    )
    return ClarificationTask(
        id="sample_01",
        domain="Document_Ingestion",
        description="Sample test task",
        true_configuration=c1,
        candidate_configurations=[c1, c2],
        fields=fields,
        schemas=schemas,
    )


def test_constraint_graph_initial_state(sample_task):
    graph = ConstraintGraph(sample_task)
    assert len(graph.get_remaining_candidates()) == 2
    assert graph.get_plausible_schemas() == {"invoice_schema", "receipt_schema"}
    unresolved = graph.get_unresolved_fields()
    assert "doc_type" in unresolved
    assert not graph.is_resolved()


def test_constraint_graph_resolution_step(sample_task):
    graph = ConstraintGraph(sample_task)
    # Observing doc_type = invoice should prune receipt_schema
    graph.apply_observation("doc_type", "invoice")
    assert len(graph.get_remaining_candidates()) == 1
    assert graph.get_plausible_schemas() == {"invoice_schema"}
    assert graph.is_resolved()


def test_symbolic_coverage_selector(sample_task):
    graph = ConstraintGraph(sample_task)
    selector = SymbolicCoverageSelector()
    q = selector.select_question(graph, graph.get_unresolved_fields())
    assert q is not None
    assert q.field_id == "doc_type"  # doc_type splits 2 candidates into 1 and 1 (50/50)


def test_eger_selector_mutual_info(sample_task):
    graph = ConstraintGraph(sample_task)
    selector = EGERSelector(use_calibrated=False)
    q = selector.select_question(graph, graph.get_unresolved_fields())
    assert q is not None
    assert q.field_id == "doc_type"
    mi = selector.compute_mutual_information(graph, "doc_type")
    assert mi > 0.0  # Should be approx 1 bit for 50/50 split


def test_cost_aware_selector():
    fields, schemas = get_domain_catalog()
    # Create two fields with same candidate split but different costs
    c1 = CandidateConfiguration(
        id="c1",
        schema_id="invoice_schema",
        field_values={"vendor": "Acme_BV", "iban": "NL91ABNA0417164300"},
        unnormalized_weight=0.5,
    )
    c2 = CandidateConfiguration(
        id="c2",
        schema_id="invoice_schema",
        field_values={"vendor": "GlobalTech_US", "iban": "DE89370400440532013000"},
        unnormalized_weight=0.5,
    )
    task = ClarificationTask(
        id="cost_test",
        domain="Document_Ingestion",
        description="Cost comparison task",
        true_configuration=c1,
        candidate_configurations=[c1, c2],
        fields=fields,
        schemas=schemas,
    )
    graph = ConstraintGraph(task)
    # vendor has cost 1.0, iban has cost 2.2
    selector = CostAwareEGERSelector()
    q = selector.select_question(graph, ["vendor", "iban"])
    assert q is not None
    assert q.field_id == "vendor"  # Vendor chosen because cost is lower (1.0 vs 2.2)


def test_simulator_guarantees_zero_premature_execution():
    tasks = generate_task_dataset(n_samples=15, seed=777)
    simulator = ClarificationSimulator(max_turns=5)
    selector = EGERSelector()

    for task in tasks:
        oracle = UserOracle(task)
        res = simulator.run_task(task, selector, oracle)
        assert res.status != ResolutionStatus.PREMATURE_EXECUTION
        if res.status == ResolutionStatus.RESOLVED:
            assert res.is_correct
            assert res.final_selected_config.id == task.true_configuration.id


def test_adversarial_oracle_abstention():
    tasks = generate_task_dataset(n_samples=10, seed=888)
    simulator = ClarificationSimulator(max_turns=5)
    selector = SymbolicCoverageSelector()

    for task in tasks:
        oracle = AdversarialInconsistentUserOracle(task, contradiction_turn=1)
        res = simulator.run_task(task, selector, oracle)
        # Must safely abstain, never claim premature execution or valid resolution
        assert res.status == ResolutionStatus.ABSTAINED_INCONSISTENCY
        assert not res.is_correct
        assert res.final_selected_config is None


def test_dataset_generator_and_splits():
    tasks = generate_task_dataset(n_samples=40, seed=123)
    splits = split_dataset(tasks)
    assert len(splits["train"]) == 20
    assert len(splits["dev"]) == 6
    assert len(splits["calibration"]) == 4
    assert len(splits["test"]) == 10


def test_full_benchmark_smoke():
    from research.track1.h10_eger.benchmark import BenchmarkHarness
    harness = BenchmarkHarness(max_turns=5)
    report = harness.run_full_suite(n_samples=20, seed=99)
    assert "test_comparisons" in report
    assert "FixedOrder_FormLayout" in report["test_comparisons"]
    assert "EGER_Calibrated" in report["test_comparisons"]
    assert "CostAware_VoI" in report["test_comparisons"]
    assert "SymbolicCoverage_GBS" in report["test_comparisons"]


    # In adversarial test, all tasks should abstain with 0% premature execution
    adv_metrics = report["adversarial_ood_comparisons"]["EGER_Calibrated"]
    assert adv_metrics["premature_execution_rate"] == 0.0
    assert adv_metrics["abstained_inconsistency_rate"] > 0.0


def test_redundant_and_irrelevant_question_tracking():
    # If a question is asked about a field not in true schema, it must be flagged as irrelevant
    fields, schemas = get_domain_catalog()
    c_inv = CandidateConfiguration("c1", "invoice_schema", {"doc_type": "invoice", "vendor": "Acme_BV"}, 0.5)
    c_rec = CandidateConfiguration("c2", "receipt_schema", {"doc_type": "receipt", "store_id": "Filiaal_Amsterdam"}, 0.5)
    
    # True is invoice
    task = ClarificationTask("t1", "d", "desc", c_inv, [c_inv, c_rec], fields, schemas)
    simulator = ClarificationSimulator(max_turns=5)
    
    # Custom selector that deliberately asks about store_id (which is only on receipt)
    class DumbSelector(FixedOrderSelector):
        def select_question(self, graph, candidate_fields):
            return self._make_question_action(graph, "store_id")

    res = simulator.run_task(task, DumbSelector(), UserOracle(task))
    assert res.irrelevant_questions >= 1

