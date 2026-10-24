"""Replay evaluation; fixture clocks are illustrative, not latency measurements."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from acre.reference_app.edge.chat_replay import CASES, compare, fixture


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--routing', choices=['rules', 'gemma'], default='rules')
    parser.add_argument('--output', default='results/genui_chat/replay.json')
    args = parser.parse_args()
    cases = [{'id': case['id'], **compare(fixture(case['id']), routing=args.routing)} for case in CASES]
    summary = {hook: {'matches': sum(row['matches_annotation'] is True for case in cases for row in case['results'] if row['hook'] == hook), 'cases': len(cases)} for hook in ['input', 'output', 'tools', 'hybrid', 'final']}
    result = {'at': datetime.now(timezone.utc).isoformat(), 'routing': args.routing, 'source': 'curated_fixtures',
              'independent_quality_benchmark': False, 'timing_note': 'Fixture event clocks are illustrative; projection_compute_ms measures actual policy/graph/ACRE projection work.', 'summary': summary, 'cases': cases}
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'output': str(path), 'summary': summary}))


if __name__ == '__main__':
    main()
