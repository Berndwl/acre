"""Four bounded business workflows sharing native graph, decision and effect verification.

Domain label extraction is explicit demo code. It is not a trained model or an
extension of the public extraction API's schema contract.
"""
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime
from functools import lru_cache
import hashlib
import json
import re
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import Field

from .showcase import ShowcaseStore, Action, guarded, now
from .edge.contracts import Contract
from .edge.review_pipeline import public_document
from .edge.review_store import ReviewConflict


SCENARIOS = {
    'support': dict(label='IT-servicedesk', company='Helder IT', subtitle='Van melding naar het juiste team',
        description='Twee teams worden genoemd. Controleer de context en wijs de melding toe.',
        record_id='IT-482', record_name='VPN valt weg tijdens videobellen', record_label='Servicemelding',
        field_id='team', field_label='Behandelteam', source_title='Melding van de servicedesk',
        action_label='Wijs melding toe', records_label='Meldingen', pattern='Teamkeuze',
        before='Eerste lijn', after_state='Toegewezen', context={'Locatie': 'Utrecht', 'Impact': 'Eén werkplek'},
        labels={'reference': 'Melding', 'location': 'Locatie', 'team': 'Behandelteam'},
        allowed=['Netwerkteam', 'Werkplekteam'],
        source='Melding: IT-482\nLocatie: Utrecht\nProbleem: VPN valt weg tijdens videobellen.\nBehandelteam: Netwerkteam\nContext: onderzoekt de VPN-verbinding.\nBehandelteam: Werkplekteam\nContext: onderzoekt de laptop en wifi-adapter.\nImpact: één werkplek; andere collega’s kunnen doorwerken.'),
    'maintenance': dict(label='Onderhoudsplanning', company='Stad & Stroom', subtitle='Een werkorder krijgt een tijdvak',
        description='De locatie biedt twee momenten. Kies een tijdvak en controleer de planning.',
        record_id='WO-318', record_name='Ventilatie unit B onderhouden', record_label='Werkorder',
        field_id='slot', field_label='Tijdvak', source_title='Bericht van de locatiebeheerder',
        action_label='Plan werkorder', records_label='Werkorders', pattern='Tijdvakkeuze',
        before='Nog niet ingepland', after_state='Ingepland', context={'Locatie': 'Bibliotheek Oost', 'Duur': '90 minuten'},
        labels={'reference': 'Werkorder', 'location': 'Locatie', 'slot': 'Tijdvak'},
        allowed=['2026-10-26 09:00', '2026-10-27 13:00'],
        source='Werkorder: WO-318\nLocatie: Bibliotheek Oost\nOpdracht: onderhoud ventilatie unit B; duur 90 minuten.\nTijdvak: 2026-10-26 09:00\nContext: voor opening, beheerder aanwezig.\nTijdvak: 2026-10-27 13:00\nContext: na de ochtendactiviteiten, beheerder aanwezig.'),
    'projects': dict(label='Projectbureau', company='Studio Haven', subtitle='Van wijzigingsverzoek naar mijlpaal',
        description='Een klant noemt twee opleveropties. Leg de afgesproken datum vast in het project.',
        record_id='PR-072', record_name='Identiteit voor Buurtfestival', record_label='Project',
        field_id='deadline', field_label='Opleverdatum', source_title='Wijzigingsverzoek van de opdrachtgever',
        action_label='Werk mijlpaal bij', records_label='Projecten', pattern='Mijlpaalkeuze',
        before='2026-10-30', after_state='Mijlpaal bevestigd', context={'Opdrachtgever': 'Buurtfestival', 'Mijlpaal': 'Definitief ontwerp'},
        labels={'reference': 'Project', 'client': 'Opdrachtgever', 'deadline': 'Opleverdatum'},
        allowed=['2026-11-06', '2026-11-13'],
        source='Project: PR-072\nOpdrachtgever: Buurtfestival\nWijziging: een extra ontwerpronde voor de festivalidentiteit.\nOpleverdatum: 2026-11-06\nContext: definitief ontwerp zonder extra fotografie.\nOpleverdatum: 2026-11-13\nContext: definitief ontwerp inclusief extra fotografie.\nVraag: stem de variant af voordat je de mijlpaal wijzigt.'),
    'crm': dict(label='CRM & relaties', company='Kompas Advies', subtitle='Een bericht wordt een actueel contact',
        description='Een e-mail bevat een persoonlijk en een algemeen adres. Kies het juiste contactadres.',
        record_id='REL-091', record_name='Noor van Dijk', record_label='Relatie',
        field_id='email', field_label='Contactadres', source_title='Contactwijziging van een relatie',
        action_label='Werk contact bij', records_label='Relaties', pattern='Contactkeuze',
        before='noor.oud@example.org', after_state='Contact bijgewerkt', context={'Organisatie': 'Atelier Noord', 'Eigenaar': 'Team relaties'},
        labels={'reference': 'Relatie', 'person': 'Naam', 'email': 'Contactadres'},
        allowed=['noor@example.org', 'administratie@example.org'],
        source='Relatie: REL-091\nNaam: Noor van Dijk\nOrganisatie: Atelier Noord\nContactadres: noor@example.org\nContext: mijn nieuwe persoonlijke adres voor projectvragen.\nContactadres: administratie@example.org\nContext: algemeen adres voor facturen; niet mijn persoonlijke adres.\nVerzoek: werk mijn contactkaart bij.'),
}


class WorkflowStart(Contract):
    action_id: UUID = Field(strict=False)
    scenario: Literal['support', 'maintenance', 'projects', 'crm']


class WorkflowStore(ShowcaseStore):
    def register(self):
        from src.acre.developer_platform.contracts import ExecutorResource, PlatformCapability
        from src.acre.developer_platform.registry import CAPABILITIES, EXECUTORS
        # Separate capability namespace from the original catalog store.
        self.read_id += '.workflow'
        self.write_id += '.workflow'
        self.executor_id += '-workflow'
        EXECUTORS.register(ExecutorResource(self.executor_id, 'LOCAL_FUNCTION'), self.execute)
        schema = lambda props: dict(type='object', properties=props, required=list(props), additionalProperties=False)
        props = {'session_id': {'type': 'string'}, 'record_id': {'type': 'string'}}
        CAPABILITIES.register(PlatformCapability(self.read_id, 'Read an isolated business demo record', domain='showcase',
            argument_schema=schema(props), executor_id=self.executor_id, operation='read', discovery_enabled=False))
        CAPABILITIES.register(PlatformCapability(self.write_id, 'Apply a source-reviewed business field and verify value, state and version', domain='showcase',
            argument_schema=schema({**props, 'value': {'type': 'string'}, 'state': {'type': 'string'}, 'new_version': {'type': 'integer'}}),
            side_effect='SIDE_EFFECT', executor_id=self.executor_id, operation='update', verification_capability=self.read_id,
            expected_effects=[{'path': 'record.value', 'from_argument': 'value'}, {'path': 'record.state', 'from_argument': 'state'},
                              {'path': 'record.version', 'from_argument': 'new_version'}], idempotency={'supported': True}, discovery_enabled=False))

    def record(self, id):
        # Uses the existing session-scoped record table; not a shared real CRM or ERP.
        with self.db() as db:
            doc = self.load(db, id)
            row = db.execute('SELECT body FROM showcase_catalog WHERE case_id=? AND product_id=?', (str(id), doc['record_id'])).fetchone()
            return json.loads(row[0])

    def public(self, doc):
        value = {k: deepcopy(v) for k, v in doc.items() if not k.startswith('_')}
        value['review'] = public_document(doc['_review']) if doc.get('_review') else None
        value['record'] = self.record(doc['id'])
        value['scenario_info'] = deepcopy(SCENARIOS[doc['scenario']])
        with self.db() as db:
            value['write_count'] = db.execute('SELECT count(*) FROM showcase_writes WHERE case_id=?', (doc['id'],)).fetchone()[0]
        return value

    @staticmethod
    def load(db, id):
        doc = ShowcaseStore.load(db, id)
        if doc.get('scenario') not in SCENARIOS:
            raise KeyError(id)
        return doc

    def start(self, request):
        spec = SCENARIOS[request.scenario]
        with self.lock, self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT body FROM showcase_cases WHERE start_id=?', (str(request.action_id),)).fetchone()
            if row:
                doc = self.load(db, json.loads(row[0])['id'])
                if doc['scenario'] != request.scenario:
                    raise ReviewConflict('Deze start-ID hoort bij een andere demo.')
            else:
                doc = dict(id=str(uuid4()), revision=0, status='inbox', created_at=now(), scenario=request.scenario,
                    source=spec['source'], company=spec['company'], record_id=spec['record_id'], review_id=None,
                    run=None, busy=False, view='review', messages=[], stages=[], scope='isolated_fictional_company_real_local_execution')
                record = dict(id=spec['record_id'], name=spec['record_name'], value=spec['before'], state='Open', version=1)
                db.execute('INSERT INTO showcase_cases VALUES (?,?,?)', (doc['id'], str(request.action_id), json.dumps(doc)))
                db.execute('INSERT INTO showcase_catalog VALUES (?,?,?)', (doc['id'], record['id'], json.dumps(record)))
        return self.public(doc)

    def extract(self, doc, source):
        spec = SCENARIOS[doc['scenario']]
        fields = []
        for key, label in spec['labels'].items():
            candidates = []
            for match in re.finditer(rf'(?im)^{re.escape(label)}:[ \t]*([^\r\n]+)', source):
                value = match[1].strip()
                if len(value) > 200 or not value:
                    raise ValueError('Een bronveld mag maximaal 200 tekens bevatten.')
                candidate_id = hashlib.sha256(f'{key}:{value}'.encode()).hexdigest()[:20]
                evidence = dict(start=match.start(1), end=match.end(1), quote=match[1])
                existing = next((c for c in candidates if c['id'] == candidate_id), None)
                if existing:
                    existing['evidence'].append(evidence)
                else:
                    candidates.append(dict(id=candidate_id, value=value, normalized=None, support=[{'method': 'domain_label_rule'}], evidence=[evidence]))
                if len(candidates) > 12:
                    raise ValueError('Gebruik een kortere bron: maximaal 12 kandidaten per veld.')
            single = len(candidates) == 1 and key != spec['field_id']
            fields.append(dict(id=key, label=label, candidates=candidates, status='confirmed' if single else 'ambiguous' if candidates else 'missing',
                value=candidates[0]['value'] if single else None, selected_id=candidates[0]['id'] if single else None))
        review = dict(id=str(uuid4()), revision=0, status='reviewing', instruction=f"Controleer {spec['field_label']} voor {spec['record_id']}",
            fields=fields, events=[], source=dict(text=source, sha256=hashlib.sha256(source.encode()).hexdigest()),
            schema=dict(id=doc['scenario'], label=spec['label'], task=f"review_{doc['scenario']}"),
            routing={'method': 'rules'}, diagnostics=dict(backend='rules', extractor_version='showcase-domain-labels-v1', llm_calls=0))
        pipeline = self.reviews.pipeline
        run = self.runtime.start_workflow(review['instruction'], ['extract_fields', 'build_graph'], workflow_id=review['id'], origin='SHOWCASE')
        self.runtime.workflow_step(run, 'extract_fields', lambda: {'fields': len(fields), 'source_sha256': review['source']['sha256']})
        review['_acre_snapshot'] = self.runtime.workflow_snapshot(run)
        self.runtime.workflow_step(run, 'build_graph', lambda: pipeline.project(review, run=run, checkpoint=False))
        pipeline.checkpoint(review, run)
        return review

    @staticmethod
    def selected(doc):
        spec = SCENARIOS[doc['scenario']]
        review = doc.get('_review')
        if not review or review['status'] != 'finalized':
            raise ValueError('Controleer de bron en bevestig eerst een keuze.')
        fields = {f['id']: f for f in review['fields']}
        if fields['reference']['value'] != spec['record_id'] or any(f['status'] != 'confirmed' for f in fields.values()):
            raise ValueError('De bron mist eenduidige gegevens of hoort bij een ander record.')
        field = fields[spec['field_id']]
        candidate = next((c for c in field['candidates'] if c['id'] == field['selected_id'] and c['value'] == field['value']), None)
        if not candidate or not all(review['source']['text'][e['start']:e['end']] == e['quote'] for e in candidate['evidence']):
            raise ValueError('Deze keuze heeft geen geldig bronbewijs.')
        if field['value'] not in spec['allowed']:
            raise ValueError('Deze waarde valt buiten de ondersteunde teams, tijdvakken of contactopties van deze demo.')
        if doc['scenario'] in {'maintenance', 'projects'}:
            datetime.strptime(field['value'], '%Y-%m-%d %H:%M' if doc['scenario'] == 'maintenance' else '%Y-%m-%d')
        return field['value']

    def execute(self, operation, arguments, context):
        id = arguments['session_id']
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            doc = self.load(db, id)
            spec = SCENARIOS[doc['scenario']]
            if arguments['record_id'] != spec['record_id']:
                raise ValueError('Record hoort niet bij deze werkruimte.')
            row = db.execute('SELECT body FROM showcase_catalog WHERE case_id=? AND product_id=?', (id, spec['record_id'])).fetchone()
            item = json.loads(row[0])
            if operation == 'read':
                return {'output': {f'record.{key}': item[key] for key in ('value', 'state', 'version')}}
            if operation != 'update' or arguments['value'] != self.selected(doc) or arguments['state'] != spec['after_state']:
                raise ValueError('Niet-toegestane of niet-bevestigde actie.')
            command = context['showcase_command_id']
            if db.execute('SELECT 1 FROM showcase_writes WHERE case_id=? AND command_id=?', (id, command)).fetchone():
                return {'output': {'accepted': True, 'idempotent_reuse': True}}
            if context.get('showcase_fault') == 'false_success' and not context.get('repair'):
                return {'output': {'accepted': True, 'controlled_fault': 'write_not_applied'}}
            if item['version'] != arguments['new_version'] - 1:
                return {'output': {'accepted': False, 'reason': 'VERSION_CONFLICT'}}
            before = deepcopy(item)
            item.update(value=arguments['value'], state=arguments['state'], version=arguments['new_version'])
            db.execute('UPDATE showcase_catalog SET body=? WHERE case_id=? AND product_id=?', (json.dumps(item), id, spec['record_id']))
            db.execute('INSERT INTO showcase_writes VALUES (?,?,?)', (id, command, json.dumps(dict(before=before, after=item, at=now()))))
            return {'output': {'accepted': True}}

    def process(self, doc, request):
        spec = SCENARIOS[doc['scenario']]
        if request.type == 'analyze':
            if doc['status'] != 'inbox':
                raise ValueError('Start een nieuwe demo voor een andere bron.')
            source = request.source or doc['source']
            review = self.extract(doc, source)
            doc.update(source=source, _review=review, review_id=review['id'], status='review', view='review')
            doc['stages'].append(dict(type='extract', title='Bron uitgelezen en graph opgebouwd', at=now(), detail=f"{len(review['fields'])} velden · bronregels · exacte tekstposities"))
            reply = 'Controleer de voorstellen en kies de waarde die bij deze opdracht hoort.'
        elif request.type == 'select':
            if doc['status'] not in {'review', 'ready'}:
                raise ValueError('Analyseer eerst de bron.')
            review = doc['_review']
            field = next(f for f in review['fields'] if f['id'] == spec['field_id'])
            candidate = next((c for c in field['candidates'] if c['id'] == request.candidate_id), None)
            if not candidate:
                raise ValueError('Kies een kandidaat uit deze bron.')
            field.update(value=candidate['value'], selected_id=candidate['id'], status='confirmed')
            review.update(status='finalized', revision=review['revision'] + 1)
            # Validate all required source fields before finalizing or allowing a write.
            self.selected(doc)
            review['events'].append(dict(revision=review['revision'], at=now(), action=dict(type='accept_candidate', field_id=field['id'])))
            self.reviews.pipeline.project(review)
            doc.update(status='ready', view='review')
            doc['stages'].append(dict(type='review', title=f"{spec['field_label']} bevestigd", at=now(), detail=candidate['value']))
            reply = f"Gekozen: {candidate['value']}. Gebruik {spec['action_label']} om dit expliciet uit te voeren."
        elif request.type == 'apply':
            if doc['status'] != 'ready':
                raise ValueError('Bevestig eerst een keuze uit de bron.')
            value = self.selected(doc)
            before = self.record(doc['id'])
            ids = dict(session_id=doc['id'], record_id=spec['record_id'])
            doc['_execution_started'] = True
            run = self.runtime.create_run(f"{spec['action_label']} voor {spec['record_id']} en controleer de opgeslagen waarde, status en versie.",
                'MANAGED', [self.read_id, self.write_id], semantic_policy='NO_MODEL',
                context=dict(authorized=True, plan=[self.read_id, self.write_id], showcase_command_id=str(request.action_id), showcase_fault=request.mode,
                    capability_arguments={self.read_id: ids, self.write_id: {**ids, 'value': value, 'state': spec['after_state'], 'new_version': before['version'] + 1}}),
                policy=dict(max_model_calls=0, max_steps=6, allow_repair=True, max_repair_attempts=1),
                idempotency_key=f"showcase-workflow:{doc['id']}:{request.action_id}", origin='SHOWCASE', response_mode='RAW')
            snapshot = asdict(run)
            doc.pop('_execution_started', None)
            after = self.record(doc['id'])
            verified = run.status == 'VERIFIED_SUCCESS' and after['value'] == value and after['state'] == spec['after_state'] and after['version'] == before['version'] + 1
            doc['run'] = dict(id=run.run_id, status=run.status, events=snapshot['trace'], usage=run.usage, before=before, after=after,
                verified=verified, repaired=any(e['type'] == 'REPAIR_EXECUTED' for e in snapshot['trace']), mode=request.mode)
            doc.update(status='completed' if verified else 'failed', view='execution')
            doc['stages'].append(dict(type='execute', title='Wijziging teruggelezen en gecontroleerd' if verified else 'Uitvoering niet geverifieerd', at=now(), detail=f"{before['value']} → {after['value']} · v{after['version']}"))
            reply = 'Waarde, status en recordversie zijn onafhankelijk teruggelezen.' if verified else 'De uitvoering is niet geverifieerd. Bekijk de controle-events.'
        elif request.type == 'chat':
            text = request.text.strip()
            if not text:
                raise ValueError('Vul een opdracht in.')
            doc['messages'].append(dict(role='user', text=text))
            lower = text.lower()
            if any(word in lower for word in ('replay', 'historie', 'bewijs', 'gewijzigd')):
                doc['view'], reply = 'replay', 'Hier staat de opname; afspelen voert geen acties opnieuw uit.'
            elif any(word in lower for word in ('analyseer', 'controleer', 'lees de bron')) and doc['status'] == 'inbox':
                self.process(doc, Action(action_id=request.action_id, expected_revision=request.expected_revision, type='analyze'))
                return
            elif any(word in lower for word in ('overzicht', 'toon record', 'toon de', 'relaties', 'werkorders', 'meldingen', 'projecten')):
                doc['view'], reply = 'records', 'Dit is het werkelijk opgeslagen record van deze geïsoleerde demo.'
            else:
                doc['view'], reply = 'review', f"Controleer de bron, kies {spec['field_label'].lower()} en bevestig daarna via {spec['action_label']}. Chat voert deze wijziging niet zelf uit."
        doc['messages'].append(dict(role='assistant', text=reply))


router = APIRouter(include_in_schema=False)


@lru_cache
def service():
    return WorkflowStore()


@router.get('/api/showcase/workflows')
def scenarios():
    return [{'id': key, **{k: value for k, value in spec.items() if k not in {'source', 'allowed', 'labels'}}} for key, spec in SCENARIOS.items()]


@router.post('/api/showcase/workflows/sessions')
def start(request: WorkflowStart):
    return guarded(lambda: service().start(request))


@router.get('/api/showcase/workflows/sessions/{id}')
def get(id: UUID):
    return guarded(lambda: service().get(id))


@router.post('/api/showcase/workflows/sessions/{id}/actions')
def action(id: UUID, request: Action):
    return guarded(lambda: service().apply(id, request))


@router.get('/api/showcase/workflows/sessions/{id}/replay')
def replay(id: UUID):
    doc = guarded(lambda: service().get(id))
    return dict(id=doc['id'], stages=doc['stages'], run=doc['run'], read_only=True, executions_triggered=0)


@router.get('/api/showcase/workflows/sessions/{id}/export')
def export(id: UUID):
    return JSONResponse(guarded(lambda: service().get(id)), headers={'Content-Disposition': f'attachment; filename="workflow-{id}.json"'})
