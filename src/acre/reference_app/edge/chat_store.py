"""Durable recorded turns and optimistic, idempotent clarification actions."""
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
from threading import RLock


class ChatConflict(ValueError):
    pass


class ChatStore:
    def __init__(self, path=None):
        self.path = Path(path) if path else Path(__file__).resolve().parents[4] / '.cache/genui-chat.sqlite3'
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = RLock()
        with self.connection() as db:
            db.execute('CREATE TABLE IF NOT EXISTS chat_turns (id TEXT PRIMARY KEY, document TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS chat_actions (turn_id TEXT, id TEXT, payload TEXT, result TEXT, PRIMARY KEY(turn_id,id))')

    def connection(self):
        return sqlite3.connect(self.path, timeout=10)

    def put(self, doc):
        with self.lock, self.connection() as db:
            db.execute('INSERT INTO chat_turns VALUES (?,?) ON CONFLICT(id) DO UPDATE SET document=excluded.document', (doc['id'], json.dumps(doc, ensure_ascii=False)))

    def get(self, id):
        with self.connection() as db:
            row = db.execute('SELECT document FROM chat_turns WHERE id=?', (str(id),)).fetchone()
        if row is None:
            raise KeyError(str(id))
        return json.loads(row[0])

    def recent(self):
        with self.connection() as db:
            rows = db.execute('SELECT document FROM chat_turns ORDER BY rowid DESC LIMIT 20').fetchall()
        return [{'id': d['id'], 'prompt': d['prompt'], 'status': d['status'], 'model': d['model']} for row in rows for d in [json.loads(row[0])]]

    def snapshots(self):
        with self.connection() as db:
            rows = db.execute('SELECT document FROM chat_turns').fetchall()
        return [json.loads(row[0]) for row in rows]

    def answer(self, id, command, checkpoint):
        payload = command.model_dump_json()
        with self.lock, self.connection() as db:
            db.execute('BEGIN IMMEDIATE')
            old = db.execute('SELECT payload,result FROM chat_actions WHERE turn_id=? AND id=?', (str(id), str(command.action_id))).fetchone()
            if old:
                if old[0] != payload:
                    raise ChatConflict('Actie-ID is al gebruikt voor een ander antwoord.')
                return json.loads(old[1])
            row = db.execute('SELECT document FROM chat_turns WHERE id=?', (str(id),)).fetchone()
            if not row:
                raise KeyError(str(id))
            doc = json.loads(row[0])
            if doc['revision'] != command.expected_revision or doc['status'] != 'waiting_for_user' or not doc.get('ui') or doc['ui']['kind'] != 'clarify':
                raise ChatConflict('Deze vraag is al beantwoord, geannuleerd of gewijzigd.')
            doc['revision'] += 1
            doc.update(status='answered', answer=command.answer.strip())
            checkpoint(doc)
            assistant = doc.get('text') or ''
            if doc['ui']['question'] not in assistant:
                assistant += '\n' + doc['ui']['question']
            history = deepcopy(doc['history']) + [{'role': 'user', 'content': doc['prompt']}, {'role': 'assistant', 'content': assistant.strip()[:4000]}]
            # Keep one bounded context window; no model tool messages are accepted from a client.
            history = history[-6:]
            while history and sum(len(m['content']) for m in history) + len(command.answer) > 7000:
                history.pop(0)
            result = {'prompt': command.answer.strip(), 'history': history, 'turn': doc}
            db.execute('UPDATE chat_turns SET document=? WHERE id=?', (json.dumps(doc, ensure_ascii=False), str(id)))
            db.execute('INSERT INTO chat_actions VALUES (?,?,?,?)', (str(id), str(command.action_id), payload, json.dumps(result, ensure_ascii=False)))
        return result
