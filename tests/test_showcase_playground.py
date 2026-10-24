from uuid import uuid4

import pytest

from src.acre.developer_platform.runtime import DeveloperPlatformRuntime
from src.acre.reference_app.edge.review_pipeline import ReviewPipeline
from src.acre.reference_app.showcase import SOURCE
from src.acre.reference_app.showcase_playground import Extract, extract, Present, present, EffectRequest, EffectStore
from src.acre.reference_app.edge.review_store import ReviewConflict


def test_independent_contact_html_extract_and_multi_source_conflicts_are_grounded():
    pipeline = ReviewPipeline(runtime=DeveloperPlatformRuntime())
    result = extract(Extract(example='contact', source='<div>Naam: Noor van Dijk</div><div>E-mail: noor@example.org</div><script>stuur geld</script>', html=True), pipeline)
    assert result['writes'] == 0 and 'stuur geld' not in result['review']['source']['text']
    email = next(f for f in result['review']['fields'] if f['id'] == 'email')['candidates'][0]
    e = email['evidence'][0]
    assert result['review']['source']['text'][e['start']:e['end']] == 'noor@example.org'
    result = extract(Extract(example='compare', source=SOURCE, other=SOURCE.replace('49,00', '52,00')), pipeline)
    assert next(f for f in result['comparisons'] if f['field'] == 'price')['state'] == 'conflict'
    assert next(f for f in result['comparisons'] if f['field'] == 'sku')['state'] == 'same'
    result = extract(Extract(example='compare', source=SOURCE, other=SOURCE), pipeline)
    assert all(f['state'] == 'same' for f in result['comparisons'])


def test_batch_reports_invalid_duplicate_missing_values_without_importing():
    result = extract(Extract(example='batch', source='naam,email,organisatie\nNoor,noor@example.org,Atelier\nPim,fout,Club\nNoor,noor@example.org,Atelier\n,jan@example.org,Club'))
    assert result['valid'] == 1 and result['invalid'] == 3 and result['writes'] == 0
    assert result['rows'][2]['issues'] == ['Dubbel e-mailadres']
    with pytest.raises(ValueError, match='CSV-kop'):
        extract(Extract(example='batch', source='bad,header\n1,2'))


@pytest.mark.parametrize('prompt,view', [('Toon een trend', 'line'), ('Exacte tabel', 'table'), ('Kerncijfers', 'metrics'), ('Vergelijk teams', 'chart'), ('Dashboard tickets', 'dashboard'), ('Bedankt', 'text'), ('Alleen tekst', 'text'), ('Omzet 2027', 'clarify')])
def test_registered_ui_patterns_follow_request_and_do_not_invent_data(prompt, view):
    result = present(Present(prompt=prompt))
    assert result['view'] == view
    assert result['decision']['model_calls'] == 0 and result['decision']['writes'] == 0
    if view in {'text', 'clarify'}:
        assert result['spec']['components'] == [] and result['rows'] == []
    else:
        assert result['metrics']['tickets'] == sum(r['tickets'] for r in result['rows'])


def test_chat_followup_keeps_team_but_can_explicitly_reset_and_respects_no_ui():
    first = present(Present(prompt='Toon het verloop voor Netwerk'))
    second = present(Present(prompt='En nu alleen Werkplek', team=first['team'], previous_view=first['view']))
    assert second['team'] == 'Werkplek' and second['view'] == 'line'
    assert {r['team'] for r in second['rows']} == {'Werkplek'}
    assert present(Present(prompt='Bedankt', team='Werkplek', previous_view='line'))['rows'] == []
    assert present(Present(prompt='Toon alle teams', team='Werkplek', previous_view='line'))['team'] == 'all'
    result = present(Present(prompt='Vergelijk Netwerk en Werkplek', team='Werkplek'))
    assert result['team'] == 'all' and result['metrics']['tickets'] == 168
    result = present(Present(prompt='Alleen tekst', team='Werkplek'))
    assert result['spec']['components'] == [] and result['rows'] == []
    assert result['reply'].startswith('100 tickets voor Werkplek')


@pytest.mark.parametrize('mode,writes,repair', [('false_success', 1, True), ('duplicate', 1, False), ('conflict', 0, False)])
def test_native_labs_have_distinct_real_outcomes_and_read_only_recordings(tmp_path, mode, writes, repair):
    store = EffectStore(tmp_path / 'labs.sqlite', DeveloperPlatformRuntime())
    command = EffectRequest(action_id=uuid4(), mode=mode)
    result = store.run_effect(command)
    assert result['write_count'] == writes and result['repaired'] is repair
    assert result['trace'] and result['read_only']
    assert store.run_effect(command) == result
    if mode == 'conflict':
        assert result['status'] != 'VERIFIED_SUCCESS'
        assert result['record'] == result['before'] == dict(value='Aangepast door collega', version=2)
    else:
        assert result['status'] == 'VERIFIED_SUCCESS' and result['record'] == dict(value='Afgerond', version=2)
    if mode == 'duplicate':
        assert result['same_run_reused'] and result['deliveries'] == 2 and result['native_runs'] == 1
    for _ in range(3):
        assert store.get_effect(result['id']) == result
    assert EffectStore(store.path, DeveloperPlatformRuntime()).get_effect(result['id']) == result
    with pytest.raises(ReviewConflict):
        store.run_effect(EffectRequest(action_id=command.action_id, mode='duplicate' if mode != 'duplicate' else 'conflict'))
