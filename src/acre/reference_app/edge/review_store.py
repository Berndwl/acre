"""Durable human review with optimistic concurrency and idempotent commands."""
import hashlib
import json
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from uuid import uuid4

from .review_contracts import Command
from .review_engine import MONEY, money, basis, patterns


class ReviewConflict(ValueError):
    pass


class ReviewStore:
    def __init__(self, path, pipeline=None):
        self.path = Path(path)
        self._pipeline = pipeline

    @property
    def pipeline(self):
        if self._pipeline is None:
            from .review_pipeline import get_pipeline
            self._pipeline = get_pipeline()
        return self._pipeline

    @contextmanager
    def connection(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(self.path, timeout=10)
        try:
            con.execute("CREATE TABLE IF NOT EXISTS reviews (id TEXT PRIMARY KEY, body TEXT NOT NULL, updated_at TEXT NOT NULL)")
            con.execute("CREATE TABLE IF NOT EXISTS commands (review_id TEXT NOT NULL, action_id TEXT NOT NULL, request_hash TEXT NOT NULL, result TEXT NOT NULL, PRIMARY KEY(review_id,action_id))")
            con.execute("CREATE TABLE IF NOT EXISTS review_runs (run_id TEXT PRIMARY KEY, review_id TEXT NOT NULL UNIQUE, snapshot TEXT NOT NULL)")
            con.execute("CREATE TABLE IF NOT EXISTS review_embeddings (review_id TEXT NOT NULL, node_id TEXT NOT NULL, namespace TEXT NOT NULL, body TEXT NOT NULL, PRIMARY KEY(review_id,node_id))")
            con.commit()
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    def create(self, document):
        with self.connection() as con:
            con.execute("INSERT INTO reviews VALUES (?,?,?)", (document["id"], json.dumps(document), document["source"]["created_at"]))
            self.save_integration(con, document)
        self.publish(document)
        return document

    def publish(self, doc):
        if '_acre_snapshot' in doc:
            self.pipeline.publish(doc)
            self.pipeline.runtime.register_workflow_owner(doc['acre']['run_id'], lambda id=doc['id']: self.cancel_from_runtime(id))

    def cancel_from_runtime(self, review_id):
        doc = self.get(review_id)
        if doc['status'] not in {'cancelled', 'finalized'}:
            doc = self.apply(review_id, Command(action_id=str(uuid4()), expected_revision=doc['revision'], action={'type': 'cancel'}))
        return self.pipeline.runtime.get(doc['acre']['run_id'])

    @staticmethod
    def save_integration(con, doc):
        if '_acre_snapshot' not in doc:
            return
        snapshot = doc['_acre_snapshot']
        con.execute('INSERT INTO review_runs VALUES (?,?,?) ON CONFLICT(run_id) DO UPDATE SET snapshot=excluded.snapshot',
                    (snapshot['run_id'], doc['id'], json.dumps(snapshot)))
        con.execute('DELETE FROM review_embeddings WHERE review_id=?', (doc['id'],))
        con.executemany('INSERT INTO review_embeddings VALUES (?,?,?,?)',
            [(doc['id'], row['node_id'], row['namespace'], json.dumps(row)) for row in doc.get('_semantic_index', [])])

    def restore_runs(self):
        with self.connection() as con:
            snapshots = con.execute('SELECT snapshot FROM review_runs').fetchall()
        for snapshot, in snapshots:
            data = json.loads(snapshot)
            self.pipeline.runtime.restore_workflow(data)
            review_id = data['context']['workflow']['id']
            self.pipeline.runtime.register_workflow_owner(data['run_id'], lambda id=review_id: self.cancel_from_runtime(id))
        return len(snapshots)

    @staticmethod
    def read(con, review_id):
        row = con.execute("SELECT body FROM reviews WHERE id=?", (review_id,)).fetchone()
        if not row:
            raise KeyError(review_id)
        return json.loads(row[0])

    def get(self, review_id):
        with self.connection() as con:
            doc = self.read(con, review_id)
        self.publish(doc)
        return doc

    def recent(self):
        with self.connection() as con:
            rows = con.execute("SELECT body,updated_at FROM reviews ORDER BY updated_at DESC LIMIT 20").fetchall()
        return [{"id": d["id"], "status": d["status"], "revision": d["revision"], "title": next((f["value"] or next((c["value"] for c in f["candidates"]), None) for f in d["fields"] if f["id"] in {"product_name", "person_name"}), None) or "Broncontrole", "updated_at": timestamp} for body, timestamp in rows for d in [json.loads(body)]]

    def apply(self, review_id, command: Command):
        encoded = command.model_dump_json()
        request_hash = hashlib.sha256(encoded.encode()).hexdigest()
        with self.connection() as con:
            con.execute("BEGIN IMMEDIATE")
            prior = con.execute("SELECT request_hash,result FROM commands WHERE review_id=? AND action_id=?", (review_id, command.action_id)).fetchone()
            if prior:
                if prior[0] != request_hash:
                    raise ReviewConflict("Deze actie-ID is al gebruikt voor een andere opdracht")
                return json.loads(prior[1])
            doc = self.read(con, review_id)
            if doc["revision"] != command.expected_revision:
                raise ReviewConflict("Deze controle is inmiddels gewijzigd; de nieuwste versie is geladen")
            action = command.action.model_dump()
            kind = action["type"]
            if doc['status'] == 'cancelled':
                raise ReviewConflict('Deze ACRE-run is geannuleerd. Start een nieuwe broncontrole.')
            if doc["status"] == "finalized" and kind not in {"reopen", "integrate"}:
                raise ReviewConflict("Heropen de controle voordat je waarden wijzigt")
            before = [{"id": f["id"], "status": f["status"], "value": f["value"], "selected_id": f["selected_id"], "normalized": f.get("normalized")} for f in doc["fields"]]

            def accept(field, candidate):
                field.update(status="confirmed", value=candidate["value"], selected_id=candidate["id"], normalized=candidate["normalized"])

            if kind in {"accept_candidate", "correct_field", "skip_field"}:
                field = next(f for f in doc["fields"] if f["id"] == action["field_id"])
                if kind == "accept_candidate":
                    candidate = next((c for c in field["candidates"] if c["id"] == action["candidate_id"]), None)
                    if candidate is None:
                        raise ValueError("Deze kandidaat hoort niet bij het veld")
                    accept(field, candidate)
                elif kind == "correct_field":
                    normalized = money(action["value"]) if field["id"] == "price" else None
                    if field["id"] == "price" and (not normalized or len(list(MONEY.finditer(action["value"]))) != 1):
                        raise ValueError("Vul één prijs met valuta in, bijvoorbeeld EUR 19.95 per stuk")
                    if normalized:
                        normalized["basis"] = basis(action["value"])
                    field.update(status="corrected", value=action["value"], selected_id=None, normalized=normalized)
                else:
                    field.update(status="skipped", value=None, selected_id=None, normalized=None)
            elif kind == "confirm_singles":
                for field in doc["fields"]:
                    if field["status"] == "proposed" and len(field["candidates"]) == 1:
                        accept(field, field["candidates"][0])
            elif kind == "finalize":
                if any(f["status"] not in {"confirmed", "corrected", "skipped"} for f in doc["fields"]):
                    raise ValueError("Bevestig, corrigeer of sla ieder veld over voordat je afrondt")
                doc["status"] = "finalized"
            elif kind == "reopen":
                if doc["status"] != "finalized":
                    raise ValueError("Deze controle is al geopend")
                doc["status"] = "reviewing"
            elif kind == 'integrate' and '_acre_snapshot' in doc:
                raise ValueError('Deze controle is al gekoppeld')
            elif kind == 'cancel':
                if '_acre_snapshot' not in doc:
                    raise ValueError('Deze controle heeft geen ACRE-run')
                doc['status'] = 'cancelled'
            doc["revision"] += 1
            now = datetime.now(timezone.utc).isoformat()
            after = [{"id": f["id"], "status": f["status"], "value": f["value"], "selected_id": f["selected_id"], "normalized": f.get("normalized")} for f in doc["fields"]]
            doc["events"].append({"action_id": command.action_id, "revision": doc["revision"], "at": now, "action": action, "before": before, "after": after})
            if kind == 'integrate':
                self.pipeline.attach(doc)
            elif '_acre_snapshot' in doc:
                self.pipeline.project(doc, action=action)
            else:
                doc["patterns"] = patterns(doc)
            result = json.dumps(doc)
            con.execute("UPDATE reviews SET body=?,updated_at=? WHERE id=?", (result, now, review_id))
            con.execute("INSERT INTO commands VALUES (?,?,?,?)", (review_id, command.action_id, request_hash, result))
            self.save_integration(con, doc)
        self.publish(doc)
        return doc

    def search(self, review_id, query, across=False):
        from acre.developer_platform.embeddings import provider_namespace
        if not query.strip():
            raise ValueError('Vul een zoekvraag in')
        doc = self.get(review_id)
        if doc.get('routing', {}).get('method') != 'gemma':
            raise ValueError('Deze controle heeft geen Gemma-index. Maak een controle met Gemma of koppel de oude controle.')
        manager = self.pipeline.manager()
        namespace = provider_namespace(manager.provider)
        try:
            context = manager.embed_many([query], 'QUERY')[0]
        except Exception as exc:
            from .review_pipeline import SemanticUnavailable
            raise SemanticUnavailable(f'Semantisch zoeken is niet beschikbaar ({type(exc).__name__}).') from exc
        with self.connection() as con:
            rows = con.execute('SELECT e.review_id,e.body FROM review_embeddings e JOIN reviews r ON r.id=e.review_id WHERE e.namespace=? AND (? OR e.review_id=?) ORDER BY r.updated_at DESC LIMIT 5000',
                               (namespace, bool(across), review_id)).fetchall()
        results = []
        for related_id, body in rows:
            row = json.loads(body)
            if len(row['vector']) != len(context.vector):
                continue
            score = sum(a * b for a, b in zip(context.vector, row['vector']))
            results.append({'review_id': related_id, **{key: value for key, value in row.items() if key != 'vector'}, 'score': round(score, 5)})
        return {'method': 'gemma', 'score_kind': 'cosine_similarity_not_evidence', 'namespace': namespace,
                'query_cache_hit': context.provenance == 'CACHE_HIT', 'searched_nodes': len(rows),
                'results': sorted(results, key=lambda row: (-row['score'], row['review_id'], row['node_id']))[:6]}

    def export(self, review_id, training=False):
        from .review_pipeline import public_document
        doc = self.get(review_id)
        if doc["status"] != "finalized":
            raise ReviewConflict("Rond de controle af voordat je exporteert")
        if not training:
            return public_document(doc)
        return {"format": "acre.review.training/1", "label_origin": "human_review_not_independent_ground_truth", "review_id": doc["id"], "revision": doc["revision"], "source": doc["source"], "extractor": doc["diagnostics"], "baseline": doc["baseline"], "targets": [{"field_id": f["id"], "value": f["value"], "normalized": f.get("normalized"), "status": f["status"], "candidate_id": f["selected_id"]} for f in doc["fields"]], "events": doc["events"], 'schema': doc.get('schema'), 'routing': doc.get('routing'), 'graph': doc.get('graph'), 'acre_run_id': doc.get('acre', {}).get('run_id')}
