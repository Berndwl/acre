"""Contract and evaluation smoke tests for ACRE Systems Lab."""

from src.acre.systems_lab.lab import SYSTEMS_LAB


def test_systems_catalog_has_five_playgrounds():
    assert {item["slug"] for item in SYSTEMS_LAB.catalog()} == {
        "causal-science", "race-learning", "lifeops", "robot-skills", "model-arbitration"
    }


def test_each_playground_has_shared_session_contract():
    for item in SYSTEMS_LAB.catalog():
        session = SYSTEMS_LAB.create(item["slug"], 7)
        state = session.state()
        assert state["session_id"] == session.session_id
        assert state["available_actions"]
        result = session.step()
        assert result["state"]["session_id"] == session.session_id


def test_first_three_evaluations_compare_conditions():
    assert len(SYSTEMS_LAB.evaluate("causal-science", [1, 7])["conditions"]) == 4
    assert len(SYSTEMS_LAB.evaluate("race-learning", [1, 7])["conditions"]) == 4
    assert len(SYSTEMS_LAB.evaluate("model-arbitration", [1, 7])["conditions"]) == 5


def test_learning_api_contract_is_provider_neutral():
    session = SYSTEMS_LAB.create_learning("race-policy-v3", {"metric": "lap_time", "target": 82.0})
    session.observe({"observations": [{"context": {"track_section": "hairpin_3"}, "result": {"crash": True}}], "available_experiments": [{"id": "exp_2", "track_section": "hairpin_3", "entry_speed": 120}]})
    response = session.next_experiment()
    assert response["next_experiment"]["id"] == "exp_2"
    assert response["hypotheses"][0]["provenance"] == "ACRE_BELIEVED"
