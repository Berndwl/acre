"""Exercise real local conversations; store failures as well as successful routes."""
import argparse
from datetime import datetime, timezone
import json
import os
import time
from pathlib import Path
from statistics import median
from math import ceil
from urllib.parse import urlsplit
from uuid import uuid4

import httpx


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--base-url', default='http://127.0.0.1:8012')
    parser.add_argument('--cases', help='Komma-gescheiden scenario-IDs, of all. Overschrijft --suite.')
    parser.add_argument('--suite', choices=['smoke', 'shapes', 'robustness', 'full'], default='smoke')
    parser.add_argument('--observer', choices=['rules', 'gemma'], default='rules')
    parser.add_argument('--component-matrix', action='store_true', help='Test 70 bron/jaar/compositie-combinaties zonder modelaanvragen.')
    parser.add_argument('--routes', default='explicit,observer,adaptive,acre', help='Komma-gescheiden routes, bijvoorbeeld acre om alleen native ACRE te testen.')
    parser.add_argument('--resume', action='store_true', help='Hervat voltooide scenario’s uit het uitvoerbestand; onvolledige gesprekken worden opnieuw gedraaid.')
    parser.add_argument('--repeats', type=int, choices=range(1, 21), default=1)
    parser.add_argument('--output', type=Path, default=Path('results/genui_live_trials/paired.json'))
    args = parser.parse_args()
    if urlsplit(args.base_url).hostname not in {'127.0.0.1', 'localhost', '::1'}:
        parser.error('Gebruik de lokale ACRE-server.')
    routes = args.routes.split(',')
    if not routes or len(set(routes)) != len(routes) or any(r not in {'explicit', 'observer', 'adaptive', 'acre'} for r in routes):
        parser.error('Kies unieke routes: explicit,observer,adaptive,acre.')
    base = args.base_url.rstrip('/') + '/api/genui/v2/chat/live-trials'
    runs = []
    if args.resume and args.output.exists():
        saved = json.loads(args.output.read_text(encoding='utf-8'))
        if saved['observer'] != args.observer or any([r['variant'] for r in entry['trial']['results']] != routes for entry in saved['runs'] if entry.get('trial')):
            parser.error('Hervatten vereist dezelfde observer en routes.')
        runs = [entry for entry in saved['runs'] if entry.get('complete_conversation')]
    with httpx.Client(timeout=httpx.Timeout(300, connect=5), trust_env=False) as client:
        response = client.get(base + '/catalog')
        response.raise_for_status()
        catalog = response.json()
        if args.component_matrix:
            matrix(client, base, catalog, args.output)
            return
        cases = {case['id']: case for case in catalog['examples']}
        selected = list(cases) if args.cases == 'all' else args.cases.split(',') if args.cases else [c['id'] for c in catalog['examples'] if args.suite in c['suites']]
        if any(case not in cases for case in selected):
            parser.error('Onbekend scenario. Kies uit: ' + ','.join(cases))
        for repeat in range(args.repeats):
            for case_index, case_id in enumerate(selected):
                if any(entry['case_id'] == case_id and entry['repeat'] == repeat for entry in runs):
                    continue
                doc = None
                entry = {'case_id': case_id, 'repeat': repeat, 'trial': None, 'complete_conversation': False}
                runs.append(entry)
                for prompt in cases[case_id]['prompts']:
                    body = {'prompt': prompt, 'action_id': str(uuid4()), 'observer_backend': args.observer, 'order_seed': repeat + case_index, 'routes': routes}
                    if doc:
                        body.update(trial_id=doc['id'], expected_revision=doc['revision'])
                    complete = False
                    with client.stream('POST', base + '/stream', json=body) as response:
                        response.raise_for_status()
                        for line in response.iter_lines():
                            if not line.strip():
                                continue
                            event = json.loads(line)
                            if event['type'] == 'turn.done':
                                turn = event['turn']
                                print(f"{case_id} {turn['index'] + 1} {event['variant']}: {turn['status']} {turn['ui_mode']} {turn['elapsed_ms']} ms, {turn['model_calls']} calls ({turn['extra_model_calls']} extra)", flush=True)
                            if event['type'] == 'done':
                                doc, complete = event['trial'], True
                    if not complete:
                        raise RuntimeError('Onderbroken stream; eerdere proef blijft op de server opgeslagen.')
                    entry['trial'] = doc
                    assessment = client.get(base + '/runs/' + doc['id'] + '/assessment', params={'case_id': case_id})
                    assessment.raise_for_status()
                    entry['assessment'] = assessment.json()
                    # Save completed turns even if a later transport request fails.
                    save(args.output, args.observer, runs)
                entry['complete_conversation'] = True
                save(args.output, args.observer, runs)
    print(json.dumps(summary(runs), indent=2), flush=True)


def summary(runs):
    results = []
    for route in dict.fromkeys(result['variant'] for run in runs if run['trial'] for result in run['trial']['results']):
        turns = [turn for run in runs if run['trial'] for result in run['trial']['results'] if result['variant'] == route for turn in result['turns']]
        assessments = [turn for run in runs for result in run.get('assessment', {}).get('results', []) if result['variant'] == route for turn in result['turns']]
        timings = sorted(t['elapsed_ms'] for t in turns)
        numeric = [t for t in assessments if t['values_match_raw_snapshot'] is not None]
        data_ui = [t for t in turns if (t.get('ui') or {}).get('kind') == 'data' and t.get('first_ui_at_ms') is not None]
        results.append({'route': route, 'turns': len(turns), 'completed': sum(t['status'] == 'ok' for t in turns),
            'model_calls': sum(t['model_calls'] for t in turns),
            'native_verified_turns': sum(t.get('data_status') == 'VERIFIED_SUCCESS' for t in turns),
            'median_data_ui_ms': median(t['first_ui_at_ms'] for t in data_ui) if data_ui else None,
            'extra_model_calls': sum(t['extra_model_calls'] for t in turns),
            'median_turn_ms_including_errors': median(t['elapsed_ms'] for t in turns) if turns else None,
            'p95_turn_ms_including_errors': timings[ceil(.95 * len(timings)) - 1] if len(timings) >= 20 else None,
            'development_matches': sum(t['matches_development_expectation'] for t in assessments), 'development_labels': len(assessments),
            'unnecessary_ui': sum(t['unnecessary_ui'] is True for t in assessments), 'missing_ui': sum(t['missing_ui'] is True for t in assessments),
            'numeric_passed': sum(t['values_match_raw_snapshot'] for t in numeric), 'numeric_checked': len(numeric),
            'rejected_proposals': sum(t['rejected_proposals'] for t in assessments),
            'source_misses': sum(t['source_matches'] is False for t in assessments),
            'source_ready_turns': sum(bool(t.get('source', {}).get('available')) for t in turns),
            'native_runs': sum(bool(t.get('acre', {}).get('run_id')) for t in turns),
            'native_source_reads': sum(e['type'] == 'ACTION_PREPARED' and e['data']['capability'] == 'genui.uci.read' for t in turns for e in t.get('acre', {}).get('snapshot', {}).get('trace', [])),
            'native_source_verifications': sum(e['type'] == 'ACTION_PREPARED' and e['data']['capability'] == 'genui.uci.verify' for t in turns for e in t.get('acre', {}).get('snapshot', {}).get('trace', [])),
            'data_tool_calls': sum(e['type'] == 'tool.call' and e['name'] == 'get_bike_rentals' for t in turns for e in t['events']),
            'components': {c: sum(b['content']['component'] == c for t in turns if (t.get('ui') or {}).get('kind') == 'data' for b in t['ui']['spec']['blocks']) for c in ('BarChart', 'LineChart', 'DataTable', 'Metrics', 'Summary')},
            'quality_score': None, 'task_success': None})
    return results


def save(path, observer, runs):
    path.parent.mkdir(parents=True, exist_ok=True)
    report = {'created_at': datetime.now(timezone.utc).isoformat(), 'observer': observer, 'runs': runs, 'summary': summary(runs),
              'scope': 'live_end_to_end_independent_conversations', 'independent_quality_benchmark': False,
              'note': 'Echte lokale modelaanvragen. Zelf samengestelde ontwikkellabels, geen menselijke ground truth. Waarden apart getoetst aan de ruwe snapshot. Roterende routevolgorde; mogelijk warme en koude caches. p95 alleen bij minstens twintig beurten per route, beschrijvend over gemengde scenario’s.'}
    temporary = path.with_name(path.name + '.' + uuid4().hex + '.tmp')
    temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    # Windows file watchers can briefly hold a report without share-delete.
    # Retain the complete temporary file if the bounded retry is exhausted.
    for attempt in range(20):
        try:
            os.replace(temporary, path)
            break
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.1)


def matrix(client, base, catalog, path):
    rows = []
    for year in (2011, 2012):
        for profile in catalog['profiles']:
            for view in ('chart', 'line', 'table', 'both', 'metrics', 'summary', 'dashboard'):
                body = {'year': year, 'profile': profile['id'], 'view': view}
                expected_rejection = (view == 'line' and profile['id'] in ('seasons', 'workdays')) or (view == 'chart' and profile['id'] == 'users')
                response = client.post(base + '/preview', json=body)
                result = response.json()
                passed = response.status_code == 422 if expected_rejection else response.status_code == 200 and result['values_match_raw_snapshot'] is True
                rows.append({'request': body, 'expected_rejection': expected_rejection, 'http_status': response.status_code, 'passed': passed, 'result': result})
                print(f"matrix {year} {profile['id']} {view}: {'pass' if passed else 'FAIL'}", flush=True)
    report = {'created_at': datetime.now(timezone.utc).isoformat(), 'scope': 'deterministic_component_source_matrix_no_model',
              'model_calls': 0, 'passed': sum(r['passed'] for r in rows), 'total': len(rows), 'results': rows,
              'note': 'Geen UI-selectiebenchmark. Handmatige composities, echte bronberekeningen en onafhankelijke waardencontrole. Incompatibele grafieken moeten worden geweigerd.'}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    if report['passed'] != report['total']:
        raise RuntimeError('Componentmatrix bevat fouten; bekijk het rapport.')


if __name__ == '__main__':
    main()
