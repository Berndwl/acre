from pathlib import Path

from src.acre.developer_platform.app import create_app
from src.acre.developer_platform.browser_executor import ManagedBrowserExecutor
from src.acre.developer_platform.investigation import InvestigationState, InvestigationStore, new_evidence
from src.acre.developer_platform.runtime import DeveloperPlatformRuntime


def evidence(subject, value, url):
    return new_evidence(subject, "sidereal_rotation_period", value, "days", {"source_type":"WEB_PAGE","url":url})


def test_four_investigation_operations_are_public_additions():
    paths = create_app(False).openapi()["paths"]
    assert "get" in paths["/v1/runs/{run_id}/state"]
    assert "get" in paths["/v1/runs/{run_id}/evidence"]
    assert "get" in paths["/v1/runs/{run_id}/frontier"]
    assert "post" in paths["/v1/runs/{run_id}/resume"]


def test_resume_restores_partial_evidence_and_is_idempotent(tmp_path, monkeypatch):
    runtime = DeveloperPlatformRuntime(); runtime.investigation_store = InvestigationStore(tmp_path)
    state = InvestigationState.create("Which of Mercury, Venus, Earth and Mars has the longest sidereal rotation period?",
        ["Mercury","Venus","Earth","Mars"], "sidereal_rotation_period", "MAX")
    state.add_evidence(evidence("Mercury",58.646,"https://en.wikipedia.org/wiki/Mercury_(planet)"))
    state.add_evidence(evidence("Venus",243.0226,"https://en.wikipedia.org/wiki/Venus"))
    state.resume_config={"goal":state.goal,"execution_mode":"MANAGED","capabilities":["browser.navigate","browser.read_page"],
        "context":{"start_url":"https://en.wikipedia.org/wiki/Solar_System"},"semantic_policy":"AUTO","policy":{}}
    runtime.investigation_store.save("run_resume_public",state)
    seen={}
    def finish(run,specification,restored):
        seen["coverage"]=restored.coverage();seen["missing"]=restored.frontier()["missing"];run.status="VERIFIED_SUCCESS"
    monkeypatch.setattr(runtime,"_run_browser_investigation",finish)
    first=runtime.resume_investigation_run("run_resume_public",idempotency_key="same")
    second=runtime.resume_investigation_run("run_resume_public",idempotency_key="same")
    assert first is second and seen["coverage"]=={"satisfied":2,"total":4}
    assert seen["missing"]==["Earth.sidereal_rotation_period","Mars.sidereal_rotation_period"]


def test_incomplete_and_conflicting_evidence_never_complete():
    partial=InvestigationState.create("compare",["A","B"],"sidereal_rotation_period","MAX")
    partial.add_evidence(evidence("A",1,"https://example.test/a"))
    assert partial.frontier()["complete"] is False
    conflict=InvestigationState.create("compare",["A"],"sidereal_rotation_period","MAX")
    conflict.add_evidence(evidence("A",1,"https://example.test/a"));conflict.add_evidence(evidence("A",2,"https://example.test/b"))
    assert conflict.frontier()["complete"] is False and conflict.conflicts


def test_page_transition_classification_uses_identity_and_intended_target():
    before={"url":"https://example.test/a","canonical_url":"https://example.test/a","content_hash":"one"}
    reached={"url":"https://example.test/b?ref=x","canonical_url":"https://example.test/b","content_hash":"two"}
    wrong={"url":"https://example.test/c","canonical_url":"https://example.test/c","content_hash":"three"}
    index_alias={"url":"https://example.test/docs/","canonical_url":"https://example.test/docs/index.html","content_hash":"four"}
    assert ManagedBrowserExecutor._transition(before,reached,"https://example.test/b") == "TRANSITION_CONFIRMED"
    assert ManagedBrowserExecutor._transition(before,before,"https://example.test/b") == "NO_TRANSITION"
    assert ManagedBrowserExecutor._transition(before,wrong,"https://example.test/b") == "WRONG_TARGET"
    assert ManagedBrowserExecutor._transition(before,index_alias,"https://example.test/docs/") == "TRANSITION_CONFIRMED"


def test_read_only_candidates_reject_wikipedia_redlinks_and_edit_actions():
    context={"allowed_hosts":["en.wikipedia.org"]}
    assert ManagedBrowserExecutor._read_only_candidate("https://en.wikipedia.org/wiki/Go_(programming_language)",context)
    assert not ManagedBrowserExecutor._read_only_candidate(
        "https://en.wikipedia.org/w/index.php?title=Go_programming_language_release_date&action=edit&redlink=1",context)


def test_short_entity_navigation_query_keeps_type_but_removes_answer_terms():
    query=DeveloperPlatformRuntime._general_navigation_query({
        "subject":"Go","attribute":"first public appearance or release year",
        "predicate":"release_year","query":"Go programming language release date"})
    assert query == "Go programming language"


def test_relevant_fragments_are_bounded_and_predicate_driven():
    observation={"fragments":[
        {"fragment_id":f"fragment_{index}","type":"p","heading_context":"Other","text":"unrelated navigation text"}
        for index in range(30)] + [
        {"fragment_id":"fragment_target","type":"dd","heading_context":"First appearance","text":"The language first appeared in 2015."}
    ]}
    selected=DeveloperPlatformRuntime._relevant_fragments(observation,{"subject":"Rust","predicate":"first_appearance_year","attribute":"first appearance year"})
    assert len(selected) <= 12 and selected[0]["fragment_id"] == "fragment_target"


def test_relevant_fragments_prioritize_the_active_document_anchor():
    observation={"fragments":[
        {"fragment_id":f"noise_{index}","type":"p","text":"General mapping documentation","heading_context":"Built-in Types"}
        for index in range(20)] + [
        {"fragment_id":"anchor_definition","type":"dd","text":"Return the value for key if key is in the dictionary, else default. If default is not given, it defaults to None.",
         "heading_context":"Mapping Types — dict","anchor_target":True,"anchor_id":"dict.get"}
    ]}
    selected=DeveloperPlatformRuntime._relevant_fragments(observation,{
        "subject":"dict.get() method","predicate":"return_value_missing_key","attribute":"return value missing key"})
    assert selected[0]["fragment_id"] == "anchor_definition"


def test_investigation_store_repeated_atomic_save_leaves_no_temp_files(tmp_path):
    store=InvestigationStore(tmp_path); state=InvestigationState.create("compare",["A"],"value","MAX")
    for _ in range(5): store.save("run_atomic",state)
    assert store.load("run_atomic").goal == "compare"
    assert list(tmp_path.glob("*.tmp")) == []
