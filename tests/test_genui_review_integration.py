"""Real ACRE runtime/graph/storage with deterministic embedding test doubles."""
import json
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from acre.semantic_retrieval.context import SharedEmbeddingManager
from acre.reference_app.edge.review_catalog import CONTACT_EXAMPLE
from acre.reference_app.edge.review_contracts import Command, EXAMPLE, ReviewInput
from acre.reference_app.edge.review_engine import extract_document
from acre.reference_app.edge.review_pipeline import ReviewPipeline, SchemaRequired, SemanticUnavailable
from acre.reference_app.edge.review_store import ReviewStore
from src.acre.developer_platform.runtime import DeveloperPlatformRuntime
from src.acre.public_api.engine import AcreDecisionEngine


class FixtureEmbeddings:
    model = 'fixture-encoder-not-gemma'
    dimensions = 256
    cache_namespace = 'fixture-encoder-v1'

    def __init__(self):
        self.calls = []

    def embed(self, texts, *, role='GENERIC'):
        self.calls.append((list(texts), role))
        result = []
        for text in texts:
            value = text.lower()
            row = [0.] * 256
            if 'other tasks outside' in value or 'schrijf python' in value:
                row[2] = 1.
            elif ('contact' in value or 'visitekaart' in value or '@' in value) and 'product information' not in value:
                row[1] = 1.
            else:
                row[0] = 1.
            row[3] = .1 if role == 'QUERY' else .05
            result.append(row)
        return result


@pytest.fixture
def pipeline():
    return ReviewPipeline(SharedEmbeddingManager(FixtureEmbeddings(), dimensions=256),
                          DeveloperPlatformRuntime(), AcreDecisionEngine())


def action(store, doc, value):
    return store.apply(doc['id'], Command(action_id=str(uuid4()), expected_revision=doc['revision'], action=value))


def test_cache_keeps_roles_amounts_identifiers_and_provider_namespaces_separate():
    provider = FixtureEmbeddings()
    manager = SharedEmbeddingManager(provider)
    texts = ['EUR 19,95', 'EUR 1995', 'AB-12', 'AB12']
    docs = manager.embed_many(texts, 'DOCUMENT')
    assert len(provider.calls) == 1
    queries = manager.embed_many(texts, 'QUERY')
    assert len(provider.calls) == 2
    assert docs[0].vector != queries[0].vector
    again = manager.embed_many(texts, 'QUERY')
    assert all(row.provenance == 'CACHE_HIT' for row in again)
    again[0].vector[0] = 999
    assert manager.embed_many([texts[0]], 'QUERY')[0].vector[0] != 999
    provider.cache_namespace = 'fixture-encoder-v2'
    manager.embed_many(texts, 'QUERY')
    assert len(provider.calls) == 3
    manager.embed_many([str(i) for i in range(520)], 'DOCUMENT')
    assert len(manager._role_cache) == 512


@pytest.mark.parametrize('content,instruction,schema,expected', [
    (EXAMPLE, 'Haal productgegevens op', 'product', 'clarify_price'),
    (CONTACT_EXAMPLE, 'Haal de contactgegevens uit dit visitekaartje', 'contact', 'review_fields'),
])
def test_semantic_schema_selection_native_run_and_grounded_graph(pipeline, content, instruction, schema, expected):
    doc = pipeline.create(ReviewInput(content=content, instruction=instruction))
    assert doc['schema']['id'] == schema
    assert doc['routing']['method'] == 'gemma'
    assert doc['routing']['model'] == 'fixture-encoder-not-gemma'
    assert doc['acre']['status'] == 'WAITING_FOR_USER'
    assert doc['acre_decision']['selected'] == expected
    run = pipeline.runtime.get(doc['acre']['run_id'])
    assert run.usage['model_calls'] == 0
    assert run.context['workflow']['completed'] == ['import_source', 'select_task_schema', 'extract_fields', 'build_graph']
    assert [e.data['step'] for e in run.trace if e.type == 'WORKFLOW_STEP_COMPLETED'] == run.context['workflow']['completed']
    graph = doc['graph']
    nodes = {n['id']: n for n in graph['nodes']}
    assert graph['metadata']['embedded_nodes'] > 0
    assert all(e['source'] in nodes and e['target'] in nodes for e in graph['edges'])
    for node in nodes.values():
        if node['attributes'].get('kind') == 'source_fragment':
            assert content[node['span'][0]:node['span'][1]] == node['value']
    assert any(e['relation'] == 'RENDERED_AS' for e in graph['edges'])
    assert any(e['relation'] == 'SUPPORTED_BY' for e in graph['edges'])
    assert all(e['attributes']['not_evidence_or_equivalence'] for e in graph['edges'] if e['relation'] == 'SEMANTICALLY_SIMILAR')


def test_unsupported_task_abstains_and_model_failure_is_not_hidden(pipeline):
    with pytest.raises(SchemaRequired):
        pipeline.create(ReviewInput(content='print(1)', instruction='Schrijf python code'))
    class Broken(FixtureEmbeddings):
        def embed(self, *args, **kwargs):
            raise RuntimeError('offline')
    pipeline._manager = SharedEmbeddingManager(Broken())
    with pytest.raises(SemanticUnavailable):
        pipeline.create(ReviewInput(content=EXAMPLE))
    doc = pipeline.create(ReviewInput(content=EXAMPLE, routing='rules'))
    assert doc['routing']['method'] == 'rules'
    assert doc['graph']['metadata']['embedded_nodes'] == 0
    assert doc['acre']['status'] == 'WAITING_FOR_USER'


def test_corrections_update_graph_index_and_durable_native_run(tmp_path, pipeline):
    store = ReviewStore(tmp_path / 'review.sqlite3', pipeline)
    doc = store.create(pipeline.create(ReviewInput(content=CONTACT_EXAMPLE, instruction='Extract contact details')))
    baseline = json.dumps(doc['baseline'])
    run_id = doc['acre']['run_id']
    doc = action(store, doc, {'type': 'confirm_singles'})
    assert doc['acre_decision']['selected'] == 'finish_review'
    doc = action(store, doc, {'type': 'correct_field', 'field_id': 'company', 'value': 'Human company'})
    graph = doc['graph']
    manual = next(n for n in graph['nodes'] if n['attributes'].get('kind') == 'human_value')
    assert manual['value'] == 'Human company'
    assert not any(e['source'] == manual['id'] and e['relation'] == 'SUPPORTED_BY' for e in graph['edges'])
    assert any(e['source'] == manual['id'] and e['relation'] == 'CORRECTS' for e in graph['edges'])
    assert store.search(doc['id'], 'contact')['searched_nodes'] == 5
    doc = action(store, doc, {'type': 'finalize'})
    assert doc['acre']['run_id'] == run_id
    assert doc['acre']['status'] == 'VERIFIED_SUCCESS'
    assert json.dumps(doc['baseline']) == baseline
    assert doc['graph']['metadata']['independent_source_truth_verified'] is False
    restored = ReviewPipeline(pipeline._manager, DeveloperPlatformRuntime(), AcreDecisionEngine())
    new_store = ReviewStore(store.path, restored)
    assert new_store.restore_runs() == 1
    assert restored.runtime.get(run_id).status == 'VERIFIED_SUCCESS'
    calls = len(pipeline._manager.provider.calls)
    doc = action(new_store, doc, {'type': 'reopen'})
    assert len(pipeline._manager.provider.calls) == calls  # Persisted node vectors are reused.
    assert restored.runtime.get(run_id).status == 'WAITING_FOR_USER'


def test_idempotent_actions_and_projection_failure_do_not_corrupt_store(tmp_path, pipeline, monkeypatch):
    store = ReviewStore(tmp_path / 'review.sqlite3', pipeline)
    doc = store.create(pipeline.create(ReviewInput(content=EXAMPLE)))
    cmd = Command(action_id=str(uuid4()), expected_revision=0, action={'type': 'confirm_singles'})
    next_doc = store.apply(doc['id'], cmd)
    count = len(pipeline.runtime.get(doc['acre']['run_id']).trace)
    assert store.apply(doc['id'], cmd) == next_doc
    assert len(pipeline.runtime.get(doc['acre']['run_id']).trace) == count
    def broken(*a, **kw):
        raise SemanticUnavailable('projection failed')
    monkeypatch.setattr(pipeline, 'project', broken)
    with pytest.raises(SemanticUnavailable):
        action(store, next_doc, {'type': 'correct_field', 'field_id': 'brand', 'value': 'Rollback'})
    assert store.get(doc['id']) == next_doc
    assert pipeline.runtime.get(doc['acre']['run_id']).context['workflow']['revision'] == 1


def test_cross_review_search_is_opt_in_and_keeps_namespaces_separate(tmp_path, pipeline):
    store = ReviewStore(tmp_path / 'review.sqlite3', pipeline)
    first = store.create(pipeline.create(ReviewInput(content=EXAMPLE)))
    second = store.create(pipeline.create(ReviewInput(content=CONTACT_EXAMPLE, instruction='contact details')))
    own = store.search(first['id'], 'prijs')
    assert all(row['review_id'] == first['id'] for row in own['results'])
    all_results = store.search(first['id'], 'contact', across=True)
    assert all_results['results'][0]['review_id'] == second['id']
    pipeline._manager.provider.cache_namespace = 'new-encoder-version'
    assert store.search(first['id'], 'contact', across=True)['searched_nodes'] == 0


def test_legacy_attach_preserves_values_and_source_without_refetch(tmp_path, pipeline):
    store = ReviewStore(tmp_path / 'review.sqlite3', pipeline)
    doc = store.create(extract_document(ReviewInput(content=EXAMPLE)))
    doc = action(store, doc, {'type': 'correct_field', 'field_id': 'brand', 'value': 'Prior correction'})
    baseline = doc['baseline']
    source = doc['source']
    doc = action(store, doc, {'type': 'integrate'})
    assert doc['fields'][1]['value'] == 'Prior correction'
    assert doc['source'] == source and doc['baseline'] == baseline
    assert doc['acre']['status'] == 'WAITING_FOR_USER'
    assert doc['graph']['metadata']['embedded_nodes'] > 0


def test_native_cancellation_is_durable_and_blocks_review_commands(tmp_path, pipeline):
    from acre.reference_app.edge.review_store import ReviewConflict
    store = ReviewStore(tmp_path / 'review.sqlite3', pipeline)
    doc = store.create(pipeline.create(ReviewInput(content=EXAMPLE)))
    run_id = doc['acre']['run_id']
    assert pipeline.runtime.cancel(run_id).status == 'CANCELLED'
    cancelled = store.get(doc['id'])
    assert cancelled['status'] == 'cancelled' and cancelled['revision'] == 1
    assert pipeline.runtime.cancel(run_id).status == 'CANCELLED'
    with pytest.raises(ReviewConflict, match='geannuleerd'):
        action(store, cancelled, {'type': 'confirm_singles'})
    new_pipeline = ReviewPipeline(pipeline._manager, DeveloperPlatformRuntime(), AcreDecisionEngine())
    restored = ReviewStore(store.path, new_pipeline)
    restored.restore_runs()
    assert new_pipeline.runtime.get(run_id).status == 'CANCELLED'
    assert new_pipeline.runtime.cancel(run_id).status == 'CANCELLED'


def test_client_workflow_metadata_does_not_claim_native_workflow_ownership():
    from src.acre.developer_platform.contracts import RunRecord
    runtime = DeveloperPlatformRuntime()
    run = RunRecord('custom', 'request', 'local', 'Ordinary run', 'MANAGED', [], 'NO_MODEL',
                    {'workflow': {'user_metadata': True}}, {})
    runtime.runs[run.run_id] = run
    assert runtime.cancel(run.run_id).status == 'CANCELLED'


def test_api_hides_vectors_and_has_live_search_and_native_run(tmp_path, pipeline, monkeypatch):
    from acre.reference_app.edge import review_api
    store = ReviewStore(tmp_path / 'review.sqlite3', pipeline)
    monkeypatch.setattr(review_api, 'store', lambda: store)
    app = FastAPI(); app.include_router(review_api.router)
    with TestClient(app) as client:
        path = '/api/genui/v2/review/sessions'
        response = client.post(path, json={'content': CONTACT_EXAMPLE, 'instruction': 'contact details'})
        assert response.status_code == 200, response.text
        doc = response.json()
        assert not any(key.startswith('_') for key in doc)
        assert client.get(path + '/' + doc['id'] + '/search?q=contact').status_code == 200
        assert client.get(path + '/' + doc['id'] + '/search?q=').status_code == 422
        assert pipeline.runtime.get(doc['acre']['run_id']).run_id == doc['acre']['run_id']
