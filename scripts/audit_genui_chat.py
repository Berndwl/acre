"""Small real-model smoke; run against an already running local ACRE/llama setup."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

import requests


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--base', default='http://127.0.0.1:8012')
    parser.add_argument('--output', default='results/genui_chat/live_smoke.json')
    args = parser.parse_args()
    session = requests.Session()
    session.trust_env = False
    base = args.base.rstrip('/')
    provider = session.get(base + '/api/genui/v2/chat/catalog', timeout=15).json()['provider']
    records = []
    for prompt in ['Wat is fotosynthese?', 'Toon een grafiek van fietsverhuur per maand in 2011.', 'Maak een grafiek van mijn omzet.']:
        with session.post(base + '/api/genui/v2/chat/stream', json={'prompt': prompt, 'routing': 'gemma', 'hook': 'hybrid'}, stream=True, timeout=(5, 90)) as response:
            response.raise_for_status()
            response.encoding = 'utf-8'
            events = [json.loads(line) for line in response.iter_lines(decode_unicode=True) if line]
        if not events or events[-1]['type'] != 'done':
            raise RuntimeError('Onvolledige smoke-stream')
        turn = events[-1]['turn']
        native = session.get(base + f"/v1/runs/{turn['run_id']}", timeout=10)
        native.raise_for_status()
        record = {key: turn.get(key) for key in ('id', 'run_id', 'prompt', 'status', 'model', 'model_calls', 'elapsed_ms', 'first_model_event_at_ms', 'first_text_at_ms', 'error')}
        record.update(ui_mode=turn['diagnostics']['ui_mode'], first_ui_at_ms=turn['diagnostics']['first_ui_at_ms'],
            graph_nodes=len(turn['diagnostics']['graph']['nodes']), graph_edges=len(turn['diagnostics']['graph']['edges']),
            embedding_model=turn['diagnostics']['graph']['metadata'].get('embedding_model'), native_status=native.json()['status'],
            source_events=[{key: event[key] for key in ('type', 'at_ms', 'trigger_at_ms') if key in event} for event in events if event['type'] in {'tool.result', 'ui.upsert'}])
        if record['ui_mode'] == 'chart':
            replay = session.post(base + '/api/genui/v2/chat/replay', json={'turn_id': turn['id'], 'routing': 'gemma'}, timeout=90)
            replay.raise_for_status()
            record['replay'] = {key: value for key, value in replay.json().items() if key != 'results'}
            record['replay']['results'] = [{key: value for key, value in row.items() if key != 'diagnostics'} for row in replay.json()['results']]
        records.append(record)
        print(json.dumps(record, ensure_ascii=True), flush=True)
    result = {'at': datetime.now(timezone.utc).isoformat(), 'provider': provider, 'records': records,
              'independent_quality_benchmark': False, 'note': 'Three local smoke requests; no latency distribution. Server may be warm and queries cached. No browser-paint measurement.'}
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    main()
