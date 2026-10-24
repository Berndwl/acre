"""Native dispatch remains functional when the chat model never calls a tool."""
import asyncio
from copy import deepcopy
from uuid import uuid4

import pytest

from src.acre.developer_platform.runtime import DeveloperPlatformRuntime
from acre.reference_app.edge import live_acre
from acre.reference_app.edge.live_benchmarks import check_values
from acre.reference_app.edge.live_trial_store import LiveTrialRequest, LiveTrialStore
from acre.reference_app.edge.live_trials import LiveTrialService
from acre.reference_app.edge.ui_experiments import neutralize


class TextOnlyProvider:
    model = 'fixture-no-tools'

    def __init__(self):
        self.calls = []

    async def stream(self, messages, tools, max_tokens, **kwargs):
        self.calls.append({'messages': deepcopy(messages), 'tools': deepcopy(tools)})
        yield {'kind': 'text', 'text': '{"style":"overview"}' if kwargs.get('response_format') else 'De gecontroleerde gegevens staan in de interface.'}
        yield {'kind': 'finish', 'reason': 'stop'}
        yield {'kind': 'usage', 'usage': {'prompt_tokens': 10, 'completion_tokens': 5}}


def run(svc, prompt, doc=None):
    request = LiveTrialRequest(prompt=prompt, action_id=uuid4(), routes=['acre'],
        **({'trial_id': doc['id'], 'expected_revision': doc['revision']} if doc else {}))
    reserved, repeated = svc.store.begin(request)
    async def collect():
        return [e async for e in svc.stream(reserved, repeated)]
    events = asyncio.run(collect())
    return events[-1]['trial'], events


@pytest.fixture
def svc(tmp_path):
    return LiveTrialService(LiveTrialStore(tmp_path / 'native.sqlite'), TextOnlyProvider(), runtime=DeveloperPlatformRuntime())


def turn(doc):
    return doc['results'][0]['turns'][-1]


def actions(t):
    return [e['data']['capability'] for e in t['acre']['snapshot']['trace'] if e['type'] == 'ACTION_PREPARED']


@pytest.mark.parametrize('profile,subject', [
    ('monthly', 'fietsverhuur per maand'), ('users', 'casual en registered gebruikers per maand'),
    ('seasons', 'fietsverhuur per seizoencode'), ('temperature', 'genormaliseerde temperatuur per maand'),
    ('workdays', 'fietsverhuur per werkdagtype'),
])
def test_native_read_verify_then_ui_before_text_without_model_tools(svc, profile, subject):
    doc, events = run(svc, f'Haal {subject} in 2011 op en toon een dashboard.')
    t = turn(doc)
    assert t['status'] == 'ok', t.get('error')
    assert t['source']['profile'] == profile and t['ui_mode'] == 'dashboard'
    assert actions(t) == [live_acre.READ, live_acre.VERIFY]
    assert t['acre']['snapshot']['semantic_policy'] == 'NO_MODEL'
    assert t['acre']['model_calls'] == 0 and t['model_calls'] == 1
    assert check_values(t) is True
    assert svc.provider.calls[0]['tools'] == []
    kinds = [e['type'] for e in events]
    assert kinds.index('ui.upsert') < kinds.index('model.start') < kinds.index('text.delta')
    saved = svc.store.get(doc['id'])
    assert turn(saved)['acre']['snapshot'] == t['acre']['snapshot']


def test_reuse_reverification_then_year_and_profile_switch(svc):
    doc, _ = run(svc, 'Toon fietsverhuur in 2011 als grafiek.')
    original = turn(doc)['source']['source_id']
    doc, _ = run(svc, 'Nu dezelfde waarden als tabel.', doc)
    assert turn(doc)['status'] == 'ok'
    assert actions(turn(doc)) == [live_acre.VERIFY]
    assert turn(doc)['source']['source_id'] == original
    doc, _ = run(svc, 'Haal nu 2012 op en toon een lijngrafiek.', doc)
    assert actions(turn(doc)) == [live_acre.READ, live_acre.VERIFY]
    assert turn(doc)['source']['year'] == 2012
    doc, _ = run(svc, 'Haal nu de temperatuur op als tabel.', doc)
    assert turn(doc)['source']['profile'] == 'temperature'
    assert turn(doc)['source']['year'] == 2012


@pytest.mark.parametrize('prompt,missing', [
    ('Maak een dashboard van mijn omzet in 2011.', 'source'),
    ('Haal fietsverhuur op als grafiek.', 'year'),
    ('Haal fietsverhuur in 2025 op als tabel.', 'unsupported_year'),
    ('Vergelijk fietsverhuur in 2011 en 2012 als grafiek.', 'year'),
])
def test_missing_information_native_question_without_execution_or_llm(svc, prompt, missing):
    doc, _ = run(svc, prompt)
    t = turn(doc)
    assert t['acre']['status'] == 'WAITING_FOR_USER'
    assert t['acre']['requirements']['missing'] == missing
    assert actions(t) == [] and not t['source']['available']
    assert t['ui_mode'] == 'clarify' and t['model_calls'] == 0
    assert not svc.provider.calls


def test_short_year_answer_completes_missing_requirement(svc):
    doc, _ = run(svc, 'Haal fietsverhuur per maand op en toon een lijngrafiek.')
    doc, _ = run(svc, '2012', doc)
    assert turn(doc)['status'] == 'ok' and turn(doc)['source']['year'] == 2012
    assert turn(doc)['ui_mode'] == 'line'  # The original request survives a short year answer.


def test_failed_verification_never_reaches_renderer_or_chat(svc, monkeypatch):
    def reject(source):
        raise ValueError('Snapshot wijkt af')
    monkeypatch.setattr(live_acre, 'verify_source', reject)
    doc, _ = run(svc, 'Toon fietsverhuur in 2011 als grafiek.')
    t = turn(doc)
    assert t['status'] == 'error' and t['acre']['status'] == 'VERIFIED_FAILURE'
    assert not t['source']['available'] and t['ui'] is None and not svc.provider.calls


def test_tampered_inherited_source_rejected_by_native_verifier():
    source, _, _ = live_acre.acquire('Toon fietsverhuur in 2011 als tabel.', neutralize(), runtime=DeveloperPlatformRuntime())
    source['rows'][0]['cnt'] += 1
    checked, control, _ = live_acre.acquire('Toon dezelfde data als tabel.', source, runtime=DeveloperPlatformRuntime())
    assert not checked['available'] and control['status'] == 'VERIFIED_FAILURE'


def test_categorical_line_rejected_and_unrelated_turn_gets_no_ui(svc):
    doc, _ = run(svc, 'Toon fietsverhuur per seizoencode in 2011 als lijngrafiek.')
    assert turn(doc)['ui_mode'] == 'clarify' and turn(doc)['rejections']
    doc, _ = run(svc, 'Wat is fotosynthese?', doc)
    assert turn(doc)['ui'] is None and turn(doc)['acre']['status'] == 'NO_DATA_REQUIRED'


def test_routes_cannot_change_during_conversation(svc):
    from acre.reference_app.edge.experiment_store import RatingConflict
    doc, _ = run(svc, 'Wat is een tijdreeks?')
    with pytest.raises(RatingConflict, match='routes'):
        svc.store.begin(LiveTrialRequest(prompt='Vervolg', action_id=uuid4(), trial_id=doc['id'], expected_revision=doc['revision']))


@pytest.mark.parametrize('prompt', ['Wat is een fiets?', 'What is bike sharing?', 'Wat is fotosynthese?'])
def test_definitions_do_not_require_data_even_when_domain_matches(svc, prompt):
    doc, _ = run(svc, prompt)
    assert turn(doc)['ui'] is None and turn(doc)['acre']['status'] == 'NO_DATA_REQUIRED'


@pytest.mark.parametrize('prompt', ['Maak een dashboard van mijn hartslag in 2011.',
    'Toon temperatuur en casual gebruikers in 2011 als tabel.', 'Toon fietsverhuur per week in 2011 als grafiek.'])
def test_new_metric_multiple_profiles_and_unsupported_grain_ask(svc, prompt):
    doc, _ = run(svc, 'Toon fietsverhuur in 2011 als tabel.')
    doc, _ = run(svc, prompt, doc)
    assert turn(doc)['ui_mode'] == 'clarify' and actions(turn(doc)) == []


def test_short_answer_can_correct_unsupported_year(svc):
    doc, _ = run(svc, 'Toon fietsverhuur in 2025 als grafiek.')
    doc, _ = run(svc, '2011', doc)
    assert turn(doc)['source']['year'] == 2011 and turn(doc)['ui_mode'] == 'chart'


def test_verified_source_survives_truncated_narrative(svc):
    class Truncated(TextOnlyProvider):
        async def stream(self, *args, **kwargs):
            yield {'kind': 'text', 'text': 'Onvolledige toelichting'}
            yield {'kind': 'finish', 'reason': 'length'}
    svc.provider = Truncated()
    doc, _ = run(svc, 'Toon fietsverhuur in 2011 als grafiek.')
    assert turn(doc)['status'] == 'error' and turn(doc)['data_status'] == 'VERIFIED_SUCCESS'
    svc.provider = TextOnlyProvider()
    doc, _ = run(svc, 'Nu dezelfde data als tabel.', doc)
    assert turn(doc)['status'] == 'ok' and actions(turn(doc)) == [live_acre.VERIFY]


def test_native_http_stream_and_idempotent_retry(svc, monkeypatch):
    import json
    from fastapi.testclient import TestClient
    from src.acre.developer_platform.app import create_app
    from src.acre.reference_app.edge import live_trial_api
    monkeypatch.setattr(live_trial_api, 'service', lambda: svc)
    request = {'prompt': 'Toon fietsverhuur in 2011 als dashboard.', 'routes': ['acre'], 'action_id': str(uuid4())}
    with TestClient(create_app()) as client:
        base = '/api/genui/v2/chat/live-trials'
        assert len(client.get(base + '/catalog').json()['routes']) == 4
        response = client.post(base + '/stream', json=request)
        doc = json.loads(response.text.splitlines()[-1])['trial']
        assert turn(doc)['ui_mode'] == 'dashboard' and turn(doc)['acre']['snapshot']['trace']
        assert client.get(base + '/runs/' + doc['id']).json() == doc
        response = client.post(base + '/stream', json=request)
        assert len(svc.provider.calls) == 1
        assert json.loads(response.text.splitlines()[-1])['trial'] == doc


@pytest.mark.parametrize('style,expected', [('overview', '12 groepen'), ('extrema', '2011-06 (143512)'), ('metrics', '1243103')])
def test_narrative_templates_bind_values_instead_of_generating_them(style, expected):
    from acre.reference_app.edge.live_narrative import render
    from acre.reference_app.edge.live_sources import read_source
    assert expected in render(style, read_source(2011))


def test_fabricated_model_prose_is_not_sent_to_chat(svc):
    class Fabricated(TextOnlyProvider):
        async def stream(self, *args, **kwargs):
            yield {'kind': 'text', 'text': 'De totale verhuur bedroeg 999999999 en de piek was mei.'}
            yield {'kind': 'finish', 'reason': 'stop'}
    svc.provider = Fabricated()
    doc, events = run(svc, 'Toon fietsverhuur in 2011 als dashboard.')
    t = turn(doc)
    assert t['status'] == 'ok' and t['text_provenance'] == 'SOURCE_BOUND_NARRATIVE'
    assert t['narrative_selection']['accepted'] is False
    assert '999999999' in t['model_output'] and '999999999' not in t['text']
    assert all('999999999' not in e.get('text', '') for e in events)
