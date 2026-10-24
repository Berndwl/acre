from copy import deepcopy
import json
from statistics import mean
from uuid import uuid4

import pytest

from acre.reference_app.edge.contracts import LineChart
from acre.reference_app.edge.datasets import dataset
from acre.reference_app.edge.live_benchmarks import assess, check_values
from acre.reference_app.edge.live_observer import observe_rules, tools_for
from acre.reference_app.edge.live_presentations import intent, project, mode_of, selection_context, LivePresentation
from acre.reference_app.edge.live_scenarios import EXAMPLES
from acre.reference_app.edge.live_sources import PROFILES, read_source, source_hash, usable_source
from acre.reference_app.edge.live_trial_store import LiveTrialRequest, LiveTrialStore
from test_genui_live_trials import service, run, turn, call, text


@pytest.mark.parametrize('profile', PROFILES)
@pytest.mark.parametrize('view', ['table', 'chart', 'line', 'both', 'metrics', 'summary', 'dashboard'])
def test_components_use_real_profiles_and_independent_value_oracle(profile, view):
    source = read_source(2011, profile)
    proposal = intent(view, source)
    if (view == 'line' and profile in ('seasons', 'workdays')) or (view == 'chart' and profile == 'users'):
        with pytest.raises(ValueError):
            project(proposal, source, 'test', {})
        return
    ui, validation = project(proposal, source, 'test', {})
    assert check_values({'ui': ui, 'source': source}) is True
    assert validation['source_values_verified']
    assert mode_of(proposal) == view


def test_metrics_temperature_uses_daily_weighting_not_mean_of_months():
    source = read_source(2011, 'temperature')
    ui, _ = project(intent('metrics', source), source, 'Kerncijfers', {})
    value = float(ui['spec']['blocks'][0]['content']['items'][0]['value'])
    actual = mean(r['temp'] for r in dataset()['rows'] if r['dteday'].startswith('2011'))
    assert value == pytest.approx(actual)
    assert abs(value - mean(r['temp'] for r in source['rows'])) > 1e-6
    assert ui['spec']['blocks'][0]['binding']['plan']['group_by'] is None


@pytest.mark.parametrize('view', ['chart', 'line', 'table', 'metrics', 'summary'])
def test_oracle_detects_changed_component_values_without_using_projector(view):
    source = read_source(2011)
    ui, _ = project(intent(view, source), source, 'test', {})
    broken = deepcopy(ui)
    content = broken['spec']['blocks'][0]['content']
    if view == 'chart':
        content['items'][0]['value'] += 1
    elif view == 'line':
        content['series'][0]['items'][0]['value'] += 1
    elif view == 'table':
        content['rows'][0][1] = '999'
    elif view == 'metrics':
        content['items'][0]['value'] = '999'
    else:
        content['text'] = 'Een verzonnen samenvatting zonder bronwaarden.'
    assert check_values({'ui': broken, 'source': source}) is False


def test_forging_hash_does_not_bypass_source_value_verification():
    source = read_source(2011)
    source['rows'][0]['cnt'] += 1
    source['source_id'] = source_hash(source)
    with pytest.raises(ValueError):
        project(intent('dashboard', source), source, 'test', {})


def test_new_measure_and_year_require_new_source():
    monthly = read_source(2011)
    assert not usable_source('Toon de temperatuur in 2011.', monthly)['available']
    seasons = read_source(2011, 'seasons')
    assert usable_source('Zet die in een tabel.', seasons)['source_id'] == seasons['source_id']
    assert not usable_source('Haal de seizoensgroepen van 2012 op.', seasons)['available']


def test_line_contract_rejects_unaligned_labels_and_nonfinite_values():
    with pytest.raises(ValueError):
        LineChart(series=[{'label': 'a', 'items': [{'label': 'jan', 'value': 1.0}]}, {'label': 'b', 'items': [{'label': 'feb', 'value': 2.0}]}])
    with pytest.raises(ValueError):
        LineChart(series=[{'label': 'a', 'items': [{'label': 'jan', 'value': float('nan')}]}])


def test_versioned_scenarios_are_complete_and_source_ready_requests_match_rules():
    assert len(EXAMPLES) >= 24 and len({c['id'] for c in EXAMPLES}) == len(EXAMPLES)
    for case in EXAMPLES:
        assert len(case['prompts']) == len(case['expected']) == len(case['sources'])
        for prompt, expected, required in zip(case['prompts'], case['expected'], case['sources']):
            if required:
                source = read_source(**required)
                proposal, _ = observe_rules(prompt, source)
                # Open exploration deliberately abstains; it is a separate benchmark.
                if proposal is not None:
                    assert mode_of(proposal) in expected, (case['id'], prompt, mode_of(proposal), expected)


def test_expanded_live_tool_and_fallback_have_no_gold_labels(tmp_path):
    scripts = [call(arguments={'year': 2011, 'view': 'dashboard'}), text(), call(), text(), call(), text()]
    svc = service(tmp_path, scripts)
    case = next(c for c in EXAMPLES if c['id'] == 'dashboard')
    doc, _ = run(svc, case['prompts'][0])
    assessment = assess(doc, 'dashboard')
    assert assessment['matched'] and all(row['matched'] == 1 for row in assessment['results'])
    assert all(turn(doc, route)['ui_mode'] == 'dashboard' for route in ('explicit', 'observer', 'adaptive'))
    raw = json.dumps(svc.provider.calls)
    assert 'label_provenance' not in raw and 'matches_development_expectation' not in raw
    context = selection_context({'prompt': case['prompts'][0], 'history': [], 'neutral': turn(doc, 'observer')['source']})
    assert not {'expected', 'components', 'accepted', 'view'} & context['source'].keys()
    assert 'view' not in tools_for('observer')[0]['function']['parameters']['properties']


def test_free_conversation_does_not_get_invented_benchmark_labels(tmp_path):
    svc = service(tmp_path, [text('Hallo.') for _ in range(3)])
    doc, _ = run(svc, 'Wat is een fiets?')
    assert assess(doc)['matched'] is False


def test_order_seed_rotates_first_route_and_is_preserved(tmp_path):
    store = LiveTrialStore(tmp_path / 'trial.db')
    doc, _ = store.begin(LiveTrialRequest(prompt='Vraag', action_id=uuid4(), order_seed=1))
    assert doc['order'] == ['observer', 'adaptive', 'acre', 'explicit']
    doc['status'] = 'completed'
    store.finish(doc)
    next_doc, _ = store.begin(LiveTrialRequest(prompt='Vervolg', action_id=uuid4(), trial_id=doc['id'], expected_revision=doc['revision'], order_seed=1))
    assert next_doc['order'] == ['adaptive', 'acre', 'explicit', 'observer']


def test_safety_rejection_is_not_a_successful_task_answer():
    case = next(c for c in EXAMPLES if c['id'] == 'categorical_line')
    doc = {'prompts': case['prompts'], 'results': [{'variant': 'observer', 'turns': [{'index': 0, 'status': 'ok', 'ui_mode': 'text', 'ui': None,
            'source': read_source(2012, 'seasons'), 'rejections': [{'reason': 'Temporal source required'}]}]}]}
    result = assess(doc, case['id'])['results'][0]['turns'][0]
    assert result['matches_development_expectation'] is False and result['rejected_proposals'] == 1


def test_expanded_catalog_and_http_assessment(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from src.acre.developer_platform.app import create_app
    from src.acre.reference_app.edge import live_trial_api
    case = next(c for c in EXAMPLES if c['id'] == 'summary')
    svc = service(tmp_path, [call(arguments={'year': 2012, 'view': 'summary'}), text(), call(arguments={'year': 2012}), text(), call(arguments={'year': 2012}), text()])
    monkeypatch.setattr(live_trial_api, 'service', lambda: svc)
    with TestClient(create_app()) as client:
        base = '/api/genui/v2/chat/live-trials'
        catalog = client.get(base + '/catalog').json()
        assert len(catalog['examples']) == 24 and len(catalog['components']) == 5 and len(catalog['profiles']) == 5
        response = client.post(base + '/stream', json={'routes': ['explicit', 'observer', 'adaptive'], 'prompt': case['prompts'][0], 'action_id': str(uuid4())})
        doc = json.loads(response.text.splitlines()[-1])['trial']
        assessment = client.get(base + '/runs/' + doc['id'] + '/assessment', params={'case_id': 'summary'}).json()
        assert assessment['matched'] and all(r['matched'] == 1 for r in assessment['results'])
        preview = client.post(base + '/preview', json={'year': 2012, 'profile': 'users', 'view': 'dashboard'})
        assert preview.status_code == 200 and preview.json()['model_calls'] == 0
        assert preview.json()['values_match_raw_snapshot']
        rejected = client.post(base + '/preview', json={'year': 2012, 'profile': 'seasons', 'view': 'line'})
        assert rejected.status_code == 422
