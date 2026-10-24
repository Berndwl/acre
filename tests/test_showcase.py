"""The public product demo performs isolated, source-bound, verified local work."""
from copy import deepcopy
import json
from uuid import uuid4

import pytest

from src.acre.developer_platform.runtime import DeveloperPlatformRuntime
from src.acre.reference_app.showcase import ShowcaseStore, Start, Action, SOURCE
from src.acre.reference_app.edge.review_store import ReviewConflict


@pytest.fixture
def store(tmp_path):
    return ShowcaseStore(tmp_path / 'showcase.sqlite', DeveloperPlatformRuntime())


def step(store, doc, type, **kwargs):
    return store.apply(doc['id'], Action(action_id=uuid4(), expected_revision=doc['revision'], type=type, **kwargs))


def ready(store):
    doc = store.start(Start(action_id=uuid4()))
    doc = step(store, doc, 'analyze')
    price = next(f for f in doc['review']['fields'] if f['id'] == 'price')
    candidate = next(c for c in price['candidates'] if c['normalized']['basis'] == 'per stuk')
    return step(store, doc, 'select', candidate_id=candidate['id'])


@pytest.mark.parametrize('mode,repair', [('normal', False), ('false_success', True)])
def test_end_to_end_uses_real_review_native_execution_readback_and_one_write(store, mode, repair):
    doc = ready(store)
    assert doc['review']['acre']['status'] == 'VERIFIED_SUCCESS'
    assert doc['review']['patterns']
    for field in doc['review']['fields']:
        for candidate in field['candidates']:
            for evidence in candidate['evidence']:
                assert doc['source'][evidence['start']:evidence['end']] == evidence['quote']
    request = Action(action_id=uuid4(), expected_revision=doc['revision'], type='apply', mode=mode)
    result = store.apply(doc['id'], request)
    assert result['status'] == 'completed' and result['run']['verified']
    assert result['run']['repaired'] is repair
    assert result['run']['after']['price_cents'] == 4900 and result['run']['after']['version'] == 2
    assert result['write_count'] == 1
    types = [event['type'] for event in result['run']['events']]
    assert 'VERIFICATION_STARTED' in types and 'EFFECT_VERIFIED' in types
    if repair:
        assert types.index('VERIFICATION_FAILED') < types.index('REPAIR_EXECUTED')
    assert store.apply(doc['id'], request) == result
    assert store.get(doc['id'])['write_count'] == 1
    restored = ShowcaseStore(store.path, DeveloperPlatformRuntime()).get(doc['id'])
    assert restored['run'] == result['run'] and restored['catalog'] == result['catalog']


def test_box_price_is_not_written_and_user_can_correct_the_choice(store):
    doc = store.start(Start(action_id=uuid4()))
    doc = step(store, doc, 'analyze')
    prices = next(f for f in doc['review']['fields'] if f['id'] == 'price')['candidates']
    doc = step(store, doc, 'select', candidate_id=next(c['id'] for c in prices if 'doos' in c['normalized']['basis']))
    with pytest.raises(ValueError, match='prijs per stuk'):
        step(store, doc, 'apply')
    assert store.get(doc['id'])['write_count'] == 0
    doc = step(store, store.get(doc['id']), 'select', candidate_id=next(c['id'] for c in prices if c['normalized']['basis'] == 'per stuk'))
    assert step(store, doc, 'apply')['run']['verified']


def test_new_demo_and_duplicate_start_are_isolated(store):
    request = Start(action_id=uuid4())
    first = store.start(request)
    assert store.start(request)['id'] == first['id']
    changed = step(store, ready(store), 'apply')
    assert store.get(first['id'])['catalog'] != changed['catalog']
    assert store.get(first['id'])['write_count'] == 0


def test_missing_review_wrong_sku_and_stale_revision_cannot_mutate_catalog(store):
    doc = store.start(Start(action_id=uuid4()))
    with pytest.raises(ValueError, match='bevestig'):
        step(store, doc, 'apply')
    doc = step(store, doc, 'analyze', source=SOURCE.replace('ARC-204', 'OTHER-10'))
    price = next(f for f in doc['review']['fields'] if f['id'] == 'price')
    doc = step(store, doc, 'select', candidate_id=price['candidates'][0]['id'])
    with pytest.raises(ValueError, match='ARC-204'):
        step(store, doc, 'apply')
    with pytest.raises(ReviewConflict):
        store.apply(doc['id'], Action(action_id=uuid4(), expected_revision=0, type='chat', text='Toon catalogus'))
    assert store.get(doc['id'])['write_count'] == 0


def test_task_chat_routes_to_real_views_and_never_commits_on_plain_text(store):
    doc = store.start(Start(action_id=uuid4()))
    doc = step(store, doc, 'chat', text='Controleer de leveranciersupdate')
    assert doc['review'] and doc['view'] == 'review'
    doc = step(store, doc, 'chat', text='Werk de prijs bij')
    assert doc['write_count'] == 0 and 'bevestig' in doc['messages'][-1]['text']
    doc = step(store, doc, 'chat', text='Toon de catalogus')
    assert doc['view'] == 'catalog'
    doc = step(store, doc, 'chat', text='Wat is er gewijzigd?')
    assert doc['view'] == 'replay' and doc['write_count'] == 0


def test_http_replay_export_assets_and_schema_boundary(store, monkeypatch):
    from fastapi.testclient import TestClient
    from src.acre.developer_platform.app import create_app
    from src.acre.reference_app import showcase
    monkeypatch.setattr(showcase, 'service', lambda: store)
    doc = step(store, ready(store), 'apply', mode='false_success')
    before = deepcopy(store.get(doc['id']))
    with TestClient(create_app()) as client:
        assert client.get('/showcase').status_code == 200
        created = client.post('/api/showcase/sessions', json={'action_id': str(uuid4())})
        assert created.status_code == 200
        initial = created.json()
        analyzed = client.post(f"/api/showcase/sessions/{initial['id']}/actions", json={
            'action_id': str(uuid4()), 'expected_revision': initial['revision'], 'type': 'analyze'})
        assert analyzed.status_code == 200 and analyzed.json()['review']
        assert client.get('/api/showcase/assets/not-allowed.js').status_code == 404
        replay = client.get(f"/api/showcase/sessions/{doc['id']}/replay").json()
        assert replay['read_only'] and replay['executions_triggered'] == 0
        assert replay['run']['repaired'] and replay['stages']
        response = client.get(f"/api/showcase/sessions/{doc['id']}/export")
        assert response.status_code == 200 and 'attachment' in response.headers['content-disposition']
        assert response.json()['write_count'] == 1
        assert not any('showcase' in path for path in client.get('/openapi.json').json()['paths'])
    assert store.get(doc['id']) == before


def test_same_action_id_cannot_be_reused_with_different_payload(store):
    doc = store.start(Start(action_id=uuid4()))
    request = Action(action_id=uuid4(), expected_revision=0, type='chat', text='Toon de catalogus')
    store.apply(doc['id'], request)
    request.text = 'andere tekst'
    with pytest.raises(ReviewConflict, match='actie-ID'):
        store.apply(doc['id'], request)


def test_unknown_outcome_blocks_reexecution_and_preserves_real_catalog(store, monkeypatch):
    doc = ready(store)
    create_run = store.runtime.create_run
    def interrupted(*args, **kwargs):
        create_run(*args, **kwargs)
        raise RuntimeError('Connection lost after execution')
    monkeypatch.setattr(store.runtime, 'create_run', interrupted)
    with pytest.raises(RuntimeError):
        step(store, doc, 'apply')
    latest = store.get(doc['id'])
    assert latest['status'] == 'interrupted' and latest['write_count'] == 1
    with pytest.raises(ValueError, match='bevestig'):
        step(store, latest, 'apply')
    assert store.get(doc['id'])['write_count'] == 1


def test_editable_source_drives_real_price_instead_of_a_hardcoded_demo_value(store):
    doc = store.start(Start(action_id=uuid4()))
    doc = step(store, doc, 'analyze', source=SOURCE.replace('49,00', '47,25'))
    prices = next(f for f in doc['review']['fields'] if f['id'] == 'price')['candidates']
    chosen = next(c for c in prices if c['normalized']['basis'] == 'per stuk')
    assert chosen['normalized']['amount'] == '47.25'
    doc = step(store, doc, 'select', candidate_id=chosen['id'])
    result = step(store, doc, 'apply')
    assert result['run']['verified'] and result['run']['after']['price_cents'] == 4725


@pytest.mark.parametrize('count', [0, 1])
def test_extraction_explanation_and_pattern_follow_actual_source_candidates(store, count):
    doc = store.start(Start(action_id=uuid4()))
    source = '\n'.join(line for line in SOURCE.splitlines() if not line.startswith('Prijs per doos') and (count == 1 or not line.startswith('Prijs per stuk')))
    doc = step(store, doc, 'analyze', source=source)
    price = next(f for f in doc['review']['fields'] if f['id'] == 'price')
    assert len(price['candidates']) == count
    assert ('één prijskandidaat' if count else 'geen prijskandidaat') in doc['messages'][-1]['text']
    assert any(p['component'] == 'ClarifyChoice' for p in doc['review']['patterns']) is (count == 0)
    assert doc['write_count'] == 0
