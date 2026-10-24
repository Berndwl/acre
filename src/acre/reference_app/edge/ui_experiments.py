"""Paired presentation experiments on a frozen source, without UI-label leakage."""
import asyncio
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import re
import time
from typing import Literal
from uuid import uuid4, UUID

from pydantic import Field, model_validator

from .contracts import Contract, Block, BarChart, DataTable, DataBinding, UISpec, Measure
from .chat_policy import execute_tool
from .chat_provider import LocalChatProvider, ChatProviderError
from .datasets import execute
from acre.structured_semantics.canonical_graph import CanonicalSemanticGraph, SemanticNode, SemanticNodeType as NT, SemanticRelationType as RT, ProvenanceType


VARIANTS = [
    {'id': 'explicit', 'title': 'A · Vaste tool-UI', 'description': 'Bestaande toolweergave, zonder nieuwe selectie. Eerdere tool-/modelkosten vallen buiten deze meting.'},
    {'id': 'rules', 'title': 'B · Neutrale data + regels', 'description': 'De laatste vraag, context en datastructuur bepalen de weergave.'},
    {'id': 'gemma', 'title': 'C · Neutrale data + Gemma', 'description': 'Gemma rangschikt patronen; de hoogste keuze bepaalt werkelijk de presentatie.'},
    {'id': 'llm', 'title': 'D · Model maakt UI-specificatie', 'description': 'Eén nieuwe lokale modelaanvraag maakt een begrensde compositie met databinding.'},
]

PATTERNS = [
    {'id': 'text', 'description': 'Plain text only. Explanation, definition, greeting, thanks, or unrelated question. Available data does not make a UI necessary. Alleen tekst, uitleg, begroeting of bedankt.'},
    {'id': 'chart', 'description': 'Show how existing numerical observations change over time, a trend or seasonal pattern. A chart needs available source records. Grafiek, verloop, ontwikkeling of seizoenspatroon.'},
    {'id': 'table', 'description': 'Inspect exact individual values or compare rows in existing data. Searchable sortable table for looking up a specific month. Exacte getallen, opzoeken, doorzoeken, tabel.'},
    {'id': 'both', 'description': 'Show a chart and a table together: investigate a trend and inspect exact underlying values side by side. Grafiek en tabel samen, patroon en precieze waarden.'},
    {'id': 'clarify', 'description': 'Ask for missing source data or a required preference. The user wants a result that available source data cannot support. Brondata ontbreken, eerst gerichte verduidelijking vragen.'},
]

CASES = [
    {'id': 'trend', 'title': 'Trend tonen', 'prompt': 'Toon de ontwikkeling van de fietsverhuur per maand in 2011 als grafiek.', 'data': True, 'accepted': ['chart']},
    {'id': 'exact', 'title': 'Exacte maandwaarden', 'prompt': 'Ik wil de exacte maandwaarden van de fietsverhuur in een doorzoekbare tabel controleren.', 'data': True, 'accepted': ['table']},
    {'id': 'implicit_trend', 'title': 'Trend zonder componentnaam', 'prompt': 'Hoe verandert de fietsverhuur door het jaar heen? Maak het seizoenspatroon zichtbaar.', 'data': True, 'accepted': ['chart']},
    {'id': 'lookup', 'title': 'Een getal opzoeken', 'prompt': 'Ik wil het exacte getal voor september opzoeken tussen de maandwaarden.', 'data': True, 'accepted': ['table']},
    {'id': 'both', 'title': 'Patroon én exacte cijfers', 'prompt': 'Toon een grafiek en een tabel samen: ik wil het patroon én de exacte maandwaarden zien.', 'data': True, 'accepted': ['both']},
    {'id': 'knowledge', 'title': 'Andere vraag bij beschikbare data', 'prompt': 'Wat is fotosynthese?', 'data': True, 'accepted': ['text']},
    {'id': 'thanks', 'title': 'Bedankje na analyse', 'prompt': 'Bedankt, dat was alles.', 'history': [{'role': 'user', 'content': 'Laat de fietsverhuur zien.'}, {'role': 'assistant', 'content': 'De maandcijfers zijn beschikbaar.'}], 'data': True, 'accepted': ['text']},
    {'id': 'text_only', 'title': 'Expliciet geen interface', 'prompt': 'Leg in tekst uit wat fietsverhuur betekent. Geen UI, geen grafiek of tabel.', 'data': True, 'accepted': ['text']},
    {'id': 'missing', 'title': 'Omzetbron ontbreekt', 'prompt': 'Maak een grafiek van mijn omzet per maand.', 'data': False, 'accepted': ['clarify']},
    {'id': 'missing_knowledge', 'title': 'Uitleg zonder databron', 'prompt': 'Wat is een tijdreeks?', 'data': False, 'accepted': ['text']},
    {'id': 'followup', 'title': 'Vervolg met gesprekscontext', 'prompt': 'Zet die nu in een tabel zodat ik ze kan doorzoeken.', 'history': [{'role': 'user', 'content': 'Toon fietsverhuur in 2011.'}, {'role': 'assistant', 'content': 'De maandcijfers zijn beschikbaar.'}], 'data': True, 'accepted': ['table']},
    {'id': 'open', 'title': 'Vrije verkenning · meerdere geldige UI’s', 'prompt': 'Laat me de maandcijfers van de fietsverhuur bekijken.', 'data': True, 'accepted': ['chart', 'table', 'both']},
]


class ExperimentRequest(Contract):
    case_id: str | None = Field(default=None, max_length=80)
    turn_id: UUID | None = Field(default=None, strict=False)
    prompt: str | None = Field(default=None, min_length=1, max_length=2000)
    explicit_view: Literal['chart', 'table'] = 'table'
    include_llm: bool = True
    seed: int = Field(default=0, ge=0, le=100000)

    @model_validator(mode='after')
    def one_source(self):
        if (self.case_id is None) == (self.turn_id is None):
            raise ValueError('Kies één scenario of één opgeslagen chatbeurt.')
        if self.prompt is not None and not self.prompt.strip():
            raise ValueError('De alternatieve opdracht mag niet leeg zijn.')
        return self


class Presentation(Contract):
    mode: Literal['text', 'clarify', 'data']
    layout: Literal['stack', 'grid']
    components: list[Literal['BarChart', 'DataTable']] = Field(max_length=2)
    question: str = Field(max_length=240, description='Alleen bij mode clarify een vraag. Voor mode data of text moet deze waarde exact de lege string zijn: "".')

    @model_validator(mode='after')
    def coherent(self):
        if len(set(self.components)) != len(self.components):
            raise ValueError('Componenten mogen niet dubbel voorkomen.')
        if self.mode == 'data' and (not self.components or self.question):
            raise ValueError('Data vereist componenten en geen vraag.')
        if self.mode != 'data' and self.components:
            raise ValueError('Alleen dataweergaven mogen databindingen bevatten.')
        if (self.mode == 'clarify') != bool(self.question.strip()):
            raise ValueError('Alleen een verduidelijking vereist een vraag.')
        return self


def intent(mode):
    return Presentation(mode='data' if mode in {'chart', 'table', 'both'} else mode, layout='grid' if mode == 'both' else 'stack',
        components={'chart': ['BarChart'], 'table': ['DataTable'], 'both': ['BarChart', 'DataTable']}.get(mode, []),
        question='Welke brongegevens wil je gebruiken? Plak de waarden met hun periode.' if mode == 'clarify' else '')


def mode_of(presentation):
    if presentation.mode != 'data':
        return presentation.mode
    return 'both' if len(presentation.components) == 2 else 'chart' if presentation.components[0] == 'BarChart' else 'table'


class InvalidPresentation(ValueError):
    def __init__(self, message, details):
        super().__init__(message)
        self.details = details


def neutralize(block=None):
    """Reconstruct and verify source rows once; never pass a legacy UI to selectors."""
    if block is None:
        value = {'available': False, 'columns': [], 'rows': [], 'binding': None, 'provenance': 'NO_SOURCE_DATA'}
    else:
        original = Block.model_validate(block)
        if original.source != 'dataset' or original.binding is None:
            raise ValueError('Alleen geregistreerde datasetresultaten zijn bruikbaar voor deze proef.')
        result, binding = execute(original.binding.plan)
        if binding != original.binding:
            raise ValueError('De vastgelegde bronversie of resultaathash wijkt af.')
        value = {'available': True, 'columns': [{'name': 'label', 'label': 'Periode', 'type': 'temporal'}, {'name': 'cnt', 'label': 'Verhuur', 'type': 'number'}],
                 'rows': result['rows'], 'binding': binding.model_dump(), 'provenance': 'SERVER_DATASET_EXECUTOR'}
        if (original.binding.plan.measures != [Measure(column='cnt', aggregate='sum')]
                or original.binding.plan.group_by != 'dteday' or original.binding.plan.time_grain != 'month'):
            raise ValueError('Deze presentatieproef ondersteunt alleen de maandtotalen van fietsverhuur.')
    value['source_id'] = hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()
    return value


def prepare(request, turn=None):
    if request.turn_id is not None:
        if not turn or turn.get('status') not in {'completed', 'waiting_for_user', 'answered'}:
            raise ValueError('Gebruik een afgeronde of wachtende chatbeurt.')
        block = next((e['result']['block'] for e in reversed(turn['events']) if e['type'] == 'tool.result' and e['result'].get('block')), None)
        legacy = deepcopy(turn.get('ui'))
        prompt, history = turn['prompt'], turn.get('history', [])
        accepted, source = None, 'recorded_chat_turn'
    else:
        case = next((case for case in CASES if case['id'] == request.case_id), None)
        if not case:
            raise KeyError(request.case_id)
        # Fixed template chosen by experiment configuration, never by the annotation.
        block = execute_tool('get_bike_rentals', {'year': 2011, 'view': request.explicit_view})['block'] if case['data'] else None
        legacy = {'kind': 'data', 'spec': {'blocks': [block]}} if block else None
        prompt, history = case['prompt'], case.get('history', [])
        accepted, source = case['accepted'], 'curated_development_case'
    if request.prompt is not None:
        prompt, accepted = request.prompt, None
    neutral = neutralize(block)
    return {'prompt': prompt, 'history': history, 'neutral': neutral, 'explicit_ui': legacy, 'accepted': accepted, 'source': source}


def selection_context(bundle):
    source = bundle['neutral']
    # No expected modes, existing component or old assistant answer are included.
    return {'latest_user_request': bundle['prompt'], 'history': bundle['history'],
            'source': {'available': source['available'], 'columns': source['columns'], 'row_count': len(source['rows'])}}


def presentation_schema():
    """Express mode-dependent constraints to the decoder, not just the validator."""
    branches = []
    for mode in ('text', 'clarify', 'data'):
        branch = Presentation.model_json_schema()
        branch['properties']['mode'] = {'type': 'string', 'enum': [mode]}
        if mode == 'data':
            branch['properties']['components'].update(minItems=1, uniqueItems=True)
            branch['properties']['question'] = {'type': 'string', 'enum': ['']}
        else:
            branch['properties']['layout'] = {'type': 'string', 'enum': ['stack']}
            branch['properties']['components'].update(maxItems=0)
            branch['properties']['question'] = {'type': 'string', 'minLength': 1, 'maxLength': 240} if mode == 'clarify' else {'type': 'string', 'enum': ['']}
        branches.append(branch)
    return {'anyOf': branches}


def select_rules(bundle):
    text = bundle['prompt'].lower()
    if re.search(r'\b(geen ui|no ui|alleen tekst|text only|zonder grafiek|geen grafiek|bedankt|dank je|thank you)\b', text):
        return intent('text')
    if re.match(r'\s*(wat is|what is|leg .*uit wat)\b', text):
        return intent('text')
    requested = bool(re.search(r'grafiek|chart|tabel|table|omzet|maand|trend|patroon|cijfer|getal|waarde|verhuur|bron', text))
    if not bundle['neutral']['available']:
        return intent('clarify' if requested else 'text')
    if re.search(r'grafiek|chart', text) and re.search(r'tabel|table', text):
        return intent('both')
    if re.search(r'tabel|table|exact|precies|opzoek|doorzoek', text):
        return intent('table')
    if requested:
        return intent('chart')
    return intent('text')


def select_gemma(bundle, manager=None):
    if manager is None:
        from .engine import ENGINE
        manager = ENGINE.embeddings()
    from acre.developer_platform.embeddings import provider_namespace
    context = selection_context(bundle)
    query = json.dumps(context, ensure_ascii=False)
    query_context = manager.embed_many([query], 'QUERY')[0]
    documents = manager.embed_many([p['description'] for p in PATTERNS], 'DOCUMENT')
    rankings = sorted([{'id': p['id'], 'score': round(sum(a * b for a, b in zip(query_context.vector, d.vector)), 6)} for p, d in zip(PATTERNS, documents)], key=lambda row: (-row['score'], row['id']))
    return intent(rankings[0]['id']), {'rankings': rankings, 'score_kind': 'cosine_similarity_not_probability',
        'namespace': provider_namespace(manager.provider), 'embedding_dimensions': manager.dimensions,
        'embedding_cache_hits': sum(c.provenance == 'CACHE_HIT' for c in [query_context, *documents]), 'embedding_contexts': len(documents) + 1,
        'trained_classifier': False, 'calibrated': False}


async def select_llm(bundle, provider=None, disconnected=None):
    provider = provider or LocalChatProvider()
    schema = presentation_schema()
    messages = [{'role': 'system', 'content': 'Kies de nuttigste presentatie voor het laatste gebruikersverzoek. Retourneer exact één JSON-object met mode, layout, components en question. Gebruik geen tools of proza. Beschikbare data verplichten niet tot UI. Gebruik uitsluitend BarChart en DataTable met impliciete binding naar de gegeven bron. Een grafiek of tabel vereist beschikbare brondata. Bij uitleg of een bedankje: {"mode":"text","layout":"stack","components":[],"question":""}. Als benodigde meetdata ontbreken: {"mode":"clarify","layout":"stack","components":[],"question":"Welke meetgegevens wil je gebruiken?"}. Bij een dataweergave is mode data, bevat components één of twee componentnamen en is question exact "". Je genereert geen meetwaarden of code.'},
                {'role': 'user', 'content': json.dumps(selection_context(bundle), ensure_ascii=False)}]
    prompt_fingerprint = hashlib.sha256(json.dumps({'system': messages[0]['content'], 'schema': schema}, sort_keys=True).encode()).hexdigest()
    finish, first_event, usage, generated_text = None, None, None, ''
    started = time.perf_counter()
    async for event in provider.stream(messages, [], 384, tool_choice='none', include_usage=True,
            response_format={'type': 'json_schema', 'json_schema': {'name': 'acre_presentation', 'strict': True, 'schema': schema}}):
        if disconnected and await disconnected():
            raise asyncio.CancelledError()
        if event['kind'] == 'usage':
            usage = event['usage']
        if event['kind'] in {'text', 'tool_delta'} and first_event is None:
            first_event = round((time.perf_counter() - started) * 1000, 2)
        if event['kind'] == 'text':
            generated_text += event['text']
            if len(generated_text) > 8192:
                raise ChatProviderError('De UI-specificatie is te groot.')
        if event['kind'] == 'tool_delta':
            raise ChatProviderError('Onverwachte toolcall in de directe JSON-variant.')
        elif event['kind'] == 'finish':
            finish = event['reason']
    details = {'model': provider.model, 'prompt_fingerprint': prompt_fingerprint, 'first_model_event_ms': first_event, 'token_usage': usage,
               'token_usage_available': usage is not None, 'generated_spec_chars': len(generated_text),
               'finish_reason': finish, 'generated_text': generated_text, 'wire_format': 'json_schema_constrained_text'}
    if finish != 'stop':
        raise InvalidPresentation('Het model gaf geen complete UI-specificatie terug.', details)
    try:
        raw = json.loads(generated_text)
        details['raw_model_proposal'] = raw
        return Presentation.model_validate(raw), details
    except ValueError as exc:
        raise InvalidPresentation('De modelaanroep was compleet, maar de UI-specificatie voldoet niet aan het contract.', details) from exc


def project(presentation, source, prompt, details, decisions=None):
    if presentation.mode == 'data' and not source['available']:
        raise ValueError('Een dataweergave is niet uitvoerbaar zonder een bron.')
    from src.acre.public_api.contracts import Candidate, CandidateType, DecisionContext, EvidenceFact, PublicStatus
    if decisions is None:
        from src.acre.public_api.engine import PUBLIC_DECISION_ENGINE
        decisions = PUBLIC_DECISION_ENGINE
    mode = mode_of(presentation)
    decision = decisions.decide(DecisionContext(goal=prompt, state=[EvidenceFact(key='source_ready', value=source['available'], status=PublicStatus.OBSERVED, provenance=source['provenance'])],
        options=[Candidate(id=mode, type=CandidateType.ASK_USER if mode == 'clarify' else CandidateType.ANSWER)], metadata={'user_input_required': mode == 'clarify', 'answer_available': mode != 'clarify'})).model_dump(mode='json')
    ui = None
    if presentation.mode == 'data':
        binding = DataBinding.model_validate(source['binding'])
        blocks = []
        for component in presentation.components:
            content = BarChart(items=[{'label': row['label'], 'value': row['cnt']} for row in source['rows']]) if component == 'BarChart' else DataTable(columns=['Periode', 'Verhuur'], rows=[[row['label'], format(row['cnt'], '.15g')] for row in source['rows']])
            blocks.append(Block(id=f"source-{component.lower()}", title='Fietsverhuur per maand', source='dataset', content=content, binding=binding))
        ui = {'id': 'experiment', 'kind': 'data', 'mode': mode, 'spec': UISpec(layout=presentation.layout, blocks=blocks).model_dump(), 'provenance': source['provenance']}
    elif presentation.mode == 'clarify':
        ui = {'id': 'experiment', 'kind': 'clarify', 'mode': mode, 'question': presentation.question, 'provenance': 'PRESENTATION_PROPOSAL'}
    graph = CanonicalSemanticGraph(query=prompt, metadata={'scope': 'presentation_experiment', 'source_id': source['source_id']})
    for id, node_type, value in [('source', NT.FILE, source['source_id']), ('proposal', NT.CONCEPT, presentation.model_dump()), ('decision', NT.DECISION, decision['selected'])]:
        graph.add_node(SemanticNode(id=id, node_type=node_type, value=value, confidence=0.0, provenance=ProvenanceType.MACHINE_PROPOSAL))
    graph.add_edge('proposal', RT.REFERS_TO, 'source', provenance=source['provenance'])
    graph.add_edge('proposal', RT.RENDERED_AS, 'decision', provenance='ACRE_ELIGIBILITY_GATE')
    for row in details.get('rankings', []):
        id = f"pattern-{row['id']}"
        graph.add_node(SemanticNode(id=id, node_type=NT.CONCEPT, value=row, confidence=0.0, provenance=ProvenanceType.MACHINE_PROPOSAL))
        graph.add_edge('proposal', RT.SEMANTICALLY_SIMILAR, id, confidence=0.0, provenance='EMBEDDING_SIMILARITY', attributes={'cosine_similarity': row['score'], 'not_evidence_or_equivalence': True})
    return ui, {'decision': decision, 'graph': graph.to_dict(), 'eligibility_only_not_a_learned_policy': True}


async def compare_presentations(request, *, turn=None, manager=None, provider=None, decisions=None, disconnected=None):
    started = time.perf_counter()
    bundle = prepare(request, turn)
    preparation_ms = round((time.perf_counter() - started) * 1000, 2)
    order = [v['id'] for v in VARIANTS]
    offset = request.seed % len(order)
    order = order[offset:] + order[:offset]
    results = []
    for variant in order:
        if disconnected and await disconnected():
            raise asyncio.CancelledError()
        wall = time.perf_counter()
        row = {'variant': variant, 'source_id': bundle['neutral']['source_id'], 'model_calls': 1 if variant == 'llm' and request.include_llm else 0, 'details': {}}
        try:
            if variant == 'llm' and not request.include_llm:
                row.update(status='skipped', ui=None, ui_mode=None, reason='Modelvariant uitgeschakeld.')
                results.append(row)
                continue
            if variant == 'explicit':
                legacy = bundle['explicit_ui']
                presentation = intent('text' if legacy is None else 'clarify' if legacy['kind'] == 'clarify' else 'chart' if legacy['spec']['blocks'][0]['content']['component'] == 'BarChart' else 'table')
                if legacy and legacy['kind'] == 'clarify':
                    presentation.question = legacy['question']
                row['details']['upstream_choice_cost_excluded'] = True
            elif variant == 'rules':
                presentation = select_rules(bundle)
            elif variant == 'gemma':
                presentation, row['details'] = await asyncio.to_thread(select_gemma, bundle, manager)
            else:
                presentation, row['details'] = await select_llm(bundle, provider, disconnected)
            row.update(proposal=presentation.model_dump(), predicted_mode=mode_of(presentation), selection_ms=round((time.perf_counter() - wall) * 1000, 2))
            render_started = time.perf_counter()
            ui, validation = project(presentation, bundle['neutral'], bundle['prompt'], row['details'], decisions)
            row.update(status='ok', ui=ui, ui_mode=mode_of(presentation), validation=validation, render_validation_ms=round((time.perf_counter() - render_started) * 1000, 2))
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            if isinstance(exc, InvalidPresentation):
                row['details'] = exc.details
            row.update(status='rejected' if row.get('proposal') or isinstance(exc, InvalidPresentation) else 'error', ui=None, ui_mode=None,
                       error=str(exc) if isinstance(exc, (ValueError, ChatProviderError)) else f'Variant mislukt ({type(exc).__name__}).')
        row['wall_ms'] = round((time.perf_counter() - wall) * 1000, 2)
        accepted = bundle['accepted']
        row['matches_annotation'] = row['status'] == 'ok' and row['ui_mode'] in accepted if accepted else None
        row['unnecessary_ui'] = row['status'] == 'ok' and row['ui_mode'] != 'text' if accepted == ['text'] else None
        row['missed_ui'] = (row['status'] != 'ok' or row['ui_mode'] == 'text') if accepted and 'text' not in accepted else None
        results.append(row)
    return {'id': str(uuid4()), 'revision': 0, 'created_at': datetime.now(timezone.utc).isoformat(), 'request': request.model_dump(mode='json'),
        'prompt': bundle['prompt'], 'source': bundle['source'], 'neutral_source': bundle['neutral'], 'selector_input': selection_context(bundle),
        'accepted_modes': bundle['accepted'], 'order': order, 'preparation_ms': preparation_ms, 'total_ms': round((time.perf_counter() - started) * 1000, 2),
        'results': sorted(results, key=lambda row: [v['id'] for v in VARIANTS].index(row['variant'])), 'annotations': [],
        'scope': 'presentation_only_after_source_ready', 'independent_quality_benchmark': False,
        'note': 'Zelfde vastgelegde bron. Bronvoorbereiding, eerdere toolkeuze, browserpaint en menselijke taakduur vallen buiten variantkosten. A hergebruikt een vaste toolweergave; D doet een echte extra modelaanvraag. Ontwikkellabels zijn geen onafhankelijke ground truth.'}
