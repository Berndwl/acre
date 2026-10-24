"""Deterministic event replay: illustrative fixtures and recorded local model turns."""
import time

from .chat_policy import InteractionPolicy, execute_tool

HOOKS = ['input', 'output', 'tools', 'hybrid', 'final']

CASES = [
    {'id': 'knowledge', 'title': 'Kennisvraag · geen UI', 'prompt': 'Wat is fotosynthese?', 'answer': 'Fotosynthese zet licht om in chemische energie.', 'expected': 'text'},
    {'id': 'chart', 'title': 'Grafiek uit echte data', 'prompt': 'Toon een grafiek van fietsverhuur per maand in 2011.', 'tool': 'get_bike_rentals', 'args': {'year': 2011, 'view': 'chart'}, 'answer': 'De grafiek toont de fietsverhuur per maand in 2011.', 'expected': 'chart'},
    {'id': 'table', 'title': 'Doorzoekbare tabel', 'prompt': 'Toon een tabel van fietsverhuur per maand in 2012.', 'tool': 'get_bike_rentals', 'args': {'year': 2012, 'view': 'table'}, 'answer': 'De tabel bevat twaalf maanden fietsverhuur.', 'expected': 'table'},
    {'id': 'missing', 'title': 'Omzet zonder brondata', 'prompt': 'Maak een grafiek van mijn omzet.', 'tool': 'request_data', 'args': {'question': 'Welke omzetgegevens wil je gebruiken? Plak de bedragen met hun periode.'}, 'answer': '', 'expected': 'clarify'},
    {'id': 'late', 'title': 'UI blijkt uit toolresultaat', 'prompt': 'Kun je de maandcijfers voor fietsverhuur in 2011 laten zien?', 'tool': 'get_bike_rentals', 'args': {'year': 2011, 'view': 'table'}, 'answer': 'Hier staat een tabel met de maandcijfers.', 'expected': 'table'},
    {'id': 'negation', 'title': 'Expliciet alleen tekst', 'prompt': 'Leg uit wat een grafiek is, zonder grafiek of tabel.', 'answer': 'Een grafiek beeldt een verband tussen gegevens af.', 'expected': 'text'},
    {'id': 'hallucination', 'title': 'Bedragen in modeltekst zijn geen data', 'prompt': 'Heb je mijn omzetcijfers?', 'answer': 'Een grafiek met januari 500 en februari 900 zou mogelijk zijn.', 'expected': 'text'},
    {'id': 'incomplete', 'title': 'Onvolledige toolcall · geen actie', 'prompt': 'Toon een grafiek van fietsverhuur.', 'answer': '', 'incomplete': True, 'expected': 'text'},
    {'id': 'output_question', 'title': 'Vervolgvraag uit gewone modeltekst', 'prompt': 'Maak een grafiek van mijn omzet.', 'answer': 'Ik heb geen toegang tot je omzetgegevens. Zou je me kunnen vertellen om welke omzet het gaat?', 'expected': 'clarify'},
]


def fixture(id):
    case = next((case for case in CASES if case['id'] == id), None)
    if not case:
        raise KeyError(id)
    events = [{'type': 'input', 'at_ms': 0, 'text': case['prompt']}]
    if case.get('tool'):
        events.append({'type': 'tool.result', 'at_ms': 400, 'result': execute_tool(case['tool'], case['args'])})
    if case.get('incomplete'):
        events.append({'type': 'tool.delta', 'at_ms': 300, 'arguments': '{"year":2011'})
    answer = case['args']['question'] if case.get('tool') == 'request_data' else case['answer']
    if answer:
        events.extend([{'type': 'text.delta', 'at_ms': 650, 'text': answer}, {'type': 'text.block', 'at_ms': 650, 'text': answer}])
    events.append({'type': 'model.end', 'at_ms': 1000, 'text': answer})
    return {'prompt': case['prompt'], 'history': [], 'events': events, 'expected': case['expected'], 'source': 'curated_fixture',
            'timing_kind': 'illustrative_fixture_clock_not_measured_latency'}


def compare(record, *, routing='rules', manager=None, decisions=None):
    started = time.perf_counter()
    results = []
    events = [e for e in record['events'] if e['type'] in {'input', 'text.block', 'tool.result', 'model.end'}]
    if not events or events[0]['type'] != 'input' or not any(e['type'] == 'model.end' for e in events):
        raise ValueError('Deze beurt heeft geen volledige replaybare stream.')
    for hook in HOOKS:
        policy = InteractionPolicy(record['prompt'], record.get('history', []), hook=hook, routing=routing, manager=manager, decisions=decisions)
        updates = []
        for event in events:
            update = policy.consume(event)
            if update:
                updates.append(update)
        diagnostics = policy.diagnostics()
        expected = record.get('expected')
        results.append({'hook': hook, 'ui_mode': diagnostics['ui_mode'], 'first_ui_at_ms': policy.first_ui_at_ms,
            'projection_compute_ms': diagnostics['projection_compute_ms'], 'updates': len(updates),
            'matches_annotation': diagnostics['ui_mode'] == expected if expected else None, 'diagnostics': diagnostics})
    return {'source': record.get('source', 'recorded_local_model'), 'timing_kind': record.get('timing_kind', 'recorded_event_clock_counterfactual_projection'),
            'expected': record.get('expected'), 'results': results, 'comparison_ms': round((time.perf_counter() - started) * 1000, 2),
            'note': 'Zelfde events, andere hooks. De eventklok is geen meting van vijf nieuwe modelgeneraties. Geen onafhankelijke kwaliteitsbenchmark.'}
