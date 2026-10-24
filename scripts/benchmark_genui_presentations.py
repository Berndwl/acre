"""Paired local presentation study; upstream data/tool costs are excluded."""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
from statistics import median

import requests


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--base', default='http://127.0.0.1:8012')
    parser.add_argument('--cases', default='all', help='all or comma-separated scenario IDs')
    parser.add_argument('--repeats', type=int, default=1)
    parser.add_argument('--skip-llm', action='store_true')
    parser.add_argument('--explicit-view', choices=['table', 'chart'], default='table')
    parser.add_argument('--output', default='results/genui_presentations/paired.json')
    args = parser.parse_args()
    if not 1 <= args.repeats <= 20:
        parser.error('--repeats must be between 1 and 20')
    client = requests.Session()
    client.trust_env = False
    root = args.base.rstrip('/') + '/api/genui/v2/chat/experiments'
    catalog = client.get(root + '/catalog', timeout=15)
    catalog.raise_for_status()
    cases = catalog.json()['cases']
    if args.cases != 'all':
        wanted = args.cases.split(',')
        cases = [case for case in cases if case['id'] in wanted]
        if {case['id'] for case in cases} != set(wanted):
            parser.error('Unknown scenario ID')
    runs = []
    for repeat in range(args.repeats):
        for i, case in enumerate(cases):
            response = client.post(root + '/compare', json={'case_id': case['id'], 'explicit_view': args.explicit_view, 'include_llm': not args.skip_llm, 'seed': repeat + i}, timeout=(5, 120))
            response.raise_for_status()
            result = response.json()
            runs.append(result)
            print(json.dumps({'repeat': repeat, 'case': case['id'], 'results': [{k: row.get(k) for k in ('variant', 'status', 'ui_mode', 'wall_ms', 'matches_annotation')} for row in result['results']]}), flush=True)
    summary = {}
    for variant in ('explicit', 'rules', 'gemma', 'llm'):
        rows = [row for run in runs for row in run['results'] if row['variant'] == variant and row['status'] != 'skipped']
        times = sorted(row['wall_ms'] for row in rows)
        summary[variant] = {'samples': len(rows), 'matches': sum(row['matches_annotation'] is True for row in rows),
            'valid': sum(row['status'] == 'ok' for row in rows), 'errors_or_rejections': sum(row['status'] != 'ok' for row in rows),
            'p50_ms': median(times) if times else None, 'p95_ms': times[min(len(times) - 1, math.ceil(.95 * len(times)) - 1)] if len(times) >= 20 else None,
            'p95_note': 'Not reported below 20 samples; scenarios are heterogeneous.',
            'new_model_calls': sum(row['model_calls'] for row in rows)}
    result = {'at': datetime.now(timezone.utc).isoformat(), 'scope': 'presentation_only_after_source_ready', 'independent_quality_benchmark': False,
        'note': 'Curated development cases, rotating variant order. Model and embedding caches may be warm; cache metadata is retained. No browser paint or human task-duration measurements. A reuses a fixed source UI and excludes upstream choices. Error costs remain in latency summaries.',
        'configuration': vars(args), 'summary': summary, 'runs': runs}
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'output': str(path), 'summary': summary}), flush=True)


if __name__ == '__main__':
    main()
