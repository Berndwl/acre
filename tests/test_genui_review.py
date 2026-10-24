"""Evidence, state transitions, safe page import and durable human labels."""
import json
from concurrent.futures import ThreadPoolExecutor
from email.message import Message
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from acre.reference_app.edge import review_api, review_sources
from acre.reference_app.edge.review_contracts import Command, EXAMPLE, ReviewInput
from acre.reference_app.edge.review_engine import extract_document, money
from acre.reference_app.edge.review_sources import SourceError, source_document
from acre.reference_app.edge.review_store import ReviewConflict, ReviewStore


def command(doc, action, action_id=None):
    return Command(action_id=action_id or str(uuid4()), expected_revision=doc['revision'], action=action)


def field(doc, name):
    return next(f for f in doc['fields'] if f['id'] == name)


def test_price_choice_keeps_exact_evidence_and_units():
    doc = extract_document(ReviewInput(content='🎤\n' + EXAMPLE))
    price = field(doc, 'price')
    assert price['status'] == 'ambiguous'
    assert [c['normalized'] for c in price['candidates']] == [
        {'amount': '19.95', 'currency': 'EUR', 'basis': 'per stuk'},
        {'amount': '119.70', 'currency': 'EUR', 'basis': 'per doos (6 stuks)'},
    ]
    for f in doc['fields']:
        for candidate in f['candidates']:
            for evidence in candidate['evidence']:
                assert doc['source']['text'][evidence['start']:evidence['end']] == evidence['quote']
    assert doc['patterns'][1]['component'] == 'ClarifyChoice'
    assert doc['patterns'][1]['field_id'] == 'price'
    assert doc['diagnostics']['llm_calls'] == 0


def test_multiple_prices_on_one_line_and_no_demo_fallback():
    doc = extract_document(ReviewInput(content='Actie: EUR 19.95, eerder EUR 29.95'))
    assert [c['normalized']['amount'] for c in field(doc, 'price')['candidates']] == ['19.95', '29.95']
    assert field(doc, 'product_name')['status'] == 'missing'
    assert all(not f['value'] for f in doc['fields'])


@pytest.mark.parametrize('raw,amount,currency', [('€ 1.299,95', '1299.95', 'EUR'), ('$ 1,299.95', '1299.95', 'USD'), ('EUR 1.299', '1299.00', 'EUR'), ('GBP 19.5', '19.50', 'GBP'), ('EUR 0', '0.00', 'EUR')])
def test_money_decimal_strings(raw, amount, currency):
    assert money(raw) == {'amount': amount, 'currency': currency}


def test_html_is_inert_and_jsonld_is_labelled_source():
    product = {'@type': 'Product', 'name': 'Élan 🎤', 'sku': 'E-1', 'brand': {'name': 'Acme'}, 'offers': {'price': '99.90', 'priceCurrency': 'EUR', 'availability': 'https://schema.org/InStock'}}
    raw = f'<html><body><h1>Élan 🎤</h1><script>alert("do not execute")</script><style>secret</style><script type="application/ld+json">{json.dumps(product)}</script></body></html>'
    doc = extract_document(ReviewInput(kind='html', content=raw))
    assert 'alert' not in doc['source']['text'] and 'secret' not in doc['source']['text']
    assert field(doc, 'product_name')['candidates'][0]['value'] == 'Élan 🎤'
    assert field(doc, 'sku')['candidates'][0]['method'] == 'jsonld'
    evidence = field(doc, 'sku')['candidates'][0]['evidence'][0]
    assert doc['source']['text'][evidence['start']:evidence['end']] == 'E-1'
    assert '[JSON-LD sku] E-1' in doc['source']['text']


def test_multiple_structured_products_are_rejected():
    raw = '<script type="application/ld+json">[{"@type":"Product","name":"A"},{"@type":"Product","name":"B"}]</script>'
    with pytest.raises(SourceError, match='meerdere producten'):
        extract_document(ReviewInput(kind='html', content=raw))


def test_html_heading_and_explicit_stock_are_grounded_fallbacks():
    doc = extract_document(ReviewInput(kind='html', content='<h1>A Light in the Attic</h1><p>£51.77</p><p>In stock (22 available)</p>'))
    assert field(doc, 'product_name')['candidates'][0]['value'] == 'A Light in the Attic'
    assert field(doc, 'product_name')['candidates'][0]['method'] == 'html_h1'
    assert field(doc, 'availability')['candidates'][0]['value'] == 'In stock'
    assert field(doc, 'price')['candidates'][0]['normalized']['currency'] == 'GBP'
    assert field(doc, 'brand')['status'] == 'missing'


def test_repeated_heading_in_breadcrumbs_is_one_candidate_with_multiple_anchors():
    doc = extract_document(ReviewInput(kind='html', content='<nav>Home / A Light in the Attic</nav><h1>A Light in the Attic</h1>'))
    candidates = field(doc, 'product_name')['candidates']
    assert len(candidates) == 1
    assert len(candidates[0]['evidence']) == 2
    assert all(doc['source']['text'][e['start']:e['end']] == e['quote'] for e in candidates[0]['evidence'])


def test_multiple_prices_do_not_borrow_each_others_unit():
    doc = extract_document(ReviewInput(content='EUR 19.95 per stuk, EUR 119.70 per doos'))
    assert all(c['normalized']['basis'] == 'niet vermeld' for c in field(doc, 'price')['candidates'])


@pytest.mark.parametrize('text', ['niet meer op voorraad', 'not in stock', 'no longer in stock'])
def test_stock_fallback_keeps_negation(text):
    doc = extract_document(ReviewInput(content=text))
    assert field(doc, 'availability')['candidates'][0]['value'] == text


def test_full_review_is_durable_and_preserves_prediction_baseline(tmp_path):
    store = ReviewStore(tmp_path / 'review.sqlite3')
    doc = store.create(extract_document(ReviewInput(content=EXAMPLE)))
    baseline = json.dumps(doc['baseline'])
    with pytest.raises(ValueError, match='ieder veld'):
        store.apply(doc['id'], command(doc, {'type': 'finalize'}))
    doc = store.apply(doc['id'], command(doc, {'type': 'confirm_singles'}))
    assert field(doc, 'price')['status'] == 'ambiguous'
    doc = store.apply(doc['id'], command(doc, {'type': 'accept_candidate', 'field_id': 'price', 'candidate_id': field(doc, 'price')['candidates'][0]['id']}))
    assert not any(p['component'] == 'ClarifyChoice' for p in doc['patterns'])
    doc = store.apply(doc['id'], command(doc, {'type': 'correct_field', 'field_id': 'brand', 'value': 'Corrected Audio'}))
    assert field(doc, 'brand')['status'] == 'corrected'
    assert field(doc, 'brand')['selected_id'] is None
    doc = store.apply(doc['id'], command(doc, {'type': 'finalize'}))
    reopened_store = ReviewStore(tmp_path / 'review.sqlite3')
    assert reopened_store.get(doc['id']) == doc
    assert json.dumps(doc['baseline']) == baseline
    export = reopened_store.export(doc['id'], training=True)
    assert export['source']['sha256'] == doc['source']['sha256']
    assert export['targets'][1]['value'] == 'Corrected Audio'
    assert 'not_independent' in export['label_origin']
    assert len(export['events']) == 4
    with pytest.raises(ReviewConflict, match='Heropen'):
        store.apply(doc['id'], command(doc, {'type': 'skip_field', 'field_id': 'price'}))
    doc = store.apply(doc['id'], command(doc, {'type': 'reopen'}))
    assert doc['status'] == 'reviewing'
    with pytest.raises(ReviewConflict):
        store.export(doc['id'])


def test_idempotency_and_stale_revision_and_invalid_candidate_rollback(tmp_path):
    store = ReviewStore(tmp_path / 'review.sqlite3')
    doc = store.create(extract_document(ReviewInput(content=EXAMPLE)))
    accept = command(doc, {'type': 'confirm_singles'})
    result = store.apply(doc['id'], accept)
    assert store.apply(doc['id'], accept) == result
    assert store.get(doc['id'])['revision'] == 1
    with pytest.raises(ReviewConflict):
        store.apply(doc['id'], command(doc, {'type': 'skip_field', 'field_id': 'price'}))
    with pytest.raises(ReviewConflict):
        store.apply(doc['id'], command(result, {'type': 'skip_field', 'field_id': 'price'}, accept.action_id))
    with pytest.raises(ValueError, match='kandidaat'):
        store.apply(doc['id'], command(result, {'type': 'accept_candidate', 'field_id': 'price', 'candidate_id': field(doc, 'brand')['candidates'][0]['id']}))
    assert store.get(doc['id']) == result
    assert len(store.recent()) == 1


def test_concurrent_commands_only_one_revision_wins(tmp_path):
    store = ReviewStore(tmp_path / 'review.sqlite3')
    doc = store.create(extract_document(ReviewInput(content=EXAMPLE)))
    commands = [command(doc, {'type': 'skip_field', 'field_id': 'brand'}), command(doc, {'type': 'confirm_singles'})]
    def apply(item):
        try:
            return store.apply(doc['id'], item)['revision']
        except ReviewConflict:
            return 'conflict'
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(apply, commands), key=str) == [1, 'conflict']


def test_missing_fields_manual_price_and_skip(tmp_path):
    store = ReviewStore(tmp_path / 'review.sqlite3')
    doc = store.create(extract_document(ReviewInput(content='Product: Lamp')))
    assert doc['patterns'][1]['field_id'] == 'brand'
    for value in ['19.95', 'EUR 19.95 of EUR 29.95']:
        with pytest.raises(ValueError, match='prijs'):
            store.apply(doc['id'], command(doc, {'type': 'correct_field', 'field_id': 'price', 'value': value}))
    doc = store.apply(doc['id'], command(doc, {'type': 'correct_field', 'field_id': 'price', 'value': 'EUR 12,95 per stuk'}))
    assert field(doc, 'price')['normalized'] == {'amount': '12.95', 'currency': 'EUR', 'basis': 'per stuk'}
    doc = store.apply(doc['id'], command(doc, {'type': 'skip_field', 'field_id': 'brand'}))
    assert field(doc, 'brand')['value'] is None
    assert doc['patterns'][1]['field_id'] == 'sku'


@pytest.mark.parametrize('url', ['http://localhost/a', 'http://127.0.0.1/', 'http://[::1]/', 'http://169.254.169.254/latest', 'http://10.0.0.1/', 'file:///etc/passwd', 'https://user:pass@example.com', 'https://example.com:444/'])
def test_public_import_rejects_private_or_unsupported_urls(url):
    with pytest.raises(SourceError):
        review_sources.fetch_public(url)


def test_mixed_dns_and_redirect_are_revalidated(monkeypatch):
    monkeypatch.setattr(review_sources.socket, 'getaddrinfo', lambda *a, **kw: [(2, 1, 6, '', ('8.8.8.8', 80)), (2, 1, 6, '', ('127.0.0.1', 80))])
    with pytest.raises(SourceError):
        review_sources.public_addresses('example.com', 80)
    calls = []
    def addresses(host, port):
        calls.append(host)
        if host == 'localhost':
            raise SourceError('private')
        return ['8.8.8.8']
    class Connection:
        def __init__(self, host, port, address, secure):
            assert address == '8.8.8.8'
        def request(self, *a, **kw):
            assert 'Cookie' not in kw['headers']
        def getresponse(self):
            return type('Response', (), {'status': 302, 'getheader': lambda _, key: 'http://localhost/'})()
        def close(self):
            pass
    monkeypatch.setattr(review_sources, 'public_addresses', addresses)
    monkeypatch.setattr(review_sources, 'PinnedHTTP', Connection)
    with pytest.raises(SourceError, match='private'):
        review_sources.fetch_public('https://example.com')
    assert calls == ['example.com', 'localhost']


@pytest.mark.parametrize('address', ['224.0.0.1', 'ff02::1', '192.168.1.1'])
def test_non_unicast_or_private_dns_is_rejected(monkeypatch, address):
    monkeypatch.setattr(review_sources.socket, 'getaddrinfo', lambda *a, **kw: [(2, 1, 6, '', (address, 80))])
    with pytest.raises(SourceError):
        review_sources.public_addresses('example.com', 80)


def test_pinned_connection_uses_validated_address_and_tls_hostname(monkeypatch):
    calls = []
    class FakeSocket:
        def settimeout(self, timeout):
            calls.append(('timeout', timeout))
        def connect(self, target):
            calls.append(('connect', target))
        def close(self):
            pass
    class Context:
        def wrap_socket(self, sock, server_hostname):
            calls.append(('tls_hostname', server_hostname))
            return sock
    monkeypatch.setattr(review_sources.socket, 'socket', lambda *a: FakeSocket())
    monkeypatch.setattr(review_sources.socket, 'getaddrinfo', lambda *a: pytest.fail('Second DNS lookup'))
    monkeypatch.setattr(review_sources.ssl, 'create_default_context', lambda: Context())
    connection = review_sources.PinnedHTTP('public.example', 443, '8.8.8.8', True)
    connection.connect()
    assert ('connect', ('8.8.8.8', 443)) in calls
    assert ('tls_hostname', 'public.example') in calls


def test_public_import_plain_text_and_bounded_body(monkeypatch):
    monkeypatch.setattr(review_sources, 'public_addresses', lambda *a: ['8.8.8.8'])
    headers = Message()
    headers['Content-Type'] = 'text/plain; charset=utf-8'
    class Response:
        status = 200
        def __init__(self):
            self.headers = headers
        def getheader(self, key, default=None):
            return headers.get(key, default)
        def read(self, size):
            assert size == review_sources.MAX_BYTES + 1
            return b'Product: Lamp'
    class Connection:
        def __init__(self, *args):
            pass
        def request(self, *a, **kw):
            pass
        def getresponse(self):
            return Response()
        def close(self):
            pass
    monkeypatch.setattr(review_sources, 'PinnedHTTP', Connection)
    result = source_document(ReviewInput(kind='url', content='https://example.com/lamp'))
    assert result['text'] == 'Product: Lamp' and result['url'] == 'https://example.com/lamp'
    headers.replace_header('Content-Type', 'application/pdf')
    with pytest.raises(SourceError, match='HTML'):
        review_sources.fetch_public('https://example.com')


def test_gliner_invalid_spans_never_become_evidence(monkeypatch):
    from acre.reference_app.edge.backends import BACKENDS
    class FakeModel:
        def extract_entities_long(self, *args, **kwargs):
            return {'entities': {'brand': [{'text': 'invented', 'start': 0, 'end': 3, 'confidence': .99}], 'sku': [{'text': 'NW-FR-240', 'start': 0, 'end': 1, 'confidence': .8}], 'price': [{'text': '€ 19,95', 'start': 0, 'end': 1, 'confidence': .9}]}}
    monkeypatch.setattr(BACKENDS, 'gliner', lambda: FakeModel())
    doc = extract_document(ReviewInput(content=EXAMPLE, backend='gliner'))
    assert doc['diagnostics']['rejected_spans'] == 1
    assert not any(c['value'] == 'invented' for c in field(doc, 'brand')['candidates'])
    assert len(field(doc, 'sku')['candidates']) == 1
    assert len(field(doc, 'price')['candidates']) == 2
    assert field(doc, 'price')['candidates'][0]['support'][-1] == {'method': 'gliner', 'score': .9}
    assert doc['diagnostics']['verified_model_spans'] == 2


def test_api_typed_actions_exports_and_session_reload(tmp_path, monkeypatch):
    store = ReviewStore(tmp_path / 'api.sqlite3')
    monkeypatch.setattr(review_api, 'store', lambda: store)
    app = FastAPI()
    app.include_router(review_api.router)
    with TestClient(app) as client:
        path = '/api/genui/v2/review/sessions'
        assert client.post(path, json={'content': ' ', 'kind': 'text'}).status_code == 422
        doc = client.post(path, json={'content': EXAMPLE, 'routing': 'rules'}).json()
        assert client.get(path).json()[0]['id'] == doc['id']
        assert client.get(path + '/not-a-uuid').status_code == 404
        endpoint = path + '/' + doc['id']
        assert client.get(endpoint + '/export').status_code == 409
        assert client.post(endpoint + '/actions', json={'action_id': str(uuid4()), 'expected_revision': 0, 'action': {'type': 'eval', 'code': 'alert(1)'}}).status_code == 422
        for action in [{'type': 'confirm_singles'}, {'type': 'skip_field', 'field_id': 'price'}, {'type': 'finalize'}]:
            response = client.post(endpoint + '/actions', json=command(doc, action).model_dump())
            assert response.status_code == 200, response.text
            doc = response.json()
        assert client.get(endpoint).json() == doc
        export = client.get(endpoint + '/export?training=true')
        assert export.status_code == 200 and export.headers['Content-Disposition'].endswith('-training.json"')
        assert export.json()['targets'][3]['status'] == 'skipped'
