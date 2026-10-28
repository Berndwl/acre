"""A fictional company's real local catalog workflow, using existing ACRE layers."""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timezone
from decimal import Decimal
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import sqlite3
from threading import RLock
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import Field

from .edge.contracts import Contract
from .edge.review_contracts import Command as ReviewCommand, ReviewInput
from .edge.review_pipeline import ReviewPipeline, public_document
from .edge.review_store import ReviewStore, ReviewConflict


ROOT = Path(__file__).resolve().parents[3]
WEB = Path(__file__).parent / 'web'
SOURCE = '''Product: Arc bureaulamp
Merk: Lumenwerk
Artikelnummer: ARC-204
Prijs per stuk: € 49,00
Prijs per doos (6 stuks): € 264,00
Beschikbaarheid: Op voorraad'''
PRODUCTS = [
    {'id': 'ARC-204', 'name': 'Arc bureaulamp', 'category': 'Verlichting', 'price_cents': 5400, 'version': 1, 'stock': 38, 'color': 'sage'},
    {'id': 'HAL-110', 'name': 'Halo pendel', 'category': 'Verlichting', 'price_cents': 8900, 'version': 1, 'stock': 21, 'color': 'sand'},
    {'id': 'FLD-082', 'name': 'Fold stoel', 'category': 'Meubilair', 'price_cents': 12500, 'version': 1, 'stock': 16, 'color': 'clay'},
]


def now():
    return datetime.now(timezone.utc).isoformat()


class Start(Contract):
    action_id: UUID = Field(strict=False)


class Action(Contract):
    action_id: UUID = Field(strict=False)
    expected_revision: int = Field(ge=0)
    type: Literal['analyze', 'select', 'apply', 'chat']
    candidate_id: str | None = Field(default=None, max_length=80)
    source: str | None = Field(default=None, min_length=1, max_length=12000)
    mode: Literal['normal', 'false_success'] = 'normal'
    text: str = Field(default='', max_length=1200)


class ShowcaseStore:
    def __init__(self, path=None, runtime=None):
        from src.acre.developer_platform.runtime import DEVELOPER_PLATFORM
        self.path = Path(path or ROOT / '.cache/showcase.sqlite3')
        self.runtime = runtime or DEVELOPER_PLATFORM
        self.reviews = ReviewStore(self.path, ReviewPipeline(runtime=self.runtime))
        self.lock = RLock()
        suffix = hashlib.sha256(str(self.path.resolve()).encode()).hexdigest()[:12]
        self.read_id, self.write_id = f'showcase.{suffix}.catalog_read', f'showcase.{suffix}.price_update'
        self.executor_id = f'showcase-catalog-{suffix}'
        self.register()

    @contextmanager
    def db(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=10)
        try:
            connection.executescript('''
                CREATE TABLE IF NOT EXISTS showcase_cases (id TEXT PRIMARY KEY, start_id TEXT UNIQUE, body TEXT);
                CREATE TABLE IF NOT EXISTS showcase_actions (case_id TEXT, action_id TEXT, hash TEXT, result TEXT, PRIMARY KEY(case_id,action_id));
                CREATE TABLE IF NOT EXISTS showcase_catalog (case_id TEXT, product_id TEXT, body TEXT, PRIMARY KEY(case_id,product_id));
                CREATE TABLE IF NOT EXISTS showcase_writes (case_id TEXT, command_id TEXT, body TEXT, PRIMARY KEY(case_id,command_id));
            ''')
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def register(self):
        from src.acre.developer_platform.contracts import ExecutorResource, PlatformCapability
        from src.acre.developer_platform.registry import CAPABILITIES, EXECUTORS
        EXECUTORS.register(ExecutorResource(self.executor_id, 'LOCAL_FUNCTION'), self.execute)
        props = {'session_id': {'type': 'string'}, 'product_id': {'type': 'string'}}
        schema = lambda values: {'type': 'object', 'properties': values, 'required': list(values), 'additionalProperties': False}
        CAPABILITIES.register(PlatformCapability(self.read_id, 'Read one record from the isolated Noordlicht demo catalog', domain='showcase',
            argument_schema=schema(props), executor_id=self.executor_id, operation='read', discovery_enabled=False))
        CAPABILITIES.register(PlatformCapability(self.write_id, 'Update a reviewed per-unit purchase price in the isolated Noordlicht demo catalog', domain='showcase',
            argument_schema=schema({**props, 'price_cents': {'type': 'integer'}, 'new_version': {'type': 'integer'}}),
            side_effect='SIDE_EFFECT', executor_id=self.executor_id, operation='update', verification_capability=self.read_id,
            expected_effects=[{'path': 'catalog.price_cents', 'from_argument': 'price_cents'}, {'path': 'catalog.version', 'from_argument': 'new_version'}],
            idempotency={'supported': True}, discovery_enabled=False))

    @staticmethod
    def load(db, id):
        row = db.execute('SELECT body FROM showcase_cases WHERE id=?', (str(id),)).fetchone()
        if row is None:
            raise KeyError(id)
        return json.loads(row[0])

    @staticmethod
    def save(db, doc):
        db.execute('UPDATE showcase_cases SET body=? WHERE id=?', (json.dumps(doc), doc['id']))

    def catalog(self, id):
        with self.db() as db:
            return [json.loads(row[0]) for row in db.execute('SELECT body FROM showcase_catalog WHERE case_id=? ORDER BY product_id', (str(id),))]

    def execute(self, operation, arguments, context):
        id, product = arguments['session_id'], arguments['product_id']
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT body FROM showcase_catalog WHERE case_id=? AND product_id=?', (id, product)).fetchone()
            if not row:
                return {'output': {'accepted': False}}
            item = json.loads(row[0])
            if operation == 'read':
                return {'output': {'catalog.price_cents': item['price_cents'], 'catalog.version': item['version'], 'catalog.product_id': product}}
            if operation != 'update' or product != 'ARC-204':
                raise ValueError('Niet-geregistreerde catalogusactie.')
            command_id = context['showcase_command_id']
            previous = db.execute('SELECT body FROM showcase_writes WHERE case_id=? AND command_id=?', (id, command_id)).fetchone()
            if previous:
                return {'output': {'accepted': True, 'idempotent_reuse': True}}
            if context.get('showcase_fault') == 'false_success' and not context.get('repair'):
                return {'output': {'accepted': True, 'reported_success': True, 'controlled_fault': 'write_not_applied'}}
            if item['version'] != arguments['new_version'] - 1:
                return {'output': {'accepted': False, 'reason': 'VERSION_CONFLICT'}}
            if not isinstance(arguments['price_cents'], int) or not 0 < arguments['price_cents'] <= 1_000_000:
                raise ValueError('Ongeldige inkoopprijs.')
            before = deepcopy(item)
            item.update(price_cents=arguments['price_cents'], version=arguments['new_version'])
            db.execute('UPDATE showcase_catalog SET body=? WHERE case_id=? AND product_id=?', (json.dumps(item), id, product))
            db.execute('INSERT INTO showcase_writes VALUES (?,?,?)', (id, command_id, json.dumps({'before': before, 'after': item, 'at': now()})))
            return {'output': {'accepted': True}}

    def public(self, doc):
        value = {k: deepcopy(v) for k, v in doc.items() if not k.startswith('_')}
        value['catalog'] = self.catalog(doc['id'])
        value['review'] = public_document(self.reviews.get(doc['review_id'])) if doc.get('review_id') else None
        with self.db() as db:
            value['write_count'] = db.execute('SELECT count(*) FROM showcase_writes WHERE case_id=?', (doc['id'],)).fetchone()[0]
        return value

    def get(self, id):
        with self.db() as db:
            doc = self.load(db, id)
        return self.public(doc)

    def start(self, request):
        with self.lock, self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT body FROM showcase_cases WHERE start_id=?', (str(request.action_id),)).fetchone()
            if row:
                doc = json.loads(row[0])
            else:
                doc = {'id': str(uuid4()), 'revision': 0, 'status': 'inbox', 'created_at': now(), 'source': SOURCE,
                       'company': 'Noordlicht Supply', 'review_id': None, 'run': None, 'busy': False,
                       'view': 'inbox', 'messages': [], 'stages': [], 'scope': 'isolated_fictional_company_real_local_execution'}
                db.execute('INSERT INTO showcase_cases VALUES (?,?,?)', (doc['id'], str(request.action_id), json.dumps(doc)))
                db.executemany('INSERT INTO showcase_catalog VALUES (?,?,?)', [(doc['id'], p['id'], json.dumps(p)) for p in PRODUCTS])
        return self.public(doc)

    def review_action(self, review, action):
        return self.reviews.apply(review['id'], ReviewCommand(action_id=str(uuid4()), expected_revision=review['revision'], action=action))

    def apply(self, id, request):
        payload_hash = hashlib.sha256(request.model_dump_json().encode()).hexdigest()
        with self.lock:
            with self.db() as db:
                db.execute('BEGIN IMMEDIATE')
                prior = db.execute('SELECT hash,result FROM showcase_actions WHERE case_id=? AND action_id=?', (str(id), str(request.action_id))).fetchone()
                if prior:
                    if prior[0] != payload_hash:
                        raise ReviewConflict('Deze actie-ID hoort bij een andere opdracht.')
                    if not prior[1]:
                        raise ReviewConflict('Deze actie is al gestart. Herlaad de werkruimte; start bij een onderbroken uitvoering een nieuwe demo.')
                    return json.loads(prior[1])
                doc = self.load(db, id)
                if doc['busy'] or doc['revision'] != request.expected_revision:
                    raise ReviewConflict('Deze werkruimte wordt verwerkt of is gewijzigd. Herlaad de huidige toestand.')
                doc['busy'] = True
                self.save(db, doc)
                db.execute('INSERT INTO showcase_actions VALUES (?,?,?,NULL)', (str(id), str(request.action_id), payload_hash))
            try:
                self.process(doc, request)
                doc.update(busy=False, revision=doc['revision'] + 1)
                with self.db() as db:
                    self.save(db, doc)
                result = self.public(doc)
                with self.db() as db:
                    db.execute('UPDATE showcase_actions SET result=? WHERE case_id=? AND action_id=?', (json.dumps(result), str(id), str(request.action_id)))
                return result
            except Exception:
                with self.db() as db:
                    current = self.load(db, id)
                    current['busy'] = False
                    if request.type == 'apply' and doc.get('_execution_started'):
                        current.update(status='interrupted', view='execution')
                    self.save(db, current)
                    # No automatic retry of an unknown outcome. Inspect the
                    # actual catalog or start a new isolated demonstration.
                raise

    def process(self, doc, request):
        if request.type == 'analyze':
            if doc['status'] != 'inbox':
                raise ValueError('Deze bron is al geanalyseerd. Start een nieuwe demo voor een andere bron.')
            source = request.source or doc['source']
            review = self.reviews.pipeline.create(ReviewInput(content=source, routing='rules', schema_id='product', backend='rules',
                instruction='Controleer de nieuwe inkoopprijs per stuk voor artikel ARC-204.'))
            review = self.reviews.create(review)
            review = self.review_action(review, {'type': 'confirm_singles'})
            doc.update(source=source, review_id=review['id'], status='review', view='review')
            doc['stages'].append({'type': 'extract', 'title': 'Leveranciersbericht geanalyseerd', 'at': now(),
                'detail': f"{len(review['fields'])} velden · bronregels · exacte bronfragmenten", 'review_id': review['id']})
            price_count = len(next(f['candidates'] for f in review['fields'] if f['id'] == 'price'))
            message = (f'Er zijn {price_count} prijskandidaten gevonden. Kies de prijs per stuk voordat de catalogus wordt bijgewerkt.' if price_count > 1
                       else 'Er is één prijskandidaat gevonden. Controleer en bevestig de prijs per stuk.' if price_count == 1
                       else 'Er is geen prijskandidaat gevonden. Controleer de bron voordat je verdergaat.')
            doc['messages'].append({'role': 'assistant', 'text': message})
        elif request.type == 'select':
            if not doc['review_id'] or doc['status'] not in {'review', 'ready'}:
                raise ValueError('Analyseer eerst de leveranciersupdate.')
            review = self.reviews.get(doc['review_id'])
            if review['status'] == 'finalized':
                review = self.review_action(review, {'type': 'reopen'})
            review = self.review_action(review, {'type': 'accept_candidate', 'field_id': 'price', 'candidate_id': request.candidate_id or ''})
            review = self.review_action(review, {'type': 'finalize'})
            doc.update(status='ready', view='review')
            doc['stages'].append({'type': 'review', 'title': 'Prijskeuze bevestigd', 'at': now(),
                'detail': next(f['value'] for f in review['fields'] if f['id'] == 'price')})
        elif request.type == 'apply':
            if doc['status'] != 'ready':
                raise ValueError('Kies en bevestig eerst een prijs uit de bron.')
            review = self.reviews.get(doc['review_id'])
            values = {f['id']: f for f in review['fields']}
            price = values['price'].get('normalized') or {}
            if review['status'] != 'finalized' or values['sku']['value'] != 'ARC-204':
                raise ValueError('De gecontroleerde bron moet bij artikel ARC-204 horen.')
            if price.get('currency') != 'EUR' or price.get('basis') != 'per stuk':
                raise ValueError('De catalogus verwacht een EUR-prijs per stuk. Kies de stukprijs, niet de doosprijs.')
            amount = int(Decimal(price['amount']) * 100)
            before = next(p for p in self.catalog(doc['id']) if p['id'] == 'ARC-204')
            ids = {'session_id': doc['id'], 'product_id': 'ARC-204'}
            doc['_execution_started'] = True
            run = self.runtime.create_run('Werk de gecontroleerde inkoopprijs van ARC-204 bij en controleer het opgeslagen record.',
                'MANAGED', [self.read_id, self.write_id], semantic_policy='NO_MODEL',
                context={'authorized': True, 'plan': [self.read_id, self.write_id], 'showcase_command_id': str(request.action_id),
                         'showcase_fault': request.mode, 'capability_arguments': {self.read_id: ids,
                         self.write_id: {**ids, 'price_cents': amount, 'new_version': before['version'] + 1}}},
                policy={'max_model_calls': 0, 'max_steps': 6, 'allow_repair': True, 'max_repair_attempts': 1},
                idempotency_key=f"showcase:{doc['id']}:{request.action_id}", origin='SHOWCASE', response_mode='RAW')
            snapshot = asdict(run)
            doc.pop('_execution_started', None)
            doc['_run'] = snapshot
            after = next(p for p in self.catalog(doc['id']) if p['id'] == 'ARC-204')
            verified = run.status == 'VERIFIED_SUCCESS' and after['price_cents'] == amount and after['version'] == before['version'] + 1
            doc['run'] = {'id': run.run_id, 'status': run.status, 'events': snapshot['trace'], 'usage': run.usage,
                          'before': before, 'after': after, 'mode': request.mode, 'verified': verified,
                          'repaired': any(e['type'] == 'REPAIR_EXECUTED' for e in snapshot['trace'])}
            doc.update(status='completed' if verified else 'failed', view='execution')
            doc['stages'].append({'type': 'execute', 'title': 'Cataloguswijziging gecontroleerd' if verified else 'Cataloguswijziging gestopt', 'at': now(),
                'detail': f"{before['price_cents']} → {after['price_cents']} cent · recordversie {after['version']}", 'run_id': run.run_id})
            doc['messages'].append({'role': 'assistant', 'text': 'De inkoopprijs is opgeslagen en onafhankelijk teruggelezen uit de democatalogus.' if verified else 'De wijziging is niet geverifieerd. Bekijk de uitvoering voordat je verdergaat.'})
        elif request.type == 'chat':
            text = request.text.strip()
            if not text:
                raise ValueError('Vul een vraag of opdracht in.')
            doc['messages'].append({'role': 'user', 'text': text})
            lower = text.lower()
            if any(x in lower for x in ('historie', 'gewijzigd', 'replay', 'bewijs')):
                doc['view'] = 'replay'
                reply = 'Hier zie je de opgeslagen stappen. Replay leest alleen de historie en voert niets opnieuw uit.'
            elif any(x in lower for x in ('catalogus', 'assortiment', 'producten', 'voorraad')) and not any(x in lower for x in ('bijwerk', 'update', 'wijzig')):
                doc['view'] = 'catalog'
                reply = 'Dit is de actuele catalogus van jouw geïsoleerde Noordlicht-werkruimte.'
            elif any(x in lower for x in ('controleer', 'analyseer', 'leverancier')) and doc['status'] == 'inbox':
                self.process(doc, Action(action_id=request.action_id, expected_revision=request.expected_revision, type='analyze'))
                return
            elif any(x in lower for x in ('bijwerk', 'update', 'prijs', 'wijzig')):
                doc['view'] = 'review' if doc['review_id'] else 'inbox'
                reply = 'Controleer de bron en bevestig de prijs per stuk. Gebruik daarna de knop Bijwerken en controleren.'
            else:
                reply = 'In deze taakgerichte demo kan ik de leveranciersupdate controleren, de catalogus tonen en wijzigingen terugkijken. Probeer een van die opdrachten.'
            doc['messages'].append({'role': 'assistant', 'text': reply})


router = APIRouter(include_in_schema=False)


@lru_cache
def service():
    return ShowcaseStore()


def guarded(call):
    try:
        return call()
    except KeyError:
        raise HTTPException(404, 'Werkruimte niet gevonden.') from None
    except ReviewConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get('/showcase')
def page():
    return FileResponse(WEB / 'showcase.html', headers={'Cache-Control': 'no-cache'})


@router.get('/research')
def research_page():
    return FileResponse(WEB / 'research.html', headers={'Cache-Control': 'no-cache'})


@router.get('/api/showcase/assets/{filename}')
@router.get('/api/research/assets/{filename}')
def asset(filename: str):
    if filename not in {'showcase.js', 'showcase.css', 'research.js', 'research.css'}:
        raise HTTPException(404, 'Onbekend bestand.')
    return FileResponse(WEB / 'assets' / filename, headers={'Cache-Control': 'no-cache'})


@router.post('/api/showcase/sessions')
def start(request: Start):
    return guarded(lambda: service().start(request))


@router.get('/api/showcase/sessions/{id}')
def get(id: UUID):
    return guarded(lambda: service().get(id))


@router.post('/api/showcase/sessions/{id}/actions')
def action(id: UUID, request: Action):
    return guarded(lambda: service().apply(id, request))


@router.get('/api/showcase/sessions/{id}/replay')
def replay(id: UUID):
    doc = guarded(lambda: service().get(id))
    return {'id': doc['id'], 'stages': doc['stages'], 'run': doc['run'], 'read_only': True, 'executions_triggered': 0}


@router.get('/api/showcase/sessions/{id}/export')
def export(id: UUID):
    return JSONResponse(guarded(lambda: service().get(id)), headers={'Content-Disposition': f'attachment; filename="noordlicht-{id}.json"'})
