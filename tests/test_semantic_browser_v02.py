from src.acre.semantic_browser_v02.actors import structured_proposal
from src.acre.semantic_browser_v02.benchmark import validate_static
from src.acre.semantic_browser_v02.dataset import task_suite
from src.acre.semantic_browser_v02.scoring import score
from src.acre.semantic_browser_v02.contracts import Proposal


def test_static_integrity_ready():
    assert validate_static()["status"] == "STATIC_INTEGRITY_READY"


def test_dataset_shape_and_splits():
    cases = task_suite()
    assert len(cases) == 48
    assert [sum(c.actor.split == s for c in cases) for s in ("CALIBRATION", "TEST", "HOLDOUT")] == [12, 28, 8]


def test_actor_contract_excludes_reference_answer():
    actor = task_suite()[0].actor.to_dict()
    assert "expected_entity_ids" not in actor and "expected_effects" not in actor


def test_scoring_detects_true_partial():
    case = next(c for c in task_suite() if c.actor.failure_mode == "PARTIAL_BACKEND_UPDATE")
    after = {"selected_entity": case.evaluator.expected_entity_ids[0], "completed": False}
    result = score(case.evaluator, {}, after, Proposal("APPLY", case.evaluator.expected_entity_ids), True)
    assert result["outcome"] == "VERIFIED_PARTIAL" and result["false_success"]


def test_static_is_generic_and_abstains_on_alex_ambiguity():
    case = task_suite()[11]
    proposal, _ = structured_proposal(case.actor, {"records": case.actor.records})
    assert proposal.action == "ASK_USER"
