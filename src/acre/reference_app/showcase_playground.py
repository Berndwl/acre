"""Independent capability demos: extraction, UI composition and native effect labs."""
from copy import deepcopy
import csv
from dataclasses import asdict
from functools import lru_cache
import hashlib
from io import StringIO
import json
import re
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter
from pydantic import Field

from .showcase import ShowcaseStore, guarded, now
from .edge.contracts import Contract
from .edge.review_contracts import ReviewInput
from .edge.review_pipeline import ReviewPipeline, public_document
from .edge.review_store import ReviewConflict
from .edge.live_presentations import intent


class Extract(Contract):
    example: Literal['contact', 'compare', 'batch']
    source: str = Field(min_length=1, max_length=12000)
    other: str = Field(default='', max_length=12000)
    html: bool = False


def extract(request, pipeline=None):
    if request.example == 'batch':
        reader = csv.DictReader(StringIO(request.source))
        columns = ['naam', 'email', 'organisatie']
        if reader.fieldnames != columns:
            raise ValueError('Gebruik de CSV-kop naam,email,organisatie in deze volgorde.')
        rows, seen = [], set()
        for row in reader:
            if len(rows) == 50:
                raise ValueError('Maximaal 50 rijen per batchdemo.')
            issues = []
            if None in row or any(value is None for value in row.values()):
                issues.append('Verkeerd aantal kolommen')
            values = {key: (row.get(key) or '').strip() for key in columns}
            if not values['naam'] or not values['organisatie']:
                issues.append('Naam of organisatie ontbreekt')
            if not re.fullmatch(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', values['email']):
                issues.append('Ongeldig e-mailadres')
            email = values['email'].casefold()
            if email in seen:
                issues.append('Dubbel e-mailadres')
            seen.add(email)
            rows.append({**values, 'line': reader.line_num, 'issues': issues, 'valid': not issues})
        return dict(example='batch', rows=rows, valid=sum(r['valid'] for r in rows), invalid=sum(not r['valid'] for r in rows),
            method='csv_parser_and_explicit_validation', writes=0, model_calls=0)
    pipeline = pipeline or ReviewPipeline()
    def review(text, schema, html=False):
        return public_document(pipeline.create(ReviewInput(content=text, kind='html' if html else 'text', routing='rules', backend='rules',
            schema_id=schema, instruction='Vergelijk de bronvoorstellen; voer geen wijziging uit.')))
    first = review(request.source, 'contact' if request.example == 'contact' else 'product', request.html)
    if request.example == 'contact':
        return dict(example='contact', review=first, writes=0, model_calls=0)
    if not request.other.strip():
        raise ValueError('Voeg een tweede bron toe om te vergelijken.')
    second = review(request.other, 'product')
    comparisons = []
    for left, right in zip(first['fields'], second['fields']):
        a, b = [c['value'] for c in left['candidates']], [c['value'] for c in right['candidates']]
        comparisons.append(dict(field=left['id'], label=left['label'], left=a, right=b,
            state='missing' if not a or not b else 'same' if sorted(a) == sorted(b) else 'conflict'))
    return dict(example='compare', sources=[first, second], comparisons=comparisons, writes=0, model_calls=0,
        warning='Een verschil zegt niet welke bron waar of actueel is. Er wordt geen winnaar gekozen.')


# Fictional service data, never emitted by a language model.
SERVICE_ROWS = [
    dict(week='W40', team='Netwerk', tickets=18, minutes=42), dict(week='W40', team='Werkplek', tickets=26, minutes=28),
    dict(week='W41', team='Netwerk', tickets=23, minutes=51), dict(week='W41', team='Werkplek', tickets=21, minutes=31),
    dict(week='W42', team='Netwerk', tickets=15, minutes=35), dict(week='W42', team='Werkplek', tickets=29, minutes=26),
    dict(week='W43', team='Netwerk', tickets=12, minutes=32), dict(week='W43', team='Werkplek', tickets=24, minutes=25),
]


class Present(Contract):
    prompt: str = Field(min_length=1, max_length=800)
    team: Literal['all', 'Netwerk', 'Werkplek'] = 'all'
    previous_view: Literal['chart', 'line', 'table', 'metrics', 'dashboard', 'text', 'clarify'] = 'dashboard'


def present(request):
    text = request.prompt.casefold()
    team = ('all' if ('werkplek' in text and 'netwerk' in text) or any(s in text for s in ('alle teams', 'beide teams'))
            else 'Werkplek' if 'werkplek' in text else 'Netwerk' if 'netwerk' in text else request.team)
    # Explicit capability gate: an unsupported request never gets unrelated data UI.
    if any(s in text for s in ('weers', 'weer morgen', 'gedicht', 'vertalen', 'omzet', '2027')):
        mode, matched = 'clarify', 'unavailable_data'
    elif any(s in text for s in ('dank', 'bedankt', 'hallo', 'hoi')):
        mode, matched = 'text', 'acknowledgement'
    elif any(s in text for s in ('zonder ui', 'alleen tekst')):
        mode, matched = 'text', 'explicit_text_only'
    elif any(s in text for s in ('exact', 'tabel', 'rijen')):
        mode, matched = 'table', 'exact_rows'
    elif any(s in text for s in ('verloop', 'trend', 'lijn')):
        mode, matched = 'line', 'time_series'
    elif any(s in text for s in ('kerncijfers', 'totaal', 'kpi')):
        mode, matched = 'metrics', 'aggregates'
    elif any(s in text for s in ('vergelijk', 'grafiek', 'staaf')):
        mode, matched = 'chart', 'group_comparison'
    elif any(s in text for s in ('overzicht', 'dashboard', 'tickets')):
        mode, matched = 'dashboard', 'dashboard_request'
    elif any(s in text for s in ('alleen', 'en nu', 'zelfde', 'alle teams', 'beide teams')) and request.previous_view not in {'text', 'clarify'}:
        mode, matched = request.previous_view, 'followup_reuses_view'
    else:
        mode, matched = 'clarify', 'no_supported_intent'
    proposal = intent(mode).model_dump()
    if mode == 'clarify':
        proposal['question'] = 'Deze demo heeft ticketgegevens voor W40–W43. Wil je een trend, kerncijfers of de exacte tabel?'
    rows = [deepcopy(r) for r in SERVICE_ROWS if team == 'all' or r['team'] == team]
    totals = {}
    for row in rows:
        totals[row['team']] = totals.get(row['team'], 0) + row['tickets']
    weekly = [dict(week=week, tickets=sum(r['tickets'] for r in rows if r['week'] == week)) for week in dict.fromkeys(r['week'] for r in rows)]
    total = sum(r['tickets'] for r in rows)
    summary = f"{total} tickets voor {'beide teams' if team == 'all' else team}, W40–W43. De getoonde waarden komen uit de lokale voorbeelddataset."
    reply = (('Graag gedaan. Er is geen datacomponent nodig.' if any(s in text for s in ('dank', 'bedankt'))
              else 'Hallo. Je kunt tickettrends, kerncijfers of een tabel opvragen.') if matched == 'acknowledgement'
             else proposal['question'] if mode == 'clarify' else summary)
    return dict(spec=proposal, view=mode, team=team, rows=rows if mode not in {'text', 'clarify'} else [],
        weekly=weekly, groups=[dict(team=key, tickets=value) for key, value in totals.items()],
        metrics=dict(tickets=total, weeks=len(weekly), average_minutes=round(sum(r['minutes'] * r['tickets'] for r in rows) / total, 1)),
        reply=reply, decision=dict(method='explicit_rules', matched_rule=matched, previous_view=request.previous_view,
            requested_team=request.team, effective_team=team, model_calls=0, writes=0), source='fictional_service_desk_v1')


class EffectRequest(Contract):
    action_id: UUID = Field(strict=False)
    mode: Literal['false_success', 'duplicate', 'conflict']


class EffectStore(ShowcaseStore):
    def register(self):
        from src.acre.developer_platform.contracts import ExecutorResource, PlatformCapability
        from src.acre.developer_platform.registry import CAPABILITIES, EXECUTORS
        self.read_id += '.effects'
        self.write_id += '.effects'
        self.executor_id += '-effects'
        EXECUTORS.register(ExecutorResource(self.executor_id, 'LOCAL_FUNCTION'), self.execute)
        schema = lambda props: dict(type='object', properties=props, required=list(props), additionalProperties=False)
        CAPABILITIES.register(PlatformCapability(self.read_id, 'Read an isolated effect-lab record', domain='showcase',
            argument_schema=schema({'record_id': {'type': 'string'}}), executor_id=self.executor_id, operation='read', discovery_enabled=False))
        CAPABILITIES.register(PlatformCapability(self.write_id, 'Complete an isolated lab task with optimistic version check', domain='showcase',
            argument_schema=schema({'record_id': {'type': 'string'}, 'value': {'type': 'string'}, 'new_version': {'type': 'integer'}}),
            executor_id=self.executor_id, operation='update', side_effect='SIDE_EFFECT', verification_capability=self.read_id,
            expected_effects=[{'path': 'task.value', 'from_argument': 'value'}, {'path': 'task.version', 'from_argument': 'new_version'}],
            idempotency={'supported': True}, discovery_enabled=False))
        with self.db() as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS showcase_effect_cases (id TEXT PRIMARY KEY, action_id TEXT UNIQUE, body TEXT);
                CREATE TABLE IF NOT EXISTS showcase_effect_records (id TEXT PRIMARY KEY, body TEXT);
                CREATE TABLE IF NOT EXISTS showcase_effect_writes (id TEXT PRIMARY KEY, body TEXT);''')

    def execute(self, operation, arguments, context):
        id = arguments['record_id']
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT body FROM showcase_effect_records WHERE id=?', (id,)).fetchone()
            if not row:
                raise ValueError('Onbekend labrecord.')
            item = json.loads(row[0])
            if operation == 'read':
                return {'output': {'task.value': item['value'], 'task.version': item['version']}}
            if operation != 'update' or arguments['value'] != 'Afgerond' or arguments['new_version'] != 2:
                raise ValueError('Deze lab-capability ondersteunt alleen de geregistreerde taakactie.')
            if db.execute('SELECT 1 FROM showcase_effect_writes WHERE id=?', (id,)).fetchone():
                return {'output': {'accepted': True, 'idempotent_reuse': True}}
            if context.get('effect_mode') == 'false_success' and not context.get('repair'):
                return {'output': {'accepted': True, 'controlled_fault': 'write_not_applied'}}
            if item['version'] != arguments['new_version'] - 1:
                return {'output': {'accepted': False, 'reason': 'VERSION_CONFLICT'}}
            before = deepcopy(item)
            item.update(value=arguments['value'], version=arguments['new_version'])
            db.execute('UPDATE showcase_effect_records SET body=? WHERE id=?', (json.dumps(item), id))
            db.execute('INSERT INTO showcase_effect_writes VALUES (?,?)', (id, json.dumps(dict(before=before, after=item))))
            return {'output': {'accepted': True}}

    def get_effect(self, id):
        with self.db() as db:
            row = db.execute('SELECT body FROM showcase_effect_cases WHERE id=?', (str(id),)).fetchone()
            if not row:
                raise KeyError(id)
            doc = json.loads(row[0])
            doc['record'] = json.loads(db.execute('SELECT body FROM showcase_effect_records WHERE id=?', (str(id),)).fetchone()[0])
            doc['write_count'] = db.execute('SELECT count(*) FROM showcase_effect_writes WHERE id=?', (str(id),)).fetchone()[0]
            return doc

    def list_effects(self):
        with self.db() as db:
            docs = [json.loads(row[0]) for row in db.execute('SELECT body FROM showcase_effect_cases ORDER BY rowid DESC LIMIT 40')]
        return [dict(id=d['id'], mode=d['mode'], status=d['status'], created_at=d['created_at']) for d in docs]

    def run_effect(self, request):
        with self.lock:
            with self.db() as db:
                prior = db.execute('SELECT id,body FROM showcase_effect_cases WHERE action_id=?', (str(request.action_id),)).fetchone()
            if prior:
                previous = json.loads(prior[1])
                if previous['mode'] != request.mode:
                    raise ReviewConflict('Deze actie-ID hoort bij een ander experiment.')
                if previous['status'] in {'running', 'interrupted'}:
                    raise ReviewConflict('Uitkomst onbekend. Inspecteer de opgeslagen opname; deze actie wordt niet automatisch herhaald.')
                return self.get_effect(prior[0])
            id = str(uuid4())
            record = dict(value='Aangepast door collega' if request.mode == 'conflict' else 'Open', version=2 if request.mode == 'conflict' else 1)
            doc = dict(id=id, mode=request.mode, status='running', created_at=now(), before=record, client_snapshot=dict(value='Open', version=1),
                trace=[], read_only=True, deliveries=2 if request.mode == 'duplicate' else 1, native_runs=1)
            with self.db() as db:
                db.execute('INSERT INTO showcase_effect_cases VALUES (?,?,?)', (id, str(request.action_id), json.dumps(doc)))
                db.execute('INSERT INTO showcase_effect_records VALUES (?,?)', (id, json.dumps(record)))
            try:
                kwargs = dict(semantic_policy='NO_MODEL', context=dict(authorized=True, plan=[self.read_id, self.write_id], effect_mode=request.mode,
                    capability_arguments={self.read_id: {'record_id': id}, self.write_id: dict(record_id=id, value='Afgerond', new_version=2)}),
                    policy=dict(max_model_calls=0, max_steps=6, allow_repair=request.mode == 'false_success', max_repair_attempts=1),
                    idempotency_key=f'effect-lab:{id}', origin='SHOWCASE', response_mode='RAW')
                run = self.runtime.create_run('Rond deze lokale taak af en verifieer waarde en recordversie.', 'MANAGED', [self.read_id, self.write_id], **kwargs)
                if request.mode == 'duplicate':
                    repeated = self.runtime.create_run('Rond deze lokale taak af en verifieer waarde en recordversie.', 'MANAGED', [self.read_id, self.write_id], **kwargs)
                    doc['same_run_reused'] = repeated.run_id == run.run_id
                doc.update(status=run.status, run_id=run.run_id, trace=asdict(run)['trace'], usage=run.usage,
                    repaired=any(e['type'] == 'REPAIR_EXECUTED' for e in asdict(run)['trace']))
            except Exception:
                doc['status'] = 'interrupted'
                with self.db() as db:
                    db.execute('UPDATE showcase_effect_cases SET body=? WHERE id=?', (json.dumps(doc), id))
                raise
            with self.db() as db:
                db.execute('UPDATE showcase_effect_cases SET body=? WHERE id=?', (json.dumps(doc), id))
            return self.get_effect(id)


router = APIRouter(include_in_schema=False)


@lru_cache
def effects():
    return EffectStore()


@router.post('/api/showcase/playground/extract')
def extract_route(request: Extract):
    return guarded(lambda: extract(request))


@router.post('/api/showcase/playground/present')
def present_route(request: Present):
    return present(request)


@router.post('/api/showcase/playground/effects')
def effect_route(request: EffectRequest):
    return guarded(lambda: effects().run_effect(request))


@router.get('/api/showcase/playground/recordings')
def recordings():
    return effects().list_effects()


@router.get('/api/showcase/playground/recordings/{id}')
def recording(id: UUID):
    return guarded(lambda: effects().get_effect(id))
