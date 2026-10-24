"""Live routing uses real stream boundaries, server sources and independent history."""
import asyncio
from copy import deepcopy
import json
from uuid import uuid4

import pytest

from acre.reference_app.edge import live_observer, live_trials
from acre.reference_app.edge.chat_policy import execute_tool
from acre.reference_app.edge.experiment_store import RatingConflict
from acre.reference_app.edge.live_observer import observe_rules, tools_for, usable_source
from acre.reference_app.edge.live_trial_store import LiveRating, LiveTrialRequest, LiveTrialStore
from acre.reference_app.edge.live_trials import LiveTrialService
from acre.reference_app.edge.ui_experiments import intent, neutralize


class Provider:
    model = 'fixture-not-real-inference'

    def __init__(self, script):
        self.script, self.calls = script, []

    async def stream(self, messages, tools, max_tokens, **kwargs):
        self.calls.append(deepcopy({'messages': messages, 'tools': tools, **kwargs}))
        for value in self.script[len(self.calls) - 1]:
            yield value


def text(value='Dit zijn de echte maandcijfers.'):
    return [{'kind': 'text', 'text': value}, {'kind': 'finish', 'reason': 'stop'},
            {'kind': 'usage', 'usage': {'prompt_tokens': 10, 'completion_tokens': 5}}, {'kind': 'end'}]


def call(name='get_bike_rentals', arguments=None, finish='tool_calls'):
    return [{'kind': 'tool_delta', 'index': 0, 'id': 'call1', 'function': {'name': name, 'arguments': json.dumps(arguments if arguments is not None else {'year': 2011})}},
            {'kind': 'finish', 'reason': finish}, {'kind': 'usage', 'usage': {'prompt_tokens': 20, 'completion_tokens': 8}}, {'kind': 'end'}]


def script_for_data(output='Dit zijn de echte maandcijfers.'):
    return [call(arguments={'year': 2011, 'view': 'chart'}), text(output), call(), text(output), call(), text(output)]


def service(tmp_path, script):
    return LiveTrialService(LiveTrialStore(tmp_path / 'live.sqlite3'), Provider(script))


def run(svc, prompt='Toon fietsverhuur in 2011 als grafiek.', doc=None):
    request = LiveTrialRequest(routes=['explicit', 'observer', 'adaptive'], prompt=prompt, action_id=uuid4(), **({'trial_id': doc['id'], 'expected_revision': doc['revision']} if doc else {}))
    reserved, repeated = svc.store.begin(request)
    async def collect():
        return [e async for e in svc.stream(reserved, repeated)]
    events = asyncio.run(collect())
    return events[-1]['trial'], events


def turn(doc, route, index=-1):
    return next(r for r in doc['results'] if r['variant'] == route)['turns'][index]


def test_actual_tool_choice_vs_neutral_stream_projection(tmp_path):
    script = script_for_data()
    script[0] = call(arguments={'year': 2011, 'view': 'table'})
    svc = service(tmp_path, script)
    doc, events = run(svc)
    assert turn(doc, 'explicit')['ui_mode'] == 'table'
    assert turn(doc, 'observer')['ui_mode'] == turn(doc, 'adaptive')['ui_mode'] == 'chart'
    assert all(turn(doc, route)['model_calls'] == 2 for route in ('explicit', 'observer', 'adaptive'))
    assert len({turn(doc, route)['source']['source_id'] for route in ('explicit', 'observer', 'adaptive')}) == 1
    for route in ('explicit', 'observer', 'adaptive'):
        t = turn(doc, route)
        assert [e['model_calls'] for e in t['events'] if e['type'] == 'model.start'] == [1, 2]
        assert next(e for e in t['events'] if e['type'] == 'ui.upsert')['source']['source_id'] == t['source']['source_id']
    for route in ('observer', 'adaptive'):
        t = turn(doc, route)
        source_event = next(e for e in t['events'] if e['type'] == 'tool.result')
        assert not {'view', 'mode', 'block', 'component'} & source_event['result'].keys()
        assert t['events'].index(source_event) < next(i for i, e in enumerate(t['events']) if e['type'] == 'ui.upsert') < next(i for i, e in enumerate(t['events']) if e['type'] == 'text.delta')
        assert 'view' not in svc.provider.calls[2]['tools'][0]['function']['parameters']['properties']
        assert t['validation']['eligibility_only_not_a_learned_policy']
        assert t['token_usage_available'] and t['tokens'] == {'prompt_tokens': 30, 'completion_tokens': 13}


def test_output_fragment_actually_decides_presentation(tmp_path):
    output = 'Hier is een tabel met de maandwaarden, zodat je elke maand precies kunt controleren.'
    svc = service(tmp_path, script_for_data(output))
    doc, _ = run(svc, 'Laat me de fietsverhuur van 2011 bekijken.')
    for route in ('observer', 'adaptive'):
        t = turn(doc, route)
        assert t['ui_mode'] == 'table' and t['trigger'] == 'text.block'
        assert any(check['reason'] == 'positive_output_presentation' and check['output_chars'] > 0 for check in t['checks'])
        assert t['extra_model_calls'] == 0


def test_hybrid_fallback_only_after_abstaining_on_complete_answer(tmp_path):
    generated = json.dumps(intent('both').model_dump())
    svc = service(tmp_path, [*script_for_data(), text(generated)])
    doc, _ = run(svc, 'Laat me de fietsverhuur van 2011 bekijken.')
    observer, adaptive = turn(doc, 'observer'), turn(doc, 'adaptive')
    assert observer['ui'] is None and observer['observer_abstained'] and observer['model_calls'] == 2
    assert adaptive['ui_mode'] == 'both' and adaptive['extra_model_calls'] == 1 and adaptive['model_calls'] == 3
    events = adaptive['events']
    assert next(i for i, e in enumerate(events) if e['type'] == 'model.end') < next(i for i, e in enumerate(events) if e['type'] == 'fallback.start') < next(i for i, e in enumerate(events) if e['type'] == 'ui.upsert')
    assert svc.provider.calls[-1]['tools'] == [] and svc.provider.calls[-1]['tool_choice'] == 'none'
    assert adaptive['usage'][-1]['purpose'] == 'presentation_fallback'


def test_followup_reuses_verified_source_and_acknowledgement_removes_ui(tmp_path):
    svc = service(tmp_path, script_for_data())
    first, _ = run(svc)
    # Round order rotates: observer, adaptive, explicit.
    svc.provider.script.extend([text('De tabel toont dezelfde maandcijfers.'), text('De tabel toont dezelfde maandcijfers.'), call('present_data', {'view': 'table'}), text()])
    second, _ = run(svc, 'Zet die nu in een tabel.', first)
    for route in ('explicit', 'observer', 'adaptive'):
        t = turn(second, route)
        assert t['ui_mode'] == 'table' and t['source']['source_id'] == turn(first, route)['source']['source_id']
        assert not any(e['type'] == 'tool.call' and e['name'] == 'get_bike_rentals' for e in t['events'])
        assert t['history'][0]['content'] == first['prompts'][0]
    assert turn(second, 'observer')['trigger'] == 'input'
    svc.provider.script.extend([text('Graag gedaan.') for _ in range(3)])
    third, _ = run(svc, 'Bedankt, dat was alles.', second)
    assert all(turn(third, r)['ui'] is None and turn(third, r)['extra_model_calls'] == 0 for r in ('explicit', 'observer', 'adaptive'))
    assert svc.store.get(third['id'])['prompts'] == third['prompts']


def test_routes_keep_independent_model_history(tmp_path):
    script = script_for_data()
    script[1], script[3], script[5] = text('A eigen tekst.'), text('B eigen tekst.'), text('C eigen tekst.')
    svc = service(tmp_path, script)
    first, _ = run(svc)
    svc.provider.script.extend([text('Graag gedaan.') for _ in range(3)])
    second, _ = run(svc, 'Bedankt.', first)
    assert [turn(second, r)['history'][-1]['content'] for r in ('explicit', 'observer', 'adaptive')] == ['A eigen tekst.', 'B eigen tekst.', 'C eigen tekst.']


def test_missing_source_questions_do_not_use_prose_as_numbers(tmp_path):
    question = 'Welke omzetgegevens wil je als bron gebruiken?'
    svc = service(tmp_path, [call('request_data', {'question': question}) for _ in range(3)])
    doc, _ = run(svc, 'Maak een grafiek van mijn omzet per maand.')
    for route in ('explicit', 'observer', 'adaptive'):
        t = turn(doc, route)
        assert t['ui']['kind'] == 'clarify' and t['ui']['question'] == question
        assert not t['source']['available'] and t['model_calls'] == 1
        assert t['first_text_at_ms'] is not None


@pytest.mark.parametrize('prompt', ['Maak een grafiek van mijn omzet.', 'Toon fietsverhuur in 2012.', 'Toon fietsverhuur in 2026.'])
def test_old_source_cannot_satisfy_different_metric_or_year(prompt):
    source = neutralize(execute_tool('get_bike_rentals', {'year': 2011, 'view': 'table'})['block'])
    assert not usable_source(prompt, source)['available']


def test_partial_tool_is_never_executed_and_other_routes_continue(tmp_path, monkeypatch):
    original = live_trials.read_source
    executions = []
    def execute(*args):
        executions.append(args)
        return original(*args)
    monkeypatch.setattr(live_trials, 'read_source', execute)
    svc = service(tmp_path, [call(arguments={'year': 2011, 'view': 'chart'}, finish='length'), text('Fotosynthese gebruikt licht.'), text('Fotosynthese gebruikt licht.')])
    doc, _ = run(svc, 'Wat is fotosynthese?')
    assert turn(doc, 'explicit')['status'] == 'error' and not executions
    assert turn(doc, 'observer')['status'] == turn(doc, 'adaptive')['status'] == 'ok'


def test_closing_stream_finalizes_active_and_pending_routes(tmp_path):
    svc = service(tmp_path, [])
    doc, _ = svc.store.begin(LiveTrialRequest(prompt='Hallo.', action_id=uuid4()))
    async def close():
        stream = svc.stream(doc)
        assert (await anext(stream))['type'] == 'start'
        assert (await anext(stream))['type'] == 'route.start'
        await stream.aclose()
    asyncio.run(close())
    stored = svc.store.get(doc['id'])
    assert stored['status'] == 'cancelled'
    assert all(r['turns'][-1]['status'] == 'cancelled' for r in stored['results'])


def test_store_reservation_idempotency_revision_and_recovery(tmp_path):
    store = LiveTrialStore(tmp_path / 'live.db')
    request = LiveTrialRequest(prompt='Hallo', action_id=uuid4())
    doc, repeated = store.begin(request)
    assert not repeated
    with pytest.raises(RatingConflict):
        store.begin(request)
    store.recover()
    saved, repeated = store.begin(request)
    assert repeated and saved['status'] == 'cancelled'
    with pytest.raises(RatingConflict):
        store.begin(request.model_copy(update={'prompt': 'Anders'}))
    with pytest.raises(RatingConflict):
        store.begin(LiveTrialRequest(prompt='Vervolg', trial_id=doc['id'], expected_revision=0, action_id=uuid4()))


def test_review_keeps_agent_provenance_and_per_turn_task_outcome(tmp_path):
    svc = service(tmp_path, [text('Een tijdreeks ordent waarnemingen in de tijd.') for _ in range(3)])
    doc, _ = run(svc, 'Wat is een tijdreeks?')
    rating = LiveRating(action_id=uuid4(), expected_revision=doc['revision'], variant='observer', turn_index=0,
                        rating='helpful', reviewer_kind='agent_test', task_success=True, task_seconds=4.5)
    saved = svc.store.rate(doc['id'], rating)
    assert saved['annotations'][0]['provenance'] == 'AGENT_TEST_NOT_HUMAN_LABEL'
    assert saved['annotations'][0]['task_seconds'] == 4.5
    assert svc.store.rate(doc['id'], rating) == saved
    with pytest.raises(RatingConflict):
        svc.store.rate(doc['id'], rating.model_copy(update={'rating': 'wrong'}))
    with pytest.raises(RatingConflict):
        svc.store.rate(doc['id'], rating.model_copy(update={'action_id': uuid4(), 'expected_revision': saved['revision'], 'turn_index': 9}))


def test_gemma_margin_is_an_explicit_uncalibrated_abstention(monkeypatch):
    source = neutralize(execute_tool('get_bike_rentals', {'year': 2011, 'view': 'table'})['block'])
    contexts = []
    def select(bundle, manager):
        contexts.append(bundle)
        return intent('table'), {'rankings': [{'id': 'table', 'score': .55}, {'id': 'chart', 'score': .53}]}
    monkeypatch.setattr(live_observer, 'select_gemma', select)
    proposal, details = live_observer.observe('Laat zien.', [], source, 'Hier is een tabel.', backend='gemma')
    assert proposal is None and not details['calibrated'] and details['certainty'] == 'abstain'
    assert contexts[0]['history'][-1]['content'] == 'Hier is een tabel.'


def test_negated_output_does_not_trigger_a_table():
    source = neutralize(execute_tool('get_bike_rentals', {'year': 2011, 'view': 'table'})['block'])
    assert observe_rules('Laat me kijken.', source, 'Hier is geen tabel beschikbaar.')[0] is None


def test_scoped_negation_and_polite_followup_keep_requested_table():
    source = neutralize(execute_tool('get_bike_rentals', {'year': 2011, 'view': 'table'})['block'])
    for prompt in ('Geen grafiek, wel een tabel.', 'Bedankt, toon ook de tabel.'):
        assert observe_rules(prompt, source)[0].components == ['DataTable']


def test_contracts_and_neutral_tools():
    with pytest.raises(ValueError):
        LiveTrialRequest(prompt=' ', action_id=uuid4())
    with pytest.raises(ValueError):
        LiveTrialRequest(prompt='Vervolg', trial_id=uuid4(), action_id=uuid4())
    assert not any(t['function']['name'] == 'present_data' for t in tools_for('observer'))


def test_http_stream_followup_export_review_and_schema_visibility(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from src.acre.developer_platform.app import create_app
    from src.acre.reference_app.edge import live_trial_api
    svc = service(tmp_path, [text('Een tijdreeks bevat opeenvolgende metingen.') for _ in range(3)])
    monkeypatch.setattr(live_trial_api, 'service', lambda: svc)
    with TestClient(create_app()) as client:
        base = '/api/genui/v2/chat/live-trials'
        request = {'routes': ['explicit', 'observer', 'adaptive'], 'prompt': 'Wat is een tijdreeks?', 'action_id': str(uuid4())}
        response = client.post(base + '/stream', json=request)
        assert response.status_code == 200
        events = [json.loads(line) for line in response.text.splitlines()]
        doc = events[-1]['trial']
        assert len(doc['results']) == 3 and doc['status'] == 'completed'
        assert client.get(base + '/runs/' + doc['id']).json() == doc
        assert 'attachment' in client.get(base + '/runs/' + doc['id'] + '/export').headers['content-disposition']
        assert client.post(base + '/stream', json=request).status_code == 200
        assert len(svc.provider.calls) == 3
        rating = {'action_id': str(uuid4()), 'expected_revision': doc['revision'], 'variant': 'explicit', 'turn_index': 0, 'rating': 'helpful', 'reviewer_kind': 'agent_test'}
        assert client.post(base + '/runs/' + doc['id'] + '/ratings', json=rating).json()['revision'] == doc['revision'] + 1
        assert not any('live-trials' in path for path in client.get('/openapi.json').json()['paths'])
