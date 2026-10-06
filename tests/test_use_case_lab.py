"""Contract-level tests for the interactive Use-Case Lab."""

from src.acre.use_cases.session import UseCaseLabSession
from src.acre.use_cases.simulators import SIMULATOR_REGISTRY, simulator_catalog


def test_catalog_contains_ten_domains():
    assert len(simulator_catalog()) == 10
    assert len(SIMULATOR_REGISTRY) == 10


def test_each_domain_has_generic_loop():
    for slug in SIMULATOR_REGISTRY:
        session = UseCaseLabSession(slug, seed=7, preset="easy")
        state = session.state()
        assert state["use_case"] == slug
        assert state["world"]["available_actions"]
        step = session.step()
        assert step["decision"]["session_id"] == session.session_id
        assert step["result"]["status"] in {"completed", "failed", "partial"}


def test_ground_truth_is_not_in_observable_state():
    session = UseCaseLabSession("incident-response", seed=7)
    assert "hidden" not in session.observe()
    assert "hidden" in session.state(include_ground_truth=True)["ground_truth"]


def test_execution_does_not_equal_goal_completion():
    session = UseCaseLabSession("procurement", seed=7)
    session.execute("CHECK_INVENTORY")
    assert session.simulator.is_goal_satisfied() is False
