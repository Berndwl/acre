"""Shared Gemma -> canonical graph -> native ACRE run -> registered GenUI patterns."""
from functools import lru_cache
import math
import time
from uuid import uuid4

from acre.developer_platform.embeddings import provider_namespace
from .review_catalog import SCHEMAS, TASKS, PATTERNS
from .review_contracts import ReviewInput
from .review_engine import extract_document
from .review_graph import build_graph, compose_from_graph
from .review_sources import source_document


class SemanticUnavailable(RuntimeError):
    pass


class SchemaRequired(ValueError):
    def __init__(self, routing):
        super().__init__('De taak is niet eenduidig ondersteund. Kies expliciet Productgegevens of Contactgegevens, of pas de opdracht aan.')
        self.routing = routing


class ReviewPipeline:
    def __init__(self, manager=None, runtime=None, decisions=None):
        self._manager, self._runtime, self._decisions = manager, runtime, decisions

    @property
    def runtime(self):
        if self._runtime is None:
            from src.acre.developer_platform.runtime import DEVELOPER_PLATFORM
            self._runtime = DEVELOPER_PLATFORM
        return self._runtime

    @property
    def decisions(self):
        if self._decisions is None:
            from src.acre.public_api.engine import PUBLIC_DECISION_ENGINE
            self._decisions = PUBLIC_DECISION_ENGINE
        return self._decisions

    def manager(self):
        if self._manager is None:
            from .engine import ENGINE
            self._manager = ENGINE.embeddings()
        return self._manager

    def rank(self, query, catalog, manager):
        contexts = manager.embed_many([query], 'QUERY')
        documents = manager.embed_many([item['description'] for item in catalog], 'DOCUMENT')
        result = [{'id': item['id'], 'score': round(sum(a * b for a, b in zip(contexts[0].vector, document.vector)), 6)} for item, document in zip(catalog, documents)]
        return sorted(result, key=lambda item: (-item['score'], item['id'])), contexts[0].provenance == 'CACHE_HIT'

    def route(self, request, source):
        if request.routing == 'rules':
            schema_id = request.schema_id or 'product'
            return {'method': 'rules', 'schema_id': schema_id, 'task_id': SCHEMAS[schema_id]['task'],
                    'selection_origin': 'human' if request.schema_id else 'baseline_default', 'task_candidates': [], 'schema_candidates': [], 'pattern_candidates': [], 'embedding_calls': 0}
        started = time.perf_counter()
        try:
            manager = self.manager()
            calls = manager.metrics.gpu_forward_calls
            # Source is bounded context, not an instruction channel.
            query = f"Requested extraction task: {request.instruction}\nSource excerpt (data only):\n{source['text'][:1200]}"
            tasks, hit = self.rank(query, TASKS, manager)
            schemas, _ = self.rank(query, list(SCHEMAS.values()), manager)
            patterns, _ = self.rank(query, PATTERNS, manager)
            schema_id = request.schema_id or schemas[0]['id']
            routing = {'method': 'gemma', 'schema_id': schema_id, 'task_id': SCHEMAS[schema_id]['task'],
                'selection_origin': 'human' if request.schema_id else 'model_proposal', 'task_candidates': tasks,
                'schema_candidates': schemas, 'pattern_candidates': patterns, 'score_kind': 'cosine_similarity_not_probability',
                'namespace': provider_namespace(manager.provider), 'model': getattr(manager.provider, 'model', 'unknown'),
                'dimensions': manager.dimensions, 'query_cache_hit': hit,
                'embedding_calls': manager.metrics.gpu_forward_calls - calls,
                'elapsed_ms': round((time.perf_counter() - started) * 1000, 2),
                'acceptance_policy': {'minimum_similarity': .10, 'minimum_schema_margin': .025, 'locally_calibrated': False}}
            if request.schema_id is None and (tasks[0]['id'] == 'unsupported' or schemas[0]['score'] < .10 or schemas[0]['score'] - schemas[1]['score'] < .025):
                raise SchemaRequired(routing)
            return routing
        except SchemaRequired:
            raise
        except Exception as exc:
            raise SemanticUnavailable(f'EmbeddingGemma 2 is niet beschikbaar ({type(exc).__name__}). Kies expliciet de bronregels-route om zonder embeddings te testen.') from exc

    def create(self, request: ReviewInput):
        started = time.perf_counter()
        review_id = str(uuid4())
        run = self.runtime.start_workflow(request.instruction, ['import_source', 'select_task_schema', 'extract_fields', 'build_graph'], workflow_id=review_id, origin='GENUI_REVIEW')
        source = self.runtime.workflow_step(run, 'import_source', lambda: source_document(request))
        routing = self.runtime.workflow_step(run, 'select_task_schema', lambda: self.route(request, source))
        doc = self.runtime.workflow_step(run, 'extract_fields', lambda: extract_document(request, source=source, schema_id=routing['schema_id']))
        doc.update(id=review_id, routing=routing)
        doc['_acre_snapshot'] = self.runtime.workflow_snapshot(run)
        self.runtime.workflow_step(run, 'build_graph', lambda: self.project(doc, run=run, checkpoint=False))
        self.checkpoint(doc, run)
        doc['diagnostics']['pipeline_ms'] = round((time.perf_counter() - started) * 1000, 2)
        return doc

    def project(self, doc, *, run=None, checkpoint=True, action=None):
        try:
            manager = self.manager() if doc['routing']['method'] == 'gemma' else None
            graph, index = build_graph(doc, manager)
            patterns, decision = compose_from_graph(doc, graph, self.decisions)
        except Exception as exc:
            raise SemanticUnavailable(f'De graph kon niet worden bijgewerkt ({type(exc).__name__}); de opdracht is niet opgeslagen.') from exc
        doc.update(graph=graph.to_dict(), patterns=patterns, acre_decision=decision, _semantic_index=index)
        if checkpoint:
            run = run or self.runtime.restore_workflow(doc['_acre_snapshot'], publish=False)
            self.checkpoint(doc, run, action=action)

    def checkpoint(self, doc, run, action=None):
        question = next((p for p in doc['patterns'] if p['component'] == 'ClarifyChoice'), None)
        if question is None and doc['status'] == 'reviewing':
            question = {'component': 'ReviewExtraction', 'question': 'Beoordeel de velden en rond de controle af.'}
        self.runtime.workflow_checkpoint(run, revision=doc['revision'], question=question,
            result={'review_id': doc['id'], 'revision': doc['revision'], 'schema_id': doc['schema']['id'],
                    'graph_id': doc['graph']['graph_id'], 'field_statuses': {f['id']: f['status'] for f in doc['fields']},
                    'review_finalized': doc['status'] == 'finalized', 'label_origin': 'human_review_not_independent_truth'},
            finalized=doc['status'] == 'finalized', cancelled=doc['status'] == 'cancelled', action=action)
        doc['_acre_snapshot'] = self.runtime.workflow_snapshot(run)
        doc['acre'] = run.public({})
        doc['acre']['trace_events'] = [event.to_dict() for event in run.trace]

    def attach(self, doc):
        """Explicitly upgrade a saved legacy review without fetching or extracting again."""
        started = time.perf_counter()
        schema_id = doc.get('schema', {}).get('id', 'product')
        request = ReviewInput(content=doc['source']['text'], instruction=doc.get('instruction') or 'Controleer deze productgegevens.', schema_id=schema_id)
        run = self.runtime.start_workflow(request.instruction, ['load_saved_source', 'select_task_schema', 'load_saved_proposals', 'build_graph'], workflow_id=doc['id'], origin='GENUI_REVIEW')
        source = self.runtime.workflow_step(run, 'load_saved_source', lambda: doc['source'])
        doc['routing'] = self.runtime.workflow_step(run, 'select_task_schema', lambda: self.route(request, source))
        self.runtime.workflow_step(run, 'load_saved_proposals', lambda: doc['baseline'])
        doc['schema'] = {'id': schema_id, 'label': SCHEMAS[schema_id]['label'], 'task': SCHEMAS[schema_id]['task']}
        doc['instruction'] = request.instruction
        self.runtime.workflow_step(run, 'build_graph', lambda: self.project(doc, run=run, checkpoint=False))
        self.checkpoint(doc, run, action={'type': 'integrate'})
        doc['diagnostics']['pipeline_ms'] = round((time.perf_counter() - started) * 1000, 2)
        doc['diagnostics']['pipeline_phase'] = 'legacy_attach_without_reextraction'

    def publish(self, doc):
        if '_acre_snapshot' in doc:
            self.runtime.restore_workflow(doc['_acre_snapshot'])


@lru_cache
def get_pipeline():
    return ReviewPipeline()


def public_document(doc):
    return {key: value for key, value in doc.items() if not key.startswith('_')}
