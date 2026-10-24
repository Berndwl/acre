"""Durable independent conversations, bounded continuations and labeled reviews."""
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from pydantic import Field, model_validator

from .contracts import Contract
from .experiment_store import ExperimentStore, RatingConflict


ROUTES = [
    {'id': 'explicit', 'title': 'Expliciete toolcalling', 'description': 'E4B kiest de presentatie via get_bike_rentals of present_data.'},
    {'id': 'observer', 'title': 'Observer op de stream', 'description': 'Vraag, neutrale bron en complete tekstfragmenten bepalen de UI; geen extra LLM-call.'},
    {'id': 'adaptive', 'title': 'Hybride met onthouding', 'description': 'Dezelfde observer; alleen bij onthouding één extra E4B-presentatieaanvraag na het antwoord.'},
    {'id': 'acre', 'title': 'ACRE bestuurt de data', 'description': 'Native managed ACRE-run haalt de bron op en controleert die. GenUI kiest daarna de presentatie; E4B kiest alleen een brongebonden uitlegvariant.'},
]


class LiveTrialRequest(Contract):
    prompt: str = Field(min_length=1, max_length=2000)
    action_id: UUID = Field(strict=False)
    trial_id: UUID | None = Field(default=None, strict=False)
    expected_revision: int | None = Field(default=None, ge=0)
    observer_backend: Literal['rules', 'gemma'] = 'rules'
    max_tokens: int = Field(default=384, ge=64, le=768)
    order_seed: int = Field(default=0, ge=0, le=10000)
    routes: list[Literal['explicit', 'observer', 'adaptive', 'acre']] = Field(default_factory=lambda: [r['id'] for r in ROUTES], min_length=1, max_length=4)

    @model_validator(mode='after')
    def coherent(self):
        if not self.prompt.strip() or len(set(self.routes)) != len(self.routes) or (self.trial_id is None) != (self.expected_revision is None):
            raise ValueError('Gebruik een niet-lege vraag; een vervolg vereist proef-ID en revisie.')
        return self


class LiveRating(Contract):
    action_id: UUID = Field(strict=False)
    expected_revision: int = Field(ge=0)
    variant: Literal['explicit', 'observer', 'adaptive', 'acre']
    turn_index: int = Field(ge=0)
    rating: Literal['helpful', 'unnecessary', 'wrong']
    task_success: bool | None = None
    task_seconds: float | None = Field(default=None, ge=0, le=86400)
    note: str = Field(default='', max_length=1000)
    reviewer_kind: Literal['human', 'agent_test'] = 'human'


class LiveTrialStore(ExperimentStore):
    def __init__(self, path=None):
        super().__init__(path or Path(__file__).resolve().parents[4] / '.cache/genui-live-trials.sqlite3')
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS live_actions (action_id TEXT PRIMARY KEY, trial_id TEXT, payload TEXT)')

    def recover(self):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            for id, raw in db.execute('SELECT id,document FROM experiments').fetchall():
                doc = json.loads(raw)
                if doc['status'] == 'running':
                    doc.update(status='cancelled', error='Server herstart tijdens proef. Start een nieuwe beurt.')
                    for result in doc['results']:
                        if result['turns'] and result['turns'][-1]['status'] == 'running':
                            result['turns'][-1]['status'] = 'cancelled'
                    db.execute('UPDATE experiments SET document=? WHERE id=?', (json.dumps(doc, ensure_ascii=False), id))

    def begin(self, request):
        payload = request.model_dump_json()
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            previous = db.execute('SELECT trial_id,payload FROM live_actions WHERE action_id=?', (str(request.action_id),)).fetchone()
            if previous:
                if previous[1] != payload:
                    raise RatingConflict('Deze actie-ID is al gebruikt voor een andere vraag.')
                raw = db.execute('SELECT document FROM experiments WHERE id=?', (previous[0],)).fetchone()[0]
                doc = json.loads(raw)
                if doc['status'] == 'running':
                    raise RatingConflict('Deze proef draait al. Open de opgeslagen proef voordat je opnieuw verstuurt.')
                return doc, True
            if request.trial_id:
                row = db.execute('SELECT document FROM experiments WHERE id=?', (str(request.trial_id),)).fetchone()
                if not row:
                    raise KeyError(str(request.trial_id))
                doc = json.loads(row[0])
                if doc['status'] == 'running' or doc['revision'] != request.expected_revision:
                    raise RatingConflict('Deze proef draait of is gewijzigd. Herlaad de proef.')
                if len(doc['prompts']) >= 8:
                    raise RatingConflict('Maximaal acht beurten per proef. Start een nieuw gesprek.')
                if doc['observer_backend'] != request.observer_backend:
                    raise RatingConflict('Houd dezelfde observer aan binnen een proef; start een nieuw gesprek om te wisselen.')
                if doc.get('order_seed', 0) != request.order_seed:
                    raise RatingConflict('Houd dezelfde uitvoervolgorde-seed aan binnen een proef.')
                if [r['variant'] for r in doc['results']] != request.routes:
                    raise RatingConflict('Houd dezelfde routes aan binnen een proef; start een nieuw gesprek om te wisselen.')
            else:
                doc = {'id': str(uuid4()), 'revision': 0, 'created_at': datetime.now(timezone.utc).isoformat(),
                       'prompt': request.prompt, 'prompts': [], 'observer_backend': request.observer_backend, 'order_seed': request.order_seed,
                       'protocol_version': 'genui-live/3',
                       'results': [{'variant': route, 'status': 'pending', 'turns': []} for route in request.routes], 'annotations': [],
                       'scope': 'live_end_to_end_independent_conversations', 'independent_quality_benchmark': False,
                       'note': 'Echte afzonderlijke modelgesprekken, geen replay. Routes draaien na elkaar; metingen starten per route. Modelcache en context kunnen verschillen. Taakduur en nut vereisen menselijke beoordeling.'}
            doc = deepcopy(doc)
            doc['revision'] += 1
            doc.update(status='running', active_action_id=str(request.action_id))
            doc.pop('error', None)
            doc['prompts'].append(request.prompt)
            doc['request'] = request.model_dump(mode='json')
            index = len(doc['prompts']) - 1
            ids = [r['variant'] for r in doc['results']]
            offset = (index + doc.get('order_seed', 0)) % len(ids)
            doc['order'] = ids[offset:] + ids[:offset]
            for result in doc['results']:
                result['turns'].append({'index': index, 'prompt': request.prompt, 'status': 'pending', 'text': '', 'ui': None,
                                        'model_calls': 0, 'extra_model_calls': 0, 'events': [], 'checks': [], 'usage': [], 'ui_updates': 0})
                result['status'] = 'pending'
            db.execute('INSERT INTO experiments VALUES (?,?) ON CONFLICT(id) DO UPDATE SET document=excluded.document', (doc['id'], json.dumps(doc, ensure_ascii=False)))
            db.execute('INSERT INTO live_actions VALUES (?,?,?)', (str(request.action_id), doc['id'], payload))
        return doc, False

    def finish(self, doc):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            raw = db.execute('SELECT document FROM experiments WHERE id=?', (doc['id'],)).fetchone()[0]
            stored = json.loads(raw)
            if stored['revision'] != doc['revision'] or stored['active_action_id'] != doc['active_action_id']:
                raise RatingConflict('De proef is tijdens uitvoering gewijzigd.')
            db.execute('UPDATE experiments SET document=? WHERE id=?', (json.dumps(doc, ensure_ascii=False), doc['id']))

    def recent(self):
        with self.connect() as db:
            rows = db.execute('SELECT document FROM experiments ORDER BY rowid DESC LIMIT 20').fetchall()
        return [{key: doc[key] for key in ('id', 'prompt', 'created_at', 'status', 'revision')} for row in rows for doc in [json.loads(row[0])]]

    def rate(self, id, command):
        payload = command.model_dump_json()
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            previous = db.execute('SELECT payload,result FROM ratings WHERE experiment_id=? AND action_id=?', (str(id), str(command.action_id))).fetchone()
            if previous:
                if previous[0] != payload:
                    raise RatingConflict('Deze actie-ID hoort al bij een andere beoordeling.')
                return json.loads(previous[1])
            row = db.execute('SELECT document FROM experiments WHERE id=?', (str(id),)).fetchone()
            if not row:
                raise KeyError(str(id))
            doc = json.loads(row[0])
            result = next(r for r in doc['results'] if r['variant'] == command.variant)
            if (doc['status'] == 'running' or doc['revision'] != command.expected_revision
                    or command.turn_index >= len(result['turns']) or result['turns'][command.turn_index]['status'] != 'ok'):
                raise RatingConflict('Beoordeel een afgeronde beurt met de actuele proefrevisie.')
            doc['revision'] += 1
            doc['annotations'].append({**command.model_dump(mode='json'), 'revision': doc['revision'],
                'provenance': 'HUMAN_REVIEW_NOT_INDEPENDENT_TRUTH' if command.reviewer_kind == 'human' else 'AGENT_TEST_NOT_HUMAN_LABEL'})
            raw = json.dumps(doc, ensure_ascii=False)
            db.execute('UPDATE experiments SET document=? WHERE id=?', (raw, str(id)))
            db.execute('INSERT INTO ratings VALUES (?,?,?,?)', (str(id), str(command.action_id), payload, raw))
        return doc
