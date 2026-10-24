"""Expanded live presentation vocabulary; every displayed value is server-derived."""
import hashlib
import json
import time
from typing import Literal

from pydantic import Field, model_validator

from .contracts import Contract, Block, UISpec, DataPlan
from .datasets import execute, materialize
from .live_sources import verify_source
from .chat_provider import ChatProviderError
from .ui_experiments import InvalidPresentation
from acre.structured_semantics.canonical_graph import CanonicalSemanticGraph, SemanticNode, SemanticNodeType as NT, SemanticRelationType as RT, ProvenanceType


View = Literal['text', 'chart', 'table', 'both', 'line', 'metrics', 'summary', 'dashboard']
COMPONENTS = ['BarChart', 'LineChart', 'DataTable', 'Metrics', 'Summary']
PATTERNS = [
    {'id': 'text', 'description': 'Only text. A definition, acknowledgement, thanks, unrelated explanation, or an explicit request for no UI.'},
    {'id': 'chart', 'description': 'A bar chart compares a single numerical measure across groups or months. Staafdiagram, balken, categorieën vergelijken.'},
    {'id': 'line', 'description': 'A line chart shows one or more numerical series over time. Lijngrafiek, curves, tijdreeks, verloop, casual en registered vergelijken.'},
    {'id': 'table', 'description': 'A searchable sortable table shows precise source values per row. Tabel, exacte waarden, doorzoeken en opzoeken.'},
    {'id': 'both', 'description': 'A chart and the exact data table together, a pattern and its individual values. Grafiek en tabel samen.'},
    {'id': 'metrics', 'description': 'KPI cards with aggregated totals or averages for the selected year. Kerncijfers, totaal, kpi, getalkaarten, gemiddelde.'},
    {'id': 'summary', 'description': 'A source-derived summary card describing extrema and number of groups, no new facts. Samenvattingskaart, samenvatting, hoogste en laagste groep.'},
    {'id': 'dashboard', 'description': 'A dashboard combines KPI metric cards, a chart and a searchable table. Dashboard, overzicht met kerncijfers, grafiek en onderliggende data.'},
    {'id': 'clarify', 'description': 'Ask for missing data or year. The requested metric or period is unavailable. Ontbrekende bron, eerst verduidelijken.'},
]


class LivePresentation(Contract):
    mode: Literal['text', 'clarify', 'data']
    layout: Literal['stack', 'grid']
    components: list[Literal['BarChart', 'LineChart', 'DataTable', 'Metrics', 'Summary']] = Field(max_length=3)
    question: str = Field(max_length=240)

    @model_validator(mode='after')
    def coherent(self):
        if len(set(self.components)) != len(self.components):
            raise ValueError('Dubbele componenten zijn niet toegestaan.')
        if self.mode == 'data' and (not self.components or self.question):
            raise ValueError('Data vereist componenten, zonder vraag.')
        if self.mode != 'data' and self.components:
            raise ValueError('Alleen data mag componenten bevatten.')
        if (self.mode == 'clarify') != bool(self.question.strip()):
            raise ValueError('Alleen verduidelijking vereist een vraag.')
        return self


def intent(mode, source=None):
    temporal = not source or not source.get('available') or source['columns'][0]['type'] == 'temporal'
    multi = source and source.get('available') and len(source['columns']) > 2
    chart = 'LineChart' if multi and temporal else 'BarChart'
    components = {'chart': ['BarChart'], 'line': ['LineChart'], 'table': ['DataTable'], 'both': [chart, 'DataTable'],
        'metrics': ['Metrics'], 'summary': ['Summary'], 'dashboard': ['Metrics', 'LineChart' if temporal else 'BarChart', 'DataTable']}.get(mode, [])
    return LivePresentation(mode=mode if mode in ('text', 'clarify') else 'data', layout='grid' if len(components) > 1 else 'stack', components=components,
        question='Welke brongegevens en welk jaar wil je gebruiken?' if mode == 'clarify' else '')


def mode_of(proposal):
    if proposal.mode != 'data':
        return proposal.mode
    components = set(proposal.components)
    if components == {'Metrics', 'LineChart', 'DataTable'} or components == {'Metrics', 'BarChart', 'DataTable'}:
        return 'dashboard'
    if components in ({'LineChart', 'DataTable'}, {'BarChart', 'DataTable'}):
        return 'both'
    if len(components) == 1:
        return {'BarChart': 'chart', 'LineChart': 'line', 'DataTable': 'table', 'Metrics': 'metrics', 'Summary': 'summary'}[proposal.components[0]]
    return 'composition'


def selection_context(bundle):
    source = bundle['neutral']
    return {'latest_user_request': bundle['prompt'], 'history': bundle['history'],
        'source': {'available': source['available'], 'profile': source.get('profile'), 'columns': source['columns'],
                   'unit': source.get('binding', {}).get('unit') if source.get('binding') else None, 'row_count': len(source['rows'])}}


def presentation_schema():
    branches = []
    for mode in ('text', 'clarify', 'data'):
        branch = LivePresentation.model_json_schema()
        branch['properties']['mode'] = {'type': 'string', 'enum': [mode]}
        branch['properties']['components'].update(minItems=1 if mode == 'data' else 0, maxItems=3 if mode == 'data' else 0, uniqueItems=True)
        branch['properties']['question'] = {'type': 'string', 'minLength': 1, 'maxLength': 240} if mode == 'clarify' else {'type': 'string', 'enum': ['']}
        branches.append(branch)
    return {'anyOf': branches}


def select_gemma(bundle, manager=None):
    if manager is None:
        from .engine import ENGINE
        manager = ENGINE.embeddings()
    from acre.developer_platform.embeddings import provider_namespace
    query = manager.embed_many([json.dumps(selection_context(bundle), ensure_ascii=False)], 'QUERY')[0]
    docs = manager.embed_many([p['description'] for p in PATTERNS], 'DOCUMENT')
    rankings = sorted([{'id': p['id'], 'score': round(sum(a * b for a, b in zip(query.vector, d.vector)), 6)} for p, d in zip(PATTERNS, docs)], key=lambda r: (-r['score'], r['id']))
    return intent(rankings[0]['id'], bundle['neutral']), {'rankings': rankings, 'namespace': provider_namespace(manager.provider),
        'score_kind': 'cosine_similarity_not_probability', 'embedding_dimensions': manager.dimensions,
        'embedding_cache_hits': sum(c.provenance == 'CACHE_HIT' for c in [query, *docs]), 'embedding_contexts': len(docs) + 1,
        'trained_classifier': False, 'calibrated': False}


async def select_llm(bundle, provider):
    schema = presentation_schema()
    system = '''Kies de nuttigste presentatie van de gegeven bron voor het laatste verzoek. Antwoord alleen met JSON: mode, layout, components, question.
Toegestaan: BarChart (één meetwaarde), LineChart (tijdreeksen, ook meerdere meetwaarden), DataTable, Metrics (kerncijfers), Summary (brongebonden samenvattingskaart).
Een dashboard combineert Metrics, een passende grafiek en DataTable. Gebruik geen LineChart voor categorieën. Geen datacomponenten zonder beschikbare bron.
Bij bedankjes, kennisvragen of expliciet alleen tekst: mode text, components [], question "". Vraag alleen noodzakelijke ontbrekende gegevens bij clarify.
Bij data: mode data, één tot drie componentnamen, question "". Je genereert nooit cijfers, code of inhoud van componenten.'''
    messages = [{'role': 'system', 'content': system}, {'role': 'user', 'content': json.dumps(selection_context(bundle), ensure_ascii=False)}]
    started, generated, finish, usage, first = time.perf_counter(), '', None, None, None
    async for event in provider.stream(messages, [], 384, tool_choice='none', include_usage=True,
            response_format={'type': 'json_schema', 'json_schema': {'name': 'acre_live_presentation', 'strict': True, 'schema': schema}}):
        if event['kind'] == 'usage':
            usage = event['usage']
        elif event['kind'] == 'text':
            if first is None:
                first = round((time.perf_counter() - started) * 1000, 2)
            generated += event['text']
            if len(generated) > 8192:
                raise ChatProviderError('Te grote UI-specificatie.')
        elif event['kind'] == 'tool_delta':
            raise ChatProviderError('Onverwachte toolcall in UI-selector.')
        elif event['kind'] == 'finish':
            finish = event['reason']
    details = {'generated_text': generated, 'finish_reason': finish, 'token_usage': usage, 'first_model_event_ms': first,
        'prompt_fingerprint': hashlib.sha256(json.dumps({'system': system, 'schema': schema}, sort_keys=True).encode()).hexdigest(), 'wire_format': 'json_schema_constrained_text'}
    try:
        if finish != 'stop':
            raise ValueError('Afgekapt antwoord.')
        return LivePresentation.model_validate(json.loads(generated)), details
    except ValueError as exc:
        raise InvalidPresentation('Ongeldige of onvolledige live UI-specificatie.', details) from exc


def project(proposal, source, prompt, details, decisions=None):
    proposal = LivePresentation.model_validate(proposal.model_dump())
    if proposal.mode == 'data':
        binding = verify_source(source)
        measures = binding.plan.measures
        if 'LineChart' in proposal.components and source['columns'][0]['type'] != 'temporal':
            raise ValueError('Een lijngrafiek vereist een temporele bron.')
        if 'BarChart' in proposal.components and len(measures) != 1:
            raise ValueError('Meerdere meetwaarden vereisen een lijngrafiek of tabel.')
        blocks = []
        for component in proposal.components:
            values = source['rows']
            block_binding = binding
            if component == 'DataTable':
                content = {'component': component, 'columns': [c['label'] for c in source['columns']], 'rows': [[r['label'], *[format(r[m.column], '.15g') for m in measures]] for r in values]}
            elif component == 'BarChart':
                content = {'component': component, 'items': [{'label': r['label'], 'value': r[measures[0].column]} for r in values]}
            elif component == 'LineChart':
                content = {'component': component, 'unit': binding.unit, 'series': [{'label': c['label'], 'items': [{'label': r['label'], 'value': r[c['name']]} for r in values]} for c in source['columns'][1:]]}
            elif component == 'Metrics':
                plan = DataPlan.model_validate({**binding.plan.model_dump(), 'group_by': None})
                block = materialize(Block(id='metrics', title='Kerncijfers', source='input', content={'component': 'Metrics', 'items': [{'label': 'bron', 'value': ''}]}), plan)
                content, block_binding = block.content.model_dump(), block.binding
            else:
                fragments = []
                for column in source['columns'][1:]:
                    low, high = min(values, key=lambda r: r[column['name']]), max(values, key=lambda r: r[column['name']])
                    fragments.append(f"{column['label']}: laagste {low['label']} ({format(low[column['name']], '.15g')}), hoogste {high['label']} ({format(high[column['name']], '.15g')}).")
                content = {'component': 'Summary', 'text': f"{len(values)} groepen · {binding.unit}. " + ' '.join(fragments)}
            blocks.append(Block(id='live-' + component.lower(), title='Kerncijfers' if component == 'Metrics' else source.get('title', 'Fietsverhuur per maand'), source='dataset', content=content, binding=block_binding))
        ui = {'id': 'live', 'kind': 'data', 'mode': mode_of(proposal), 'spec': UISpec(layout=proposal.layout, blocks=blocks).model_dump(), 'provenance': source['provenance']}
    else:
        ui = {'id': 'live', 'kind': 'clarify', 'mode': 'clarify', 'question': proposal.question, 'provenance': 'MODEL_PROPOSAL'} if proposal.mode == 'clarify' else None
    from src.acre.public_api.contracts import Candidate, CandidateType, DecisionContext, EvidenceFact, PublicStatus
    if decisions is None:
        from src.acre.public_api.engine import PUBLIC_DECISION_ENGINE
        decisions = PUBLIC_DECISION_ENGINE
    mode = mode_of(proposal)
    decision = decisions.decide(DecisionContext(goal=prompt, state=[EvidenceFact(key='source_ready', value=source['available'], status=PublicStatus.OBSERVED, provenance=source['provenance'])],
        options=[Candidate(id=mode, type=CandidateType.ASK_USER if mode == 'clarify' else CandidateType.ANSWER)], metadata={'user_input_required': mode == 'clarify', 'answer_available': mode != 'clarify'})).model_dump(mode='json')
    graph = CanonicalSemanticGraph(query=prompt, metadata={'scope': 'live_presentation_v2', 'source_id': source['source_id']})
    for id, kind, value in [('source', NT.FILE, source['source_id']), ('proposal', NT.CONCEPT, proposal.model_dump()), ('decision', NT.DECISION, decision['selected'])]:
        graph.add_node(SemanticNode(id=id, node_type=kind, value=value, confidence=0.0, provenance=ProvenanceType.MACHINE_PROPOSAL))
    graph.add_edge('proposal', RT.REFERS_TO, 'source', provenance=source['provenance'])
    graph.add_edge('proposal', RT.RENDERED_AS, 'decision', provenance='ACRE_ELIGIBILITY_GATE')
    for row in details.get('rankings', []):
        id = 'pattern-' + row['id']
        graph.add_node(SemanticNode(id=id, node_type=NT.CONCEPT, value=row, confidence=0.0, provenance=ProvenanceType.MACHINE_PROPOSAL))
        graph.add_edge('proposal', RT.SEMANTICALLY_SIMILAR, id, confidence=0.0, provenance='EMBEDDING_SIMILARITY', attributes={'cosine_similarity': row['score'], 'not_evidence_or_equivalence': True})
    return ui, {'decision': decision, 'graph': graph.to_dict(), 'eligibility_only_not_a_learned_policy': True, 'source_values_verified': proposal.mode == 'data'}
