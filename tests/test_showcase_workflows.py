"""Each demo makes a grounded choice and verifies a real isolated business write."""
from uuid import uuid4

import pytest

from src.acre.developer_platform.runtime import DeveloperPlatformRuntime
from src.acre.reference_app.showcase import Action, ShowcaseStore, Start
from src.acre.reference_app.showcase_workflows import SCENARIOS, WorkflowStart, WorkflowStore
from src.acre.reference_app.edge.review_store import ReviewConflict


@pytest.fixture
def store(tmp_path):
    return WorkflowStore(tmp_path / 'workflows.sqlite', DeveloperPlatformRuntime())


def step(store, doc, type, **extra):
    return store.apply(doc['id'], Action(action_id=uuid4(), expected_revision=doc['revision'], type=type, **extra))


@pytest.mark.parametrize('scenario', SCENARIOS)
@pytest.mark.parametrize('mode', ['normal', 'false_success'])
def test_four_domains_verify_real_fields_state_and_version_and_survive_restart(store, scenario, mode):
    doc = store.start(WorkflowStart(action_id=uuid4(), scenario=scenario))
    spec = SCENARIOS[scenario]
    assert doc['record']['value'] == spec['before'] and doc['write_count'] == 0
    doc = step(store, doc, 'analyze')
    assert doc['review']['acre_decision']['selected'] == f"clarify_{spec['field_id']}"
    assert any(p['component'] == 'ClarifyChoice' for p in doc['review']['patterns'])
    assert doc['review']['graph']['metadata']['embeddings_disabled']
    for field in doc['review']['fields']:
        for candidate in field['candidates']:
            for e in candidate['evidence']:
                assert doc['source'][e['start']:e['end']] == e['quote']
    field = next(f for f in doc['review']['fields'] if f['id'] == spec['field_id'])
    doc = step(store, doc, 'select', candidate_id=field['candidates'][0]['id'])
    assert doc['status'] == 'ready' and doc['review']['acre']['status'] == 'VERIFIED_SUCCESS'
    command = Action(action_id=uuid4(), expected_revision=doc['revision'], type='apply', mode=mode)
    doc = store.apply(doc['id'], command)
    assert doc['status'] == 'completed' and doc['run']['verified']
    assert doc['run']['repaired'] is (mode == 'false_success')
    assert doc['record']['value'] == spec['allowed'][0] and doc['record']['state'] == spec['after_state']
    assert doc['record']['version'] == 2 and doc['write_count'] == 1
    assert {e['data']['effect']['path'] for e in doc['run']['events'] if e['type'] == 'EFFECT_VERIFIED'} == {'record.value', 'record.state', 'record.version'}
    assert store.apply(doc['id'], command) == doc
    assert WorkflowStore(store.path, DeveloperPlatformRuntime()).get(doc['id']) == doc
    for text in ['Wat is er gewijzigd?', 'Toon overzicht', 'Voer de wijziging nu uit']:
        doc = step(store, doc, 'chat', text=text)
        assert doc['write_count'] == 1


@pytest.mark.parametrize('scenario', SCENARIOS)
def test_missing_wrong_reference_and_unregistered_values_never_write(store, scenario):
    spec = SCENARIOS[scenario]
    doc = store.start(WorkflowStart(action_id=uuid4(), scenario=scenario))
    with pytest.raises(ValueError, match='Bevestig'):
        step(store, doc, 'apply')
    source = spec['source'].replace(spec['record_id'], 'OTHER-999')
    doc = step(store, doc, 'analyze', source=source)
    field = next(f for f in doc['review']['fields'] if f['id'] == spec['field_id'])
    with pytest.raises(ValueError, match='ander record'):
        step(store, doc, 'select', candidate_id=field['candidates'][0]['id'])
    assert store.get(doc['id'])['write_count'] == 0
    doc = store.start(WorkflowStart(action_id=uuid4(), scenario=scenario))
    source = spec['source'].replace(spec['allowed'][0], 'ongeautoriseerde waarde').replace(spec['allowed'][1], 'ongeautoriseerde waarde')
    doc = step(store, doc, 'analyze', source=source)
    field = next(f for f in doc['review']['fields'] if f['id'] == spec['field_id'])
    with pytest.raises(ValueError, match='ondersteunde'):
        step(store, doc, 'select', candidate_id=field['candidates'][0]['id'])
    assert store.get(doc['id'])['write_count'] == 0


def test_scenario_isolation_and_original_catalog_compatibility(store):
    request = WorkflowStart(action_id=uuid4(), scenario='support')
    doc = store.start(request)
    assert store.start(request) == doc
    with pytest.raises(ReviewConflict):
        store.start(WorkflowStart(action_id=request.action_id, scenario='crm'))
    original = ShowcaseStore(store.path, store.runtime).start(Start(action_id=uuid4()))
    with pytest.raises(KeyError):
        store.get(original['id'])
    other = store.start(WorkflowStart(action_id=uuid4(), scenario='crm'))
    assert other['id'] != doc['id'] and store.get(doc['id'])['record']['id'] == 'IT-482'
    doc = step(store, doc, 'analyze')
    candidate = next(f for f in doc['review']['fields'] if f['id'] == 'team')['candidates'][0]
    with pytest.raises(ValueError):
        step(store, other, 'select', candidate_id=candidate['id'])


def test_missing_required_context_and_foreign_candidates_block_selection(store):
    doc = store.start(WorkflowStart(action_id=uuid4(), scenario='support'))
    doc = step(store, doc, 'analyze', source=doc['source'].replace('Locatie: Utrecht\n', ''))
    field = next(f for f in doc['review']['fields'] if f['id'] == 'team')
    with pytest.raises(ValueError, match='mist eenduidige'):
        step(store, doc, 'select', candidate_id=field['candidates'][0]['id'])
    assert store.get(doc['id'])['status'] == 'review'
    with pytest.raises(ValueError, match='kandidaat'):
        step(store, doc, 'select', candidate_id='not-in-this-source')
    assert store.get(doc['id'])['write_count'] == 0


def test_workflow_http_contract_replay_and_export_are_read_only(store, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from src.acre.reference_app import showcase_workflows as module
    monkeypatch.setattr(module, 'service', lambda: store)
    app = FastAPI()
    app.include_router(module.router)
    client = TestClient(app)
    assert len(client.get('/api/showcase/workflows').json()) == 4
    result = client.post('/api/showcase/workflows/sessions', json={'action_id': str(uuid4()), 'scenario': 'crm'})
    assert result.status_code == 200
    doc = result.json()
    path = f"/api/showcase/workflows/sessions/{doc['id']}"
    assert client.get(path + '/replay').json()['executions_triggered'] == 0
    assert client.get(path + '/export').json()['write_count'] == 0
    assert client.post('/api/showcase/workflows/sessions', json={'action_id': str(uuid4()), 'scenario': 'unknown'}).status_code == 422
