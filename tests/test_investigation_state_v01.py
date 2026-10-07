from pathlib import Path

from fastapi import FastAPI

from src.acre.api.developer_platform_routes import router
from src.acre.developer_platform.investigation import (
    InvestigationState,
    InvestigationStore,
    derive_comparison,
    new_evidence,
    normalize_value,
)
from src.acre.developer_platform.runtime import DeveloperPlatformRuntime


def _state():
    return InvestigationState.create(
        "Which of Mercury, Venus, Earth and Mars has the longest sidereal rotation period?",
        ["Mercury", "Venus", "Earth", "Mars"],
        "sidereal_rotation_period",
        "MAX",
    )


def _evidence(subject, value, unit="days", url=None, predicate="sidereal_rotation_period"):
    return new_evidence(subject, predicate, value, unit, {
        "source_type":"CONTROLLED_FIXTURE", "url":url or f"fixture://{subject.lower()}",
        "page_title":subject, "observation_id":f"obs_{subject.lower()}", "retrieved_at":"2026-10-07T00:00:00Z"
    }, "fixture-model", f"Rotation period {value} {unit}")


def test_frontier_transitions_from_zero_to_complete():
    state = _state()
    assert state.coverage() == {"satisfied":0,"total":4}
    for index, subject in enumerate(state.entities, 1):
        result = state.add_evidence(_evidence(subject, index))
        assert result["delta"] == 1
        assert state.coverage()["satisfied"] == index
    assert state.frontier()["complete"] is True


def test_duplicate_and_normalized_equivalent_evidence_do_not_inflate_coverage():
    state = _state(); state.add_evidence(_evidence("Earth", 1, "days", "fixture://earth"))
    duplicate = state.add_evidence(_evidence("Earth", 24, "hours", "fixture://earth"))
    assert duplicate["reason"] == "DUPLICATE_EVIDENCE"
    assert state.coverage()["satisfied"] == 1 and len(state.evidence) == 1


def test_wrong_predicate_does_not_satisfy_requirement():
    state = _state(); result = state.add_evidence(_evidence("Mars", 687, predicate="orbital_period"))
    assert result["added"] is False and state.coverage()["satisfied"] == 0


def test_conflicting_evidence_marks_requirement_and_frontier():
    state = _state(); state.add_evidence(_evidence("Venus", 243, url="fixture://a"))
    result = state.add_evidence(_evidence("Venus", 240, url="fixture://b"))
    assert result["conflict"] is True
    assert state.requirement("Venus", "sidereal_rotation_period").status == "CONFLICT"
    assert state.frontier()["complete"] is False


def test_time_normalization_is_deterministic_and_uses_duration_magnitude():
    assert normalize_value(24, "hours", "rotation_period") == {"value":86400.0,"unit":"seconds"}
    assert normalize_value(-1, "days", "rotation_period") == {"value":86400.0,"unit":"seconds"}


def test_comparison_decomposition_is_generic():
    result = derive_comparison("Which of Alpha, Beta and Gamma has the earliest launch year? Return sources.")
    assert result == {"entities":["Alpha","Beta","Gamma"],"predicate":"launch_year","attribute":"launch year","aggregation":"MIN"}


def test_loop_signature_detects_repeat_and_frontier_replan_target_stays_missing():
    state = _state(); state.add_evidence(_evidence("Mercury", 58.6)); state.add_evidence(_evidence("Venus", 243))
    first = state.register_transition("Venus", "Mercury")
    second = state.register_transition("Venus", "Mercury")
    state.reject_satisfied("Mercury")
    assert first["loop"] is False and second["loop"] is True
    assert state.frontier()["recommended_next_requirement"] == "Earth.sidereal_rotation_period"
    assert state.loop_state["revisits_prevented"] == 1


def test_semantic_source_revisit_is_deduplicated_across_urls():
    state = _state()
    state.visit_source("https://example/a", "Mercury", "ENTITY_ARTICLE", ["ev_1"], 1)
    state.visit_source("https://example/redirect", "Mercury", "ENTITY_ARTICLE", [], 0)
    assert len(state.visited_sources) == 1
    assert state.visited_sources[0].visit_count == 2


def test_persistence_reload_reconstructs_frontier_and_source_history(tmp_path: Path):
    store = InvestigationStore(tmp_path); state = _state()
    state.add_evidence(_evidence("Mercury", 58.6)); state.add_evidence(_evidence("Venus", 243))
    state.visit_source("fixture://mercury", "Mercury", "ENTITY_ARTICLE", [state.evidence[0].evidence_id], 1)
    store.save("run_restart", state); restored = store.load("run_restart")
    assert restored.coverage() == {"satisfied":2,"total":4}
    assert restored.frontier()["recommended_next_requirement"] == "Earth.sidereal_rotation_period"
    assert restored.visited_sources[0].entity == "Mercury"


def test_runtime_resume_loads_existing_two_of_four_frontier(tmp_path: Path, monkeypatch):
    state = _state(); state.add_evidence(_evidence("Mercury", 58.6)); state.add_evidence(_evidence("Venus", 243))
    runtime = DeveloperPlatformRuntime(); runtime.investigation_store = InvestigationStore(tmp_path)
    runtime.investigation_store.save("run_resume", state); captured = {}
    def fake_continue(run, specification, existing_state):
        captured["coverage"] = existing_state.coverage(); captured["next"] = existing_state.frontier()["recommended_next_requirement"]
    monkeypatch.setattr(runtime, "_run_browser_investigation", fake_continue)
    run = runtime.resume_investigation_run("run_resume", state.goal, "MANAGED",
        ["browser.read_page","browser.click","browser.navigate"], {"start_url":"https://en.wikipedia.org/wiki/Solar_System"})
    assert run.run_id == "run_resume"
    assert captured == {"coverage":{"satisfied":2,"total":4},"next":"Earth.sidereal_rotation_period"}


def test_incomplete_evidence_cannot_be_complete_or_select_a_winner():
    state = _state(); state.add_evidence(_evidence("Mercury", 58.6)); state.add_evidence(_evidence("Venus", 243))
    assert state.completion_state["complete"] is False
    assert state.frontier()["missing"] == ["Earth.sidereal_rotation_period", "Mars.sidereal_rotation_period"]


def test_public_api_contains_investigation_surfaces():
    app = FastAPI(); app.include_router(router); paths = app.openapi()["paths"]
    for path in ("/v1/runs/{run_id}/state", "/v1/runs/{run_id}/evidence", "/v1/runs/{run_id}/frontier", "/v1/runs/{run_id}/resume"):
        assert path in paths
