"""State transitions, graph invariants and real-data truth; no model downloads."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from acre.reference_app.edge.contracts import DataFilter, DataPlan, GenerateRequest, Measure, Region, UISpec
from acre.reference_app.edge.datasets import PlanningError, dataset, execute
from acre.reference_app.edge.engine import EdgeEngine


def run(prompt, previous=None, **kwargs):
    return EdgeEngine().generate(GenerateRequest(prompt=prompt, previous=previous, retrieval="lexical", **kwargs))


def spec(result):
    assert result["diagnostics"]["status"] == "ready", result["message"]
    return UISpec.model_validate(result["spec"])


def test_duplicate_instances_can_be_changed_and_removed_independently():
    initial = spec(run("Toon twee grafieken"))
    assert [b.id for b in initial.blocks] == ["barchart", "barchart-2"]
    updated = spec(run("Wijzig de tweede grafiek: Jan=40, Feb=60", initial))
    assert updated.blocks[0] == initial.blocks[0]
    assert updated.blocks[1].content.items[0].value == 40
    removed = spec(run("Verwijder de eerste grafiek", updated))
    assert removed.blocks == [updated.blocks[1]]


def test_two_edit_clauses_target_their_own_instances():
    initial = spec(run("Toon twee grafieken"))
    updated = spec(run("Wijzig de eerste grafiek: Jan=12; Wijzig de tweede grafiek: Jan=24",initial))
    assert [block.content.items[0].value for block in updated.blocks] == [12,24]


def test_ambiguous_edit_is_atomic_and_asks_which_instance():
    initial = spec(run("Toon twee grafieken"))
    result = run("Wijzig grafiek: Jan=40", initial)
    assert result["diagnostics"]["status"] == "needs_clarification"
    assert result["spec"] == initial.model_dump()
    assert "tweede grafiek" in result["message"]


def test_more_than_eight_requirements_are_not_silently_discarded():
    result = run("; ".join(f'Toon grafiek "Reeks {i}": Jan={i}' for i in range(1, 11)))
    value = spec(result)
    assert len(value.blocks) == 10
    assert result["diagnostics"]["plan"]["requirements"] == 10
    assert len({b.id for b in value.blocks}) == 10
    attached = [bid for region in value.regions for bid in region.block_ids]
    assert set(attached) == {block.id for block in value.blocks}
    assert value.blocks[-1].content.items[0].value == 10


def test_too_many_requirements_return_prior_without_partial_patch():
    initial = spec(run("Maak takenlijst"))
    result = run("; ".join(f"Toon grafiek: Jan={i}" for i in range(33)), initial)
    assert result["spec"] == initial.model_dump()
    assert result["diagnostics"]["status"] == "needs_clarification"


def test_real_dataset_totals_and_monthly_chart_agree():
    value = spec(run("Toon kerncijfers en grafiek van verhuur per maand in 2011", dataset_id="bike-sharing"))
    metric, chart = value.blocks
    assert metric.content.items[0].value == "1243103"
    assert sum(item.value for item in chart.content.items) == 1243103
    assert len(chart.content.items) == 12
    assert all(block.source == "dataset" and block.binding.rows_matched == 365 for block in value.blocks)
    assert metric.binding.dataset_version == dataset()["version"]
    assert value.relations[0].kind == "shares_dataset"


def test_added_data_view_inherits_period_and_edit_keeps_aggregate():
    initial = spec(run("Toon grafiek van gemiddelde verhuur per maand in 2011",dataset_id="bike-sharing"))
    added = spec(run("Voeg tabel van verhuur per maand toe",initial))
    assert added.blocks[-1].binding.rows_matched == 365
    assert added.blocks[-1].binding.plan.measures[0].aggregate == "mean"
    updated = spec(run("Wijzig de grafiek naar per jaar",added))
    assert updated.blocks[0].binding.plan.measures[0].aggregate == "mean"


def test_two_real_series_and_ordinal_edit_preserve_other_query():
    value = spec(run("Toon twee grafieken per maand voor geregistreerde en incidentele gebruikers", dataset_id="bike-sharing"))
    assert [b.binding.plan.measures[0].column for b in value.blocks] == ["registered", "casual"]
    assert len(value.blocks[0].content.items) == 24
    updated = spec(run("Wijzig alleen de tweede grafiek naar per jaar", value))
    assert updated.blocks[0] == value.blocks[0]
    assert updated.blocks[1].id == value.blocks[1].id
    assert updated.blocks[1].binding.plan.measures[0].column == "casual"
    assert len(updated.blocks[1].content.items) == 2


@pytest.mark.parametrize("prompt", ["Toon grafiek van omzet", "Toon grafiek per dag", "Toon grafiek in 2026", "Toon grafiek zonder regen", "Toon grafiek van kilometers", "Toon grafiek van verhuur vorig jaar"])
def test_unsupported_data_requests_never_fabricate_or_truncate(prompt):
    initial = spec(run("Maak takenlijst"))
    result = run(prompt, initial, dataset_id="bike-sharing")
    assert result["diagnostics"]["status"] == "needs_clarification"
    assert result["spec"] == initial.model_dump()


def test_bad_second_data_plan_rolls_back_entire_request():
    value = spec(run("Maak takenlijst"))
    result = run("Voeg grafiek van verhuur toe; tabel van omzet", value, dataset_id="bike-sharing")
    assert result["diagnostics"]["status"] == "needs_clarification"
    assert result["spec"] == value.model_dump()


def test_unrecognised_clause_is_not_dropped():
    result = run("Toon grafiek; qzzzzzz")
    assert result["diagnostics"]["status"] == "needs_clarification"
    assert not result["spec"]["blocks"]


def test_global_ordinal_without_repeating_component_type():
    value = spec(run("Toon grafiek en tabel"))
    result = spec(run("Verwijder het tweede onderdeel", value))
    assert result.blocks == value.blocks[:1]


def test_negated_chart_requests_table_and_preserves_own_titles():
    assert spec(run("Geen grafiek maar een tabel")).blocks[0].content.component == "DataTable"
    value = spec(run('Toon grafiek "Eerste": Jan=1; Toon grafiek "Tweede": Jan=2'))
    assert [block.title for block in value.blocks] == ["Eerste","Tweede"]


def test_month_and_explicit_aggregate_are_executed():
    value = spec(run("Toon kerncijfers van maximale verhuur in januari 2011",dataset_id="bike-sharing"))
    block = value.blocks[0]
    truth = max(row["cnt"] for row in dataset()["rows"] if row["dteday"].startswith("2011-01"))
    assert block.content.items[0].value == str(truth)
    assert block.binding.rows_matched == 31


@pytest.mark.parametrize("mutate", [
    lambda s: s.update(regions=[{"id":"root","children":["root"]}]),
    lambda s: s.update(regions=[{"id":"root","block_ids":["missing"]}]),
    lambda s: s.update(regions=[{"id":"root","block_ids":["barchart","barchart"]}]),
    lambda s: s.update(regions=[{"id":"root"},{"id":"orphan","block_ids":["barchart"]}]),
    lambda s: s.update(relations=[{"source":"barchart","target":"absent","kind":"compares"}]),
])
def test_graph_rejects_cycles_orphans_duplicate_attachments_and_bad_edges(mutate):
    value = spec(run("Toon grafiek")).model_dump()
    mutate(value)
    with pytest.raises(ValidationError):
        UISpec.model_validate(value)


def test_executor_checks_schema_and_does_not_evaluate_query_strings():
    plan = DataPlan(dataset_id="bike-sharing", measures=[Measure(column="cnt")])
    result, binding = execute(plan)
    assert result["rows"][0]["cnt"] == 3292679
    assert binding.rows_matched == 731
    with pytest.raises(PlanningError):
        execute(plan.model_copy(update={"measures":[Measure(column="unknown")]}))
    with pytest.raises(ValidationError):
        DataFilter(column="cnt;DROP TABLE", operator="eq", value=0)
    with pytest.raises(PlanningError):
        execute(plan.model_copy(update={"filters":[DataFilter(column="dteday",operator="gte",value="2011-99-00")]}))


def test_linked_filters_recompute_real_values_and_preserve_tasks(monkeypatch):
    from acre.reference_app.edge import api
    monkeypatch.setattr(api, "ENGINE", EdgeEngine())
    app = FastAPI()
    app.include_router(api.router)
    initial = spec(run("Toon kerncijfers en grafiek per maand", dataset_id="bike-sharing"))
    initial = spec(run("Voeg takenlijst toe", initial))
    initial.blocks[-1].content.items[1].done = True
    with TestClient(app) as client:
        assert client.get("/api/genui/v2/datasets").json()[0]["rows"] == 731
        assert {b["id"] for b in client.get("/api/genui/v2/backends").json()} == {"retrieval","gemma_choice","mediapipe","gliner","gliner_decide"}
        request = {"spec":initial.model_dump(), "block_id":initial.blocks[0].id,"filters":[{"column":"dteday","operator":"gte","value":"2012-01-01"},{"column":"dteday","operator":"lte","value":"2012-12-31"}]}
        response = client.post("/api/genui/v2/rebind", json=request)
        assert response.status_code == 200, response.text
        result = UISpec.model_validate(response.json()["spec"])
        assert result.blocks[0].content.items[0].value == "2049576"
        assert sum(item.value for item in result.blocks[1].content.items) == 2049576
        assert result.blocks[-1] == initial.blocks[-1]
        assert response.json()["updated_ids"] == [b.id for b in initial.blocks[:2]]
        request["filters"] = [{"column":"dteday","operator":"gte","value":"2026-01-01"}]
        assert client.post("/api/genui/v2/rebind",json=request).status_code == 400
