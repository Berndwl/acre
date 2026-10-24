import asyncio
from copy import deepcopy
import json
from uuid import uuid4

import pytest

from acre.reference_app.edge.ui_experiments import (
    CASES, PATTERNS, ExperimentRequest, Presentation, prepare, selection_context,
    select_gemma, select_rules, project, intent, compare_presentations, neutralize,
)
from acre.reference_app.edge.experiment_store import ExperimentStore, ExperimentRating, RatingConflict
from acre.semantic_retrieval.context import SharedEmbeddingManager


class ForcedEncoder:
    model = 'fixture-selector-not-gemma'
    dimensions = 256
    cache_namespace = 'presentation-test'

    def __init__(self, choice='chart'):
        self.choice = choice
        self.queries = []

    def embed(self, texts, *, role='GENERIC'):
        vectors = []
        for text in texts:
            row = [0.] * 256
            if role == 'QUERY':
                self.queries.append(json.loads(text))
                row[[p['id'] for p in PATTERNS].index(self.choice)] = 1.
            else:
                row[[p['description'] for p in PATTERNS].index(text)] = 1.
            vectors.append(row)
        return vectors


class JSONProvider:
    model = 'fixture-chat-not-real-model'
    def __init__(self, proposal=None, finish='stop'):
        self.proposal = proposal if proposal is not None else intent('chart').model_dump()
        self.finish = finish
        self.requests = []

    async def stream(self, messages, tools, tokens, **kwargs):
        self.requests.append((messages, tools, kwargs))
        raw = json.dumps(self.proposal)
        yield {'kind': 'text', 'text': raw[:12]}
        yield {'kind': 'text', 'text': raw[12:]}
        yield {'kind': 'usage', 'usage': {'prompt_tokens': 100, 'completion_tokens': 20, 'total_tokens': 120}}
        yield {'kind': 'finish', 'reason': self.finish}
        yield {'kind': 'end'}


def run(request=None, **kwargs):
    return asyncio.run(compare_presentations(request or ExperimentRequest(case_id='trend'), manager=kwargs.pop('manager', SharedEmbeddingManager(ForcedEncoder())), provider=kwargs.pop('provider', JSONProvider()), **kwargs))


def test_neutral_source_has_no_presentation_or_annotation_leakage():
    a = prepare(ExperimentRequest(case_id='trend', explicit_view='table'))
    b = prepare(ExperimentRequest(case_id='trend', explicit_view='chart'))
    assert a['neutral'] == b['neutral']
    assert a['explicit_ui'] != b['explicit_ui']
    forbidden = {'mode', 'view', 'block', 'blocks', 'component', 'components', 'expected', 'accepted', 'accepted_modes', 'explicit_ui'}
    def walk(value):
        if isinstance(value, dict):
            assert not set(value).intersection(forbidden)
            for child in value.values(): walk(child)
        elif isinstance(value, list):
            for child in value: walk(child)
    walk(a['neutral']); walk(selection_context(a))
    a['accepted'] = ['text']
    assert selection_context(a) == selection_context(b)


def test_gemma_choice_really_controls_ui_despite_opposite_tool_template():
    first = run(ExperimentRequest(case_id='trend', explicit_view='table'), manager=SharedEmbeddingManager(ForcedEncoder('chart')))
    rows = {r['variant']: r for r in first['results']}
    assert rows['explicit']['ui_mode'] == 'table'
    assert rows['gemma']['ui_mode'] == 'chart'
    assert rows['gemma']['ui']['spec']['blocks'][0]['content']['component'] == 'BarChart'
    second = run(ExperimentRequest(case_id='trend', explicit_view='chart'), manager=SharedEmbeddingManager(ForcedEncoder('table')))
    assert next(r for r in second['results'] if r['variant'] == 'gemma')['ui_mode'] == 'table'
    assert len({r['source_id'] for r in first['results']}) == 1


def test_llm_sees_same_neutral_context_and_no_ground_truth():
    provider = JSONProvider(intent('both').model_dump())
    encoder = ForcedEncoder()
    result = run(manager=SharedEmbeddingManager(encoder), provider=provider)
    context = json.loads(provider.requests[0][0][-1]['content'])
    assert context == encoder.queries[0] == result['selector_input']
    assert provider.requests[0][1] == []
    assert provider.requests[0][2]['response_format']['type'] == 'json_schema'
    assert next(r for r in result['results'] if r['variant'] == 'llm')['ui_mode'] == 'both'
    assert next(r for r in result['results'] if r['variant'] == 'llm')['details']['token_usage']['completion_tokens'] == 20


def test_generated_numbers_or_components_outside_registry_are_rejected():
    provider = JSONProvider({'mode': 'data', 'layout': 'stack', 'components': ['BarChart'], 'question': '', 'values': [999]})
    result = run(provider=provider)
    row = next(r for r in result['results'] if r['variant'] == 'llm')
    assert row['status'] == 'rejected' and row['ui'] is None
    assert row['details']['token_usage']['total_tokens'] == 120
    with pytest.raises(ValueError):
        Presentation(mode='data', layout='stack', components=['CustomHTML'], question='')


def test_no_data_cannot_become_chart_even_if_models_choose_it():
    result = run(ExperimentRequest(case_id='missing'))
    rows = {r['variant']: r for r in result['results']}
    assert rows['rules']['ui_mode'] == 'clarify'
    assert rows['gemma']['status'] == rows['llm']['status'] == 'rejected'
    assert rows['gemma']['predicted_mode'] == 'chart'
    assert rows['gemma']['ui'] is None


def test_truncated_json_is_never_rendered_and_cost_is_preserved():
    result = run(provider=JSONProvider(finish='length'))
    row = next(r for r in result['results'] if r['variant'] == 'llm')
    assert row['status'] == 'rejected' and row['ui'] is None
    assert row['model_calls'] == 1 and row['details']['finish_reason'] == 'length'
    assert row['details']['token_usage_available']


def test_source_hash_verification_and_binding_values_stay_exact():
    bundle = prepare(ExperimentRequest(case_id='trend'))
    original = bundle['explicit_ui']['spec']['blocks'][0]
    bad = deepcopy(original)
    bad['binding']['result_hash'] = '0' * 64
    with pytest.raises(ValueError):
        neutralize(bad)
    ui, validation = project(intent('both'), bundle['neutral'], bundle['prompt'], {})
    bars, table = ui['spec']['blocks']
    assert bars['binding'] == table['binding'] == original['binding']
    assert [str(int(row['value'])) for row in bars['content']['items']] == [row[1] for row in table['content']['rows']]
    assert validation['decision']['selected'] == 'both'


@pytest.mark.parametrize('case', CASES, ids=lambda case: case['id'])
def test_rule_reference_development_cases(case):
    bundle = prepare(ExperimentRequest(case_id=case['id']))
    result = select_rules(bundle)
    from acre.reference_app.edge.ui_experiments import mode_of
    assert mode_of(result) in case['accepted']


def test_custom_prompt_drops_annotation_and_preserves_source():
    first = prepare(ExperimentRequest(case_id='trend'))
    second = prepare(ExperimentRequest(case_id='trend', prompt='Wat is fotosynthese?'))
    assert first['neutral'] == second['neutral']
    assert second['accepted'] is None


def test_model_failure_does_not_hide_other_variants_or_fall_back():
    class BrokenEncoder:
        def embed_many(self, *args): raise RuntimeError('offline')
    result = run(manager=BrokenEncoder())
    rows = {r['variant']: r for r in result['results']}
    assert rows['gemma']['status'] == 'error'
    assert rows['rules']['status'] == rows['explicit']['status'] == rows['llm']['status'] == 'ok'


def test_human_judgments_are_separate_durable_and_idempotent(tmp_path):
    result = run()
    store = ExperimentStore(tmp_path / 'experiments.db')
    store.put(result)
    command = ExperimentRating(action_id=uuid4(), expected_revision=0, variant='rules', rating='helpful', note='De trend is zichtbaar.')
    reviewed = store.rate(result['id'], command)
    assert reviewed['accepted_modes'] == result['accepted_modes']
    assert reviewed['annotations'][0]['provenance'] == 'HUMAN_REVIEW_NOT_INDEPENDENT_TRUTH'
    assert store.rate(result['id'], command) == reviewed
    with pytest.raises(RatingConflict):
        store.rate(result['id'], command.model_copy(update={'rating': 'wrong'}))
    with pytest.raises(RatingConflict):
        store.rate(result['id'], ExperimentRating(action_id=uuid4(), expected_revision=0, variant='gemma', rating='helpful'))
    assert ExperimentStore(tmp_path / 'experiments.db').get(result['id'])['revision'] == 1
    tested = store.rate(result['id'], ExperimentRating(action_id=uuid4(), expected_revision=1, variant='rules', rating='helpful', reviewer_kind='agent_test'))
    assert tested['annotations'][-1]['provenance'] == 'AGENT_TEST_NOT_HUMAN_LABEL'


def test_recorded_chat_source_does_not_pass_old_component_to_selectors():
    from acre.reference_app.edge.chat_replay import fixture
    record = fixture('chart')
    record.update(status='completed', ui={'kind': 'data', 'spec': {'blocks': [record['events'][1]['result']['block']]}})
    bundle = prepare(ExperimentRequest(turn_id=uuid4()), record)
    assert bundle['accepted'] is None
    assert 'component' not in json.dumps(selection_context(bundle))
    assert bundle['neutral']['available']


def test_experiment_api_persistence_and_json_uuid(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from src.acre.developer_platform.app import create_app
    from src.acre.reference_app.edge import experiment_api, chat_api
    from types import SimpleNamespace
    svc = SimpleNamespace(manager=SharedEmbeddingManager(ForcedEncoder()), provider=JSONProvider(), decisions=None)
    monkeypatch.setattr(chat_api, 'service', lambda: svc)
    monkeypatch.setattr(experiment_api, 'store', lambda: ExperimentStore(tmp_path / 'api.db'))
    # Avoid application lifespan: this test injects only the presentation service.
    client = TestClient(create_app())
    response = client.post('/api/genui/v2/chat/experiments/compare', json={'case_id': 'trend'})
    assert response.status_code == 200, response.text
    doc = response.json()
    assert len(doc['results']) == 4
    assert client.get(f"/api/genui/v2/chat/experiments/runs/{doc['id']}").json()['id'] == doc['id']
    rating = client.post(f"/api/genui/v2/chat/experiments/runs/{doc['id']}/ratings", json={'action_id': str(uuid4()), 'expected_revision': 0, 'variant': 'rules', 'rating': 'helpful'})
    assert rating.status_code == 200
    exported = client.get(f"/api/genui/v2/chat/experiments/runs/{doc['id']}/export")
    assert exported.json()['revision'] == 1 and 'attachment' in exported.headers['content-disposition']
