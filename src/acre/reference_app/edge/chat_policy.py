"""Event-time UI proposals, grounded data execution and canonical ACRE selection."""
import hashlib
import json
import re
import time

from pydantic import BaseModel, ConfigDict
from typing import Literal

from acre.structured_semantics.canonical_graph import CanonicalSemanticGraph, SemanticNode, SemanticNodeType as NT, SemanticRelationType as RT, ProvenanceType
from .contracts import Block, BarChart, DataTable, DataPlan, Measure
from .datasets import materialize


PATTERNS = [
    {'id': 'text', 'description': 'Answer a knowledge question, explanation, greeting or discussion in plain text. No interface or form needed. Uitleg, begroeting, alleen tekst.'},
    {'id': 'chart', 'description': 'Display a chart or graph of a numerical time series from available data. Grafiek van verhuur per maand; trend analyseren.'},
    {'id': 'table', 'description': 'Display a data table to inspect, compare or sort available records. Tabel, gegevens vergelijken en doorzoeken.'},
    {'id': 'clarify', 'description': 'Ask a focused follow-up question because required data, preferences or parameters are missing. Vraag ontbrekende gegevens of verduidelijking.'},
]

TOOLS = [
    {'type': 'function', 'function': {'name': 'get_bike_rentals', 'description': 'Lees echte UCI-fietsverhuur per maand, uitsluitend 2011 of 2012. Niet voor omzet of andere gegevens.', 'parameters': {
        'type': 'object', 'properties': {'year': {'type': 'integer', 'enum': [2011, 2012]}, 'view': {'type': 'string', 'enum': ['chart', 'table']}}, 'required': ['year', 'view'], 'additionalProperties': False}}},
    {'type': 'function', 'function': {'name': 'request_data', 'description': 'Stel één gerichte vraag als noodzakelijke gegevens of een voorkeur ontbreken. Verzin geen cijfers.', 'parameters': {
        'type': 'object', 'properties': {'question': {'type': 'string', 'maxLength': 240}}, 'required': ['question'], 'additionalProperties': False}}},
]


class BikeArguments(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    year: Literal[2011, 2012]
    view: Literal['chart', 'table']


class QuestionArguments(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    question: str


def execute_tool(name, arguments):
    """Only server-owned executors can produce data-bearing UI; never free model prose."""
    if name == 'get_bike_rentals':
        args = BikeArguments.model_validate(arguments)
        plan = DataPlan(dataset_id='bike-sharing', measures=[Measure(column='cnt', aggregate='sum')],
                        group_by='dteday', time_grain='month', filters=[
                            {'column': 'dteday', 'operator': 'gte', 'value': f'{args.year}-01-01'},
                            {'column': 'dteday', 'operator': 'lte', 'value': f'{args.year}-12-31'}])
        content = BarChart(items=[{'label': 'placeholder', 'value': 0.0}]) if args.view == 'chart' else DataTable(columns=['Maand'], rows=[])
        block = materialize(Block(id='bike-result', title=f'Fietsverhuur {args.year}', source='demo', content=content), plan)
        return {'tool': name, 'mode': args.view, 'block': block.model_dump(), 'provenance': 'SERVER_DATASET_EXECUTOR',
                'result_hash': block.binding.result_hash, 'dataset_version': block.binding.dataset_version}
    if name == 'request_data':
        args = QuestionArguments.model_validate(arguments)
        if not args.question.strip() or len(args.question) > 240:
            raise ValueError('Ongeldige vraag')
        return {'tool': name, 'mode': 'clarify', 'question': args.question.strip(), 'provenance': 'MODEL_PROPOSAL'}
    raise ValueError('Deze tool is niet geregistreerd')


def rules_mode(text):
    value = text.lower()
    if re.search(r'\b(geen|zonder|no)\s+(grafiek|chart|graph|tabel|table|ui)\b', value):
        return 'text'
    if re.search(r'\b(grafiek|chart|graph|trend)\b', value):
        return 'chart'
    if re.search(r'\b(tabel|table|vergelijk|compare)\b', value):
        return 'table'
    if re.search(r'\b(welke\s+\w*gegevens|welke bron|welk jaar|ontbrekende gegevens|which data)\b', value):
        return 'clarify'
    return 'text'


def followup_question(text):
    """Conservative baseline for a complete assistant request; not a learned intent model."""
    sentences = re.split(r'(?<=[.!])\s+|\n+', text.strip())
    question = sentences[-1].strip() if sentences else ''
    if (8 <= len(question) <= 240 and question.endswith('?')
            and re.search(r'\b(welke|welk|kun je|kunt u|zou je|could you|which|what data)\b', question.lower())
            and not re.search(r'\b(bijvoorbeeld|voorbeeldvraag|example|rhetorical)\b', question.lower())
            and not question.startswith(('"', "'", '`'))):
        return question
    return None


class InteractionPolicy:
    def __init__(self, prompt, history=(), *, hook='hybrid', routing='gemma', manager=None, decisions=None):
        self.prompt, self.history, self.hook, self.routing = prompt, history, hook, routing
        self.manager, self.decisions = manager, decisions
        self.input_mode = 'text'
        self.output_mode = 'text'
        self.result = None
        self.rankings = []
        self.ui = None
        self.signature = None
        self.first_ui_at_ms = None
        self.last_decision = None
        self.suppress_ui = bool(re.search(r'\b(alleen tekst|text only|geen ui|no ui|zonder\s+(grafiek|tabel|formulier)|geen\s+(grafiek|tabel|formulier))\b', prompt.lower()))
        self.projection_ms = 0.0
        self.graph = CanonicalSemanticGraph(query=prompt, metadata={'origin': 'GENUI_CHAT', 'policy': routing, 'hook': hook})
        self.graph.add_node(SemanticNode(id='request', node_type=NT.ACTION, value=prompt))

    def rank(self, text, channel):
        if self.routing == 'rules':
            mode = rules_mode(text)
            rankings = [{'id': mode, 'score': None}]
        else:
            from .review_pipeline import ReviewPipeline
            if self.manager is None:
                from .engine import ENGINE
                self.manager = ENGINE.embeddings()
            history = '\n'.join(f"{m['role']}: {m['content']}" for m in self.history[-4:])[-1600:]
            rankings, _ = ReviewPipeline().rank(f'Conversation context:\n{history}\nCurrent user goal: {self.prompt}\n{channel} (proposal, not factual evidence): {text[:1200]}', PATTERNS, self.manager)
            mode = rankings[0]['id']
            from acre.developer_platform.embeddings import provider_namespace
            namespace = provider_namespace(self.manager.provider)
            self.graph.metadata.update(embedding_model=getattr(self.manager.provider, 'model', 'unknown'), embedding_dimensions=self.manager.dimensions, embedding_namespace=namespace)
            for item in rankings:
                node_id = f"pattern_{channel}_{len(self.rankings)}_{item['id']}"
                self.graph.add_node(SemanticNode(id=node_id, node_type=NT.CONCEPT, value=item['id'], confidence=0.0,
                    provenance=ProvenanceType.MACHINE_PROPOSAL, attributes={'kind': 'embedding_pattern', 'cosine_similarity': item['score'], 'namespace': namespace}))
                self.graph.add_edge('request', RT.SEMANTICALLY_SIMILAR, node_id, confidence=0.0, provenance='EMBEDDING_SIMILARITY',
                    attributes={'cosine_similarity': item['score'], 'not_evidence_or_equivalence': True, 'channel': channel})
        self.rankings.append({'channel': channel, 'candidates': rankings, 'score_kind': 'cosine_similarity_not_probability' if self.routing == 'gemma' else 'rule_no_score'})
        return mode

    def consume(self, event):
        started = time.perf_counter()
        try:
            return self._consume(event)
        finally:
            self.projection_ms += (time.perf_counter() - started) * 1000

    def _consume(self, event):
        kind = event['type']
        if kind == 'input' and self.hook in {'input', 'hybrid'}:
            self.input_mode = self.rank(self.prompt, 'input')
        if kind == 'text.block' and self.hook in {'output', 'hybrid'}:
            self.output_mode = self.rank(event['text'], 'output')
            self.observe_question(event['text'])
        if kind == 'tool.result':
            # This method is fed only by local executors or server-stored replay, not client events.
            self.result = event['result']
            self.graph.add_node(SemanticNode(id='source', node_type=NT.FILE, value=self.result, confidence=0.0,
                provenance=ProvenanceType.MACHINE_PROPOSAL, attributes={'kind': 'tool_result', 'provenance': self.result['provenance']}))
            self.graph.add_edge('request', RT.REFERS_TO, 'source', provenance='LOCAL_TOOL_EVENT')
        if kind == 'model.end' and self.hook == 'final':
            self.output_mode = self.rank(event.get('text', ''), 'final')
            self.observe_question(event.get('text', ''))
        if self.hook == 'final' and kind != 'model.end':
            return None
        output_question = self.result and self.result.get('origin') == 'assistant_followup'
        enabled = self.hook in {'tools', 'hybrid', 'final'} or (self.hook == 'input' and self.input_mode != 'text') or (self.hook == 'output' and (self.output_mode != 'text' or output_question))
        desired = self.result['mode'] if enabled and self.result and not self.suppress_ui else 'text'
        options = [self.candidate('text')]
        if desired != 'text':
            options = [self.candidate(desired)]
        from src.acre.public_api.contracts import DecisionContext, EvidenceFact, PublicStatus
        if self.decisions is None:
            from src.acre.public_api.engine import PUBLIC_DECISION_ENGINE
            self.decisions = PUBLIC_DECISION_ENGINE
        self.last_decision = self.decisions.decide(DecisionContext(goal='Presenteer een bruikbare, onderbouwde interactie',
            state=[EvidenceFact(key='ui_ready', value=bool(self.result), status=PublicStatus.OBSERVED, provenance='SERVER_CONTROLLER')],
            options=options, metadata={'user_input_required': desired == 'clarify', 'answer_available': desired != 'clarify'})).model_dump(mode='json')
        selected = self.last_decision['selected']
        ui = None
        if selected in {'chart', 'table'}:
            block = Block.model_validate(self.result['block'])
            ui = {'id': 'main', 'kind': 'data', 'mode': selected, 'spec': {'version': 'acre.ui/2', 'layout': 'stack', 'blocks': [block.model_dump()]}, 'provenance': self.result['provenance']}
        elif selected == 'clarify':
            ui = {'id': 'main', 'kind': 'clarify', 'mode': selected, 'question': self.result['question'], 'provenance': 'MODEL_PROPOSAL'}
        signature = hashlib.sha256(json.dumps(ui, sort_keys=True).encode()).hexdigest()
        if signature == self.signature:
            return None
        self.signature, self.ui = signature, ui
        if ui:
            if self.first_ui_at_ms is None:
                self.first_ui_at_ms = event['at_ms']
            self.graph.add_node(SemanticNode(id='surface', node_type=NT.STATE, value=ui, confidence=0.0, attributes={'kind': 'ui_pattern'}))
            self.graph.add_edge('request', RT.RENDERED_AS, 'surface', provenance='ACRE_DECISION')
            return {'type': 'ui.upsert', 'at_ms': event['at_ms'], 'ui': ui}
        return None

    def observe_question(self, text):
        question = followup_question(text) if self.result is None else None
        if question:
            self.result = {'mode': 'clarify', 'question': question, 'origin': 'assistant_followup', 'provenance': 'MODEL_PROPOSAL'}
            self.graph.add_node(SemanticNode(id='source', node_type=NT.ATTRIBUTE, value=question, raw_text=text,
                span=(text.rfind(question), text.rfind(question) + len(question)), confidence=0.0,
                provenance=ProvenanceType.MACHINE_PROPOSAL, attributes={'kind': 'assistant_followup', 'extraction': 'bounded_question_rule_not_trained_classifier'}))
            self.graph.add_edge('request', RT.REFERS_TO, 'source', provenance='MODEL_OUTPUT')

    @staticmethod
    def candidate(mode):
        from src.acre.public_api.contracts import Candidate, CandidateType
        return Candidate(id=mode, type=CandidateType.ASK_USER if mode == 'clarify' else CandidateType.ANSWER,
            description=mode, metadata={'resolves': ['missing_input'] if mode == 'clarify' else []})

    def diagnostics(self):
        return {'hook': self.hook, 'routing': self.routing, 'rankings': self.rankings, 'first_ui_at_ms': self.first_ui_at_ms,
                'projection_compute_ms': round(self.projection_ms, 2), 'decision': self.last_decision, 'graph': self.graph.to_dict(),
                'ui_mode': self.ui['mode'] if self.ui else 'text', 'explicit_text_only': self.suppress_ui, 'calibrated': False, 'trained_classifier': False}
