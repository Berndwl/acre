"""Recorded presentation experiments and separate, idempotent human judgments."""
import json
from pathlib import Path
import sqlite3
from typing import Literal
from uuid import UUID

from pydantic import Field
from .contracts import Contract


class ExperimentRating(Contract):
    action_id: UUID = Field(strict=False)
    expected_revision: int = Field(ge=0)
    variant: Literal['explicit', 'rules', 'gemma', 'llm']
    rating: Literal['helpful', 'unnecessary', 'wrong']
    note: str = Field(default='', max_length=1000)
    reviewer_kind: Literal['human', 'agent_test'] = 'human'


class RatingConflict(ValueError):
    pass


class ExperimentStore:
    def __init__(self, path=None):
        self.path = Path(path) if path else Path(__file__).resolve().parents[4] / '.cache/genui-experiments.sqlite3'
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS experiments (id TEXT PRIMARY KEY, document TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS ratings (experiment_id TEXT, action_id TEXT, payload TEXT, result TEXT, PRIMARY KEY(experiment_id,action_id))')

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    def put(self, doc):
        with self.connect() as db:
            db.execute('INSERT INTO experiments VALUES (?,?)', (doc['id'], json.dumps(doc, ensure_ascii=False)))

    def get(self, id):
        with self.connect() as db:
            row = db.execute('SELECT document FROM experiments WHERE id=?', (str(id),)).fetchone()
        if row is None:
            raise KeyError(str(id))
        return json.loads(row[0])

    def recent(self):
        with self.connect() as db:
            rows = db.execute('SELECT document FROM experiments ORDER BY rowid DESC LIMIT 20').fetchall()
        return [{key: doc[key] for key in ('id', 'prompt', 'created_at')} for row in rows for doc in [json.loads(row[0])]]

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
            if row is None:
                raise KeyError(str(id))
            doc = json.loads(row[0])
            if doc['revision'] != command.expected_revision:
                raise RatingConflict('Deze proef is gewijzigd. Herlaad de beoordeling.')
            result = next(r for r in doc['results'] if r['variant'] == command.variant)
            if result['status'] != 'ok':
                raise RatingConflict('Alleen een uitgevoerde variant kan worden beoordeeld.')
            doc['annotations'].append({'revision': doc['revision'] + 1, **command.model_dump(mode='json'),
                'provenance': 'HUMAN_REVIEW_NOT_INDEPENDENT_TRUTH' if command.reviewer_kind == 'human' else 'AGENT_TEST_NOT_HUMAN_LABEL'})
            doc['revision'] += 1
            serialized = json.dumps(doc, ensure_ascii=False)
            db.execute('UPDATE experiments SET document=? WHERE id=?', (serialized, str(id)))
            db.execute('INSERT INTO ratings VALUES (?,?,?,?)', (str(id), str(command.action_id), payload, serialized))
        return doc
