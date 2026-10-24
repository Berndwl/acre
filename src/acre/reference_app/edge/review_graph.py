"""Canonical ACRE graph, grounded edges and explicitly non-authoritative kNN links."""
import hashlib

import numpy as np

from acre.structured_semantics.canonical_graph import (
    CanonicalSemanticGraph, ExecutionPolicy, ProvenanceType, SemanticNode,
    SemanticNodeType as NT, SemanticRelationType as RT, ValidationState,
)
from acre.developer_platform.embeddings import provider_namespace


def build_graph(doc, manager=None):
    graph = CanonicalSemanticGraph(graph_id=f"review_{doc['id']}", query=doc.get('instruction', ''),
        execution_policy=ExecutionPolicy.SUPPRESS_REJECT if doc['status'] == 'cancelled' else ExecutionPolicy.VIEW if doc['status'] == 'finalized' else ExecutionPolicy.CLARIFICATION_REQUIRED,
        metadata={'review_id': doc['id'], 'review_revision': doc['revision'], 'source_sha256': doc['source']['sha256'],
                  'verification_scope': 'human_review', 'independent_source_truth_verified': False})
    index = []

    def node(id, node_type, value, **attributes):
        result = SemanticNode(id=id, node_type=node_type, value=value, confidence=0.0, attributes=attributes)
        result.provenance = ProvenanceType.SOURCE_DOCUMENT if attributes.get('kind') in {'source', 'source_fragment'} else ProvenanceType.MACHINE_PROPOSAL
        graph.add_node(result)
        return result

    node('source', NT.FILE, doc['source'].get('url') or 'Aangeleverde tekst', kind='source', sha256=doc['source']['sha256'])
    schema = doc.get('schema', {'id': 'product', 'label': 'Productgegevens', 'task': 'extract_product'})
    node('task', NT.ACTION, schema['task'], kind='task')
    node('schema', NT.CONCEPT, schema['label'], kind='schema', schema_id=schema['id'])
    graph.add_edge('task', RT.USES_SCHEMA, 'schema', provenance='SERVER_REGISTRY')
    graph.add_edge('task', RT.REFERS_TO, 'source', provenance='SOURCE_IMPORT')

    def indexed(id, field, value, kind, quote=''):
        # Bounded representations; never embed a whole, potentially truncated web page.
        text = f"{schema['label']} · {field['label']}: {value}\n{quote}"[:1500]
        index.append({'node_id': id, 'kind': kind, 'field_id': field['id'], 'label': field['label'], 'text': text,
                      'text_sha256': hashlib.sha256(text.encode()).hexdigest()})

    for field in doc['fields']:
        fid = f"field_{field['id']}"
        fnode = node(fid, NT.ATTRIBUTE, field['value'], kind='field', field_id=field['id'], label=field['label'],
            status=field['status'], candidate_count=len(field['candidates']))
        fnode.validation_state = ValidationState.VALID if field['status'] in {'confirmed', 'corrected', 'skipped'} else ValidationState.AMBIGUOUS
        graph.add_edge('schema', RT.HAS_ATTRIBUTE, fid, provenance='SERVER_REGISTRY')
        for candidate in field['candidates']:
            cid = f"candidate_{field['id']}_{candidate['id']}"
            cnode = node(cid, NT.MONEY if field['id'] == 'price' else NT.ENTITY, candidate['value'], kind='candidate',
                field_id=field['id'], candidate_id=candidate['id'], proposal_methods=candidate.get('support', []),
                normalized=candidate['normalized'], evidence_verified=False)
            cnode.validation_state = ValidationState.AMBIGUOUS
            graph.add_edge(fid, RT.HAS_VALUE, cid, provenance='EXTRACTION_PROPOSAL')
            indexed(cid, field, candidate['value'], 'candidate', candidate['evidence'][0]['quote'])
            for evidence in candidate['evidence']:
                start, end = evidence['start'], evidence['end']
                if not 0 <= start < end <= len(doc['source']['text']) or doc['source']['text'][start:end] != evidence['quote']:
                    raise ValueError('Graph evidence does not match the immutable source')
                eid = f"evidence_{start}_{end}"
                enode = node(eid, NT.ATTRIBUTE, evidence['quote'], kind='source_fragment', source_sha256=doc['source']['sha256'])
                enode.span = (start, end)
                enode.raw_text = evidence['quote']
                graph.add_edge(cid, RT.SUPPORTED_BY, eid, provenance='EXACT_SOURCE_SPAN', attributes={'scope': 'verbatim_span_only'})
                graph.add_edge(eid, RT.REFERS_TO, 'source', provenance='EXACT_SOURCE_SPAN')
            if field['selected_id'] == candidate['id']:
                graph.add_edge(fid, RT.SELECTS, cid, provenance='USER_INPUT', attributes={'scope': 'human_review_not_independent_truth'})
        if field['status'] == 'corrected':
            mid = f"manual_{field['id']}"
            mnode = node(mid, NT.MONEY if field['id'] == 'price' else NT.ENTITY, field['value'],
                         kind='human_value', field_id=field['id'], normalized=field.get('normalized'))
            mnode.provenance = ProvenanceType.USER_CORRECTION
            graph.add_edge(fid, RT.SELECTS, mid, provenance='USER_INPUT')
            graph.add_edge(mid, RT.CORRECTS, fid, provenance='USER_INPUT')
            indexed(mid, field, field['value'], 'human_value')
    for event in doc['events']:
        eid = f"action_{event['revision']}"
        enode = node(eid, NT.ACTION, event['action']['type'], kind='review_action', revision=event['revision'], at=event['at'])
        enode.provenance = ProvenanceType.USER_CORRECTION
        field_id = event['action'].get('field_id')
        graph.add_edge(eid, RT.APPLIES_TO, f'field_{field_id}' if field_id else 'task', provenance='USER_INPUT')

    if manager is not None and index:
        namespace = provider_namespace(manager.provider)
        previous = {(row['text_sha256'], row['namespace']): row for row in doc.get('_semantic_index', [])}
        missing = [row for row in index if (row['text_sha256'], namespace) not in previous]
        contexts = manager.embed_many([row['text'] for row in missing], 'DOCUMENT') if missing else []
        fresh = {row['text_sha256']: context for row, context in zip(missing, contexts)}
        for row in index:
            cached = previous.get((row['text_sha256'], namespace))
            row.update(namespace=namespace, role='DOCUMENT', dimensions=manager.dimensions)
            row['vector'] = cached['vector'] if cached else fresh[row['text_sha256']].vector
            graph.nodes[row['node_id']].attributes['embedding_ref'] = row['node_id']
        vectors = np.array([row['vector'] for row in index], dtype=np.float32)
        scores = vectors @ vectors.T
        for i, row in enumerate(index):
            for j in np.argsort(-scores[i]):
                if i != j and scores[i, j] >= .75:
                    graph.add_edge(row['node_id'], RT.SEMANTICALLY_SIMILAR, index[int(j)]['node_id'], confidence=0.0,
                        provenance='EMBEDDING_SIMILARITY', attributes={'cosine_similarity': round(float(scores[i, j]), 5),
                            'not_evidence_or_equivalence': True, 'namespace': namespace})
                    break
        graph.metadata.update(embedding_namespace=namespace, embedding_dimensions=manager.dimensions,
                              embedded_nodes=len(index), semantic_edge_threshold=.75)
    else:
        index = []
        graph.metadata.update(embedded_nodes=0, embeddings_disabled=True)
    if any(edge.source not in graph.nodes or edge.target not in graph.nodes for edge in graph.edges):
        raise ValueError('Graph has a dangling relation')
    return graph, index


def compose_from_graph(doc, graph, decision_engine):
    """The central ACRE decision selects the next eligible interaction."""
    from src.acre.public_api.contracts import Candidate, CandidateType, DecisionContext, EvidenceFact, PublicStatus
    fields = [node for node in graph.nodes.values() if node.attributes.get('kind') == 'field']
    pending = [node for node in fields if node.attributes['status'] in {'missing', 'ambiguous'}]
    unresolved = [node for node in fields if node.attributes['status'] not in {'confirmed', 'corrected', 'skipped'}]
    facts = [EvidenceFact(key=node.attributes['field_id'], value={'skipped': True} if node.attributes['status'] == 'skipped' else node.value,
        status=PublicStatus.OBSERVED if node not in unresolved else PublicStatus.CONFLICT if node in pending else PublicStatus.PROPOSED,
        provenance='USER_INPUT' if node not in unresolved else 'EXTRACTION_PROPOSAL') for node in fields]
    facts.append(EvidenceFact(key='review_complete', value=not unresolved, status=PublicStatus.OBSERVED if not unresolved else PublicStatus.UNKNOWN))
    options = [Candidate(id='review_fields', type=CandidateType.ASK_USER,
        description='Controleer de voorstellen', metadata={'resolves': ['review_complete'], 'decision_impact': 0})]
    for i, node in enumerate(pending):
        options.append(Candidate(id=f"clarify_{node.attributes['field_id']}", type=CandidateType.ASK_USER,
            metadata={'resolves': [node.attributes['field_id']], 'decision_impact': 1 - i / (len(pending) + 1)}))
    if not unresolved:
        options = [Candidate(id='finish_review', type=CandidateType.ANSWER, description='Alle velden zijn beoordeeld')]
    if doc['status'] in {'finalized', 'cancelled'}:
        options = [Candidate(id='no_action', type=CandidateType.NO_ACTION)]
    decision = decision_engine.decide(DecisionContext(goal='Rond de menselijke beoordeling van deze bron af', state=facts,
        options=options, session_id=doc['id'], metadata={'user_input_required': bool(unresolved),
        'answer_available': not unresolved, 'goal_satisfied': doc['status'] in {'finalized', 'cancelled'}}))
    result = [{'component': 'ReviewExtraction', 'field_ids': [node.attributes['field_id'] for node in fields]}]
    if decision.selected and decision.selected.startswith('clarify_'):
        field_id = decision.selected.removeprefix('clarify_')
        field = next(field for field in doc['fields'] if field['id'] == field_id)
        result.append({'component': 'ClarifyChoice', 'field_id': field_id,
            'question': f"Welke waarde wil je gebruiken voor {field['label'].lower()}?" if field['candidates'] else f"Wat is de {field['label'].lower()}?",
            'candidate_ids': [c['id'] for c in field['candidates']], 'allow_manual': True, 'allow_skip': True})
    for pattern in result:
        pid = f"pattern_{pattern['component']}"
        graph.add_node(SemanticNode(id=pid, node_type=NT.STATE, value=pattern, confidence=0.0, attributes={'kind': 'ui_pattern'}))
        graph.add_edge('task', RT.RENDERED_AS, pid, provenance='ACRE_DECISION')
    return result, decision.model_dump(mode='json')
