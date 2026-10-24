"""Event-time grounding, real ACRE projection, provider boundaries and durable actions."""
import asyncio
import json
from uuid import uuid4

import httpx
import pytest

from acre.reference_app.edge.chat_contracts import ChatRequest, ChatAction, ReplayRequest
from acre.reference_app.edge.chat_policy import InteractionPolicy, execute_tool
from acre.reference_app.edge.chat_provider import LocalChatProvider, ChatProviderError
from acre.reference_app.edge.chat_replay import CASES, compare, fixture
from acre.reference_app.edge.chat_service import ChatService
from acre.reference_app.edge.chat_store import ChatStore, ChatConflict
from src.acre.developer_platform.runtime import DeveloperPlatformRuntime


class Provider:
    model = 'fixture-chat-no-real-model'
    def __init__(self, script):
        self.script, self.calls = script, []

    async def stream(self, messages, tools, max_tokens):
        self.calls.append(messages.copy())
        for event in self.script[len(self.calls) - 1]:
            if isinstance(event, Exception):
                raise event
            yield event


def call(name, args):
    value = json.dumps(args)
    return [{'kind': 'tool_delta', 'index': 0, 'id': 'call1', 'function': {'name': name, 'arguments': value[:7]}},
            {'kind': 'tool_delta', 'index': 0, 'function': {'arguments': value[7:]}},
            {'kind': 'finish', 'reason': 'tool_calls'}, {'kind': 'end'}]


def service(tmp_path, provider):
    return ChatService(ChatStore(tmp_path / 'chat.db'), provider, runtime=DeveloperPlatformRuntime())


def collect(svc, prompt='Toon een grafiek van fietsverhuur in 2011.'):
    async def run():
        return [event async for event in svc.stream(ChatRequest(prompt=prompt, routing='rules'))]
    return asyncio.run(run())


@pytest.mark.parametrize('case', CASES, ids=lambda c: c['id'])
def test_hybrid_fixture_projection_matches_curated_annotations(case):
    result = compare(fixture(case['id']))
    assert next(row for row in result['results'] if row['hook'] == 'hybrid')['ui_mode'] == case['expected']
    if case.get('tool'):
        assert next(row for row in result['results'] if row['hook'] == 'hybrid')['first_ui_at_ms'] == 400
        assert next(row for row in result['results'] if row['hook'] == 'final')['first_ui_at_ms'] == 1000


def test_output_and_input_cannot_invent_data():
    policy = InteractionPolicy('Grafiek van omzet', routing='rules')
    for event in [{'type': 'input', 'at_ms': 0}, {'type': 'text.block', 'text': 'Een grafiek met januari 500 en februari 900.', 'at_ms': 100}, {'type': 'model.end', 'text': 'Omzet 500', 'at_ms': 200}]:
        assert policy.consume(event) is None
    assert policy.ui is None
    assert execute_tool('get_bike_rentals', {'year': 2011, 'view': 'chart'})['block']['binding']['rows_matched'] == 365
    with pytest.raises(ValueError):
        execute_tool('delete_files', {})
    with pytest.raises(ValueError):
        execute_tool('get_bike_rentals', {'year': 2026, 'view': 'chart'})


def test_explicit_text_only_suppresses_even_a_complete_model_tool_call():
    policy = InteractionPolicy('Alleen tekst, geen grafiek.', routing='rules')
    policy.consume({'type': 'input', 'at_ms': 0})
    assert policy.consume({'type': 'tool.result', 'at_ms': 50, 'result': execute_tool('get_bike_rentals', {'year': 2011, 'view': 'chart'})}) is None
    assert policy.ui is None


def test_plain_output_question_has_model_provenance_and_no_invented_data(tmp_path):
    provider = Provider([[{'kind': 'text', 'text': 'Ik heb nog geen bron. Welke omzetgegevens wil je gebruiken?'}, {'kind': 'finish', 'reason': 'stop'}, {'kind': 'end'}]])
    turn = collect(service(tmp_path, provider), 'Maak een omzetgrafiek.')[-1]['turn']
    assert turn['status'] == 'waiting_for_user'
    assert turn['ui']['kind'] == 'clarify' and turn['ui']['provenance'] == 'MODEL_PROPOSAL'
    assert not any(e['type'] == 'tool.result' for e in turn['events'])


def test_closing_immediately_after_start_still_finalizes_cancelled_turn(tmp_path):
    svc = service(tmp_path, Provider([]))
    async def run():
        stream = svc.stream(ChatRequest(prompt='Hallo', routing='rules'))
        first = await anext(stream)
        await stream.aclose()
        return first['id']
    id = asyncio.run(run())
    assert svc.store.get(id)['status'] == 'cancelled'


def test_stream_tools_render_before_final_text_and_uses_same_run(tmp_path):
    provider = Provider([call('get_bike_rentals', {'year': 2011, 'view': 'chart'}),
                         [{'kind': 'text', 'text': 'Dit zijn de echte maandcijfers.'}, {'kind': 'finish', 'reason': 'stop'}, {'kind': 'end'}]])
    svc = service(tmp_path, provider)
    events = collect(svc)
    kinds = [event['type'] for event in events]
    assert kinds.index('tool.result') < kinds.index('ui.upsert') < kinds.index('text.delta')
    turn = events[-1]['turn']
    assert turn['status'] == 'completed' and turn['model_calls'] == 2
    assert turn['ui']['spec']['blocks'][0]['source'] == 'dataset'
    assert turn['diagnostics']['decision']['selected'] == 'chart'
    assert not any(key.startswith('_') for key in turn)
    assert svc.runtime.runs[turn['run_id']].status == 'VERIFIED_SUCCESS'
    saved = svc.store.get(turn['id'])
    assert compare(saved)['source'] == 'recorded_local_model'


def test_clarify_action_is_durable_idempotent_and_continues_history(tmp_path):
    provider = Provider([call('request_data', {'question': 'Welk jaar wil je bekijken?'})])
    svc = service(tmp_path, provider)
    turn = collect(svc)[-1]['turn']
    assert turn['status'] == 'waiting_for_user' and turn['model_calls'] == 1
    command = ChatAction(action_id=uuid4(), expected_revision=0, answer='2012')
    result = svc.answer(turn['id'], command)
    assert result['history'][-1]['content'] == 'Welk jaar wil je bekijken?'
    assert svc.answer(turn['id'], command) == result
    with pytest.raises(ChatConflict):
        svc.answer(turn['id'], command.model_copy(update={'answer': '2011'}))
    with pytest.raises(ChatConflict):
        svc.answer(turn['id'], ChatAction(action_id=uuid4(), expected_revision=0, answer='2011'))
    assert ChatStore(tmp_path / 'chat.db').get(turn['id'])['status'] == 'answered'


def test_cancelled_question_rejects_late_answer_and_restores_native_run(tmp_path):
    svc = service(tmp_path, Provider([call('request_data', {'question': 'Welke bron?'})]))
    turn = collect(svc)[-1]['turn']
    svc.runtime.cancel(turn['run_id'])
    assert svc.store.get(turn['id'])['status'] == 'cancelled'
    with pytest.raises(ChatConflict):
        svc.answer(turn['id'], ChatAction(action_id=uuid4(), expected_revision=0, answer='test'))
    restored = service(tmp_path, Provider([]))
    restored.restore()
    assert restored.runtime.runs[turn['run_id']].status == 'CANCELLED'


def test_incomplete_tool_call_is_never_executed(tmp_path):
    provider = Provider([[{'kind': 'tool_delta', 'index': 0, 'id': 'x', 'function': {'name': 'get_bike_rentals', 'arguments': '{"year":2011'}}, {'kind': 'finish', 'reason': 'length'}, {'kind': 'end'}]])
    events = collect(service(tmp_path, provider))
    assert not any(event['type'] in {'ui.upsert', 'tool.result'} for event in events)
    assert events[-1]['turn']['status'] == 'error'
    with pytest.raises(ValueError):
        compare(events[-1]['turn'])


def test_disconnect_closes_provider_and_marks_turn_cancelled(tmp_path):
    closed = []
    class SlowProvider:
        model = 'fixture'
        async def stream(self, *args):
            try:
                yield {'kind': 'text', 'text': 'Begin'}
                await asyncio.sleep(60)
            finally:
                closed.append(True)
    svc = service(tmp_path, SlowProvider())
    async def run():
        stream = svc.stream(ChatRequest(prompt='Hallo', routing='rules'))
        start = await anext(stream)
        while (await anext(stream))['type'] != 'text.delta':
            pass
        await stream.aclose()
        return start['id']
    id = asyncio.run(run())
    assert svc.store.get(id)['status'] == 'cancelled'
    assert closed


def test_provider_sse_handles_non_ascii_deltas_and_hides_reasoning():
    lines = [{'choices': [{'delta': {'reasoning_content': 'private reasoning'}}]},
             {'choices': [{'delta': {'content': 'één 🎤'}}]}, {'choices': [{'delta': {}, 'finish_reason': 'stop'}]}]
    async def handler(request):
        assert str(request.url) == 'http://127.0.0.1:1237/v1/chat/completions'
        return httpx.Response(200, text='\n\n'.join('data: ' + json.dumps(line) for line in lines) + '\n\ndata: [DONE]\n\n')
    provider = LocalChatProvider(transport=httpx.MockTransport(handler))
    async def run():
        return [event async for event in provider.stream([], [], 64)]
    events = asyncio.run(run())
    assert events == [{'kind': 'text', 'text': 'één 🎤'}, {'kind': 'finish', 'reason': 'stop'}, {'kind': 'end'}]
    with pytest.raises(ValueError):
        LocalChatProvider('http://example.com/v1')


def test_request_bounds_and_replay_source_contract():
    with pytest.raises(ValueError):
        ChatRequest(prompt=' ')
    with pytest.raises(ValueError):
        ChatRequest(prompt='a', history=[{'role': 'system', 'content': 'untrusted'}])
    with pytest.raises(ValueError):
        ReplayRequest(case_id='chart', turn_id=uuid4())


def test_api_stream_replay_and_contract_visibility(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from src.acre.developer_platform.app import create_app
    from src.acre.reference_app.edge import chat_api
    svc = service(tmp_path, Provider([[{'kind': 'text', 'text': 'Fotosynthese gebruikt licht.'}, {'kind': 'finish', 'reason': 'stop'}, {'kind': 'end'}]]))
    monkeypatch.setattr(chat_api, 'service', lambda: svc)
    with TestClient(create_app()) as client:
        response = client.post('/api/genui/v2/chat/stream', json={'prompt': 'Wat is fotosynthese?', 'routing': 'rules'})
        assert response.status_code == 200
        events = [json.loads(line) for line in response.text.splitlines()]
        turn = events[-1]['turn']
        assert turn['status'] == 'completed' and turn['ui'] is None
        assert client.get('/api/genui/v2/chat/turns/' + turn['id']).json()['id'] == turn['id']
        replay = client.post('/api/genui/v2/chat/replay', json={'turn_id': turn['id']})
        assert replay.status_code == 200 and len(replay.json()['results']) == 5
        assert not any('/genui/' in path for path in client.get('/openapi.json').json()['paths'])


def test_gemma_ranking_graph_is_proposal_not_source_evidence():
    from acre.semantic_retrieval.context import SharedEmbeddingManager
    from test_genui_review_integration import FixtureEmbeddings
    policy = InteractionPolicy('Toon een grafiek', manager=SharedEmbeddingManager(FixtureEmbeddings()))
    assert policy.consume({'type': 'input', 'at_ms': 0}) is None
    graph = policy.graph.to_dict()
    assert len([n for n in graph['nodes'] if n['attributes'].get('kind') == 'embedding_pattern']) == 4
    assert all(e['attributes'].get('not_evidence_or_equivalence') for e in graph['edges'])
    assert policy.ui is None
