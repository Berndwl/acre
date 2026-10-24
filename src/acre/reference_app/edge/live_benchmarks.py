"""Independent display-value checks against raw snapshot rows, not the UI projector."""
from math import isclose
from statistics import mean

from .datasets import dataset
from .live_scenarios import EXAMPLES, VERSION


def check_values(turn):
    ui = turn.get('ui')
    if not ui or ui['kind'] != 'data':
        return None
    source = turn['source']
    if not source['available']:
        return False
    # Re-aggregate raw records without execute/materialize/project. This catches
    # both UI serialization errors and incorrect source aggregation/units.
    groups = {}
    plan = source['binding']['plan']
    rows = dataset()['rows']
    for f in plan['filters']:
        operations = {'gte': lambda a, b: a >= b, 'lte': lambda a, b: a <= b, 'eq': lambda a, b: a == b, 'ne': lambda a, b: a != b}
        rows = [r for r in rows if operations[f['operator']](r[f['column']], f['value'])]
    for row in rows:
        label = str(row[plan['group_by']]) if plan['group_by'] else 'Totaal'
        if plan['group_by'] == 'dteday':
            label = label[:{'day': 10, 'month': 7, 'year': 4}[plan['time_grain']]]
        groups.setdefault(label, []).append(row)
    aggregate = {'sum': sum, 'mean': mean, 'min': min, 'max': max, 'count': len}
    expected = [{'label': label, **{m['column']: float(aggregate[m['aggregate']]([r[m['column']] for r in values])) for m in plan['measures']}} for label, values in sorted(groups.items())]
    if source['rows'] != expected:
        return False
    def near(a, b):
        return isclose(float(a), float(b), rel_tol=1e-12, abs_tol=1e-12)
    try:
        for block in ui['spec']['blocks']:
            content = block['content']
            component = content['component']
            if block['source'] != 'dataset' or block['binding']['dataset_version'] != source['binding']['dataset_version']:
                return False
            if component != 'Metrics' and block['binding'] != source['binding']:
                return False
            if component == 'DataTable':
                values = [[r['label'], *[r[m['column']] for m in plan['measures']]] for r in expected]
                if len(content['rows']) != len(values) or any(len(a) != len(b) or a[0] != b[0] or any(not near(x, y) for x, y in zip(a[1:], b[1:])) for a, b in zip(content['rows'], values)):
                    return False
            elif component == 'BarChart':
                if len(plan['measures']) != 1 or len(content['items']) != len(expected) or any(a['label'] != b['label'] or not near(a['value'], b[plan['measures'][0]['column']]) for a, b in zip(content['items'], expected)):
                    return False
            elif component == 'LineChart':
                if content['unit'] != source['binding']['unit'] or len(content['series']) != len(plan['measures']):
                    return False
                for series, measure in zip(content['series'], plan['measures']):
                    if len(series['items']) != len(expected) or any(a['label'] != b['label'] or not near(a['value'], b[measure['column']]) for a, b in zip(series['items'], expected)):
                        return False
            elif component == 'Metrics':
                if len(content['items']) != len(plan['measures']):
                    return False
                for item, measure in zip(content['items'], plan['measures']):
                    value = aggregate[measure['aggregate']]([r[measure['column']] for r in rows])
                    if not near(item['value'], value):
                        return False
            elif component == 'Summary':
                for measure in plan['measures']:
                    low, high = min(expected, key=lambda r: r[measure['column']]), max(expected, key=lambda r: r[measure['column']])
                    if any(str(value) not in content['text'] for value in (low['label'], high['label'], format(low[measure['column']], '.15g'), format(high[measure['column']], '.15g'))):
                        return False
            else:
                return False
    except (KeyError, ValueError, TypeError, IndexError):
        return False
    return True


def assess(doc, case_id=None):
    candidates = [c for c in EXAMPLES if (not case_id or c['id'] == case_id) and c['prompts'][:len(doc['prompts'])] == doc['prompts']]
    if len(candidates) != 1:
        return {'matched': False, 'note': 'De vragen komen niet eenduidig overeen met dit scenario. Vrije gesprekken hebben geen automatisch ontwikkellabel.'}
    case = candidates[0]
    results = []
    for result in doc['results']:
        turns = []
        for turn in result['turns']:
            index = turn['index']
            expected = case['expected'][index]
            required_source = case['sources'][index]
            current_source = turn.get('source') or {}
            source_matches = (current_source.get('available') and all(current_source.get(k) == v for k, v in required_source.items())) if required_source else None
            values = check_values(turn)
            mode = turn.get('ui_mode', 'text')
            matches = turn['status'] == 'ok' and mode in expected and source_matches is not False and values is not False
            turns.append({'index': index, 'expected': expected, 'actual': mode, 'matches_development_expectation': matches,
                'source_matches': source_matches, 'values_match_raw_snapshot': values, 'status': turn['status'],
                'unnecessary_ui': mode != 'text' if expected == ['text'] else None,
                'missing_ui': mode == 'text' if 'text' not in expected and 'clarify' not in expected else None,
                'rejected_proposals': len(turn.get('rejections', [])), 'observer_abstained': turn.get('observer_abstained'),
                'note': 'Een geweigerd ongeldig voorstel telt niet als een correcte beantwoording.' if turn.get('rejections') and mode == 'text' else None})
            if turn.get('rejections') and mode == 'text':
                turns[-1]['matches_development_expectation'] = False
        results.append({'variant': result['variant'], 'turns': turns, 'matched': sum(t['matches_development_expectation'] for t in turns), 'total': len(turns)})
    return {'matched': True, 'case_id': case['id'], 'scenario_version': VERSION, 'category': case['category'], 'results': results,
            'independent_quality_benchmark': False, 'note': 'Zelf samengestelde ontwikkelverwachtingen; geen onafhankelijk menselijk oordeel. Waardencontrole herberekent de ruwe UCI-snapshot zonder de UI-projector.'}
