"""Bounded UCI request adapter to native managed ACRE runs, not an LLM tool loop.

The adapter interprets a deliberately small domain. ACRE owns dispatch, state and
evidence. Source verification is a registered read capability; READ_ONLY success
alone is not independent verification of an external real-world fact.
"""
from copy import deepcopy
from dataclasses import asdict
import re
from threading import RLock

from pydantic import BaseModel, ConfigDict

from .live_observer import ReadBike
from .live_sources import read_source, requested_profile, verify_source
from .ui_experiments import neutralize


READ = 'genui.uci.read'
VERIFY = 'genui.uci.verify'
EXECUTOR = 'genui-uci-local'
_registration_lock = RLock()


class VerifyArguments(BaseModel):
    model_config = ConfigDict(extra='forbid')
    source: dict


def execute(operation, arguments, context):
    if operation == 'read':
        args = ReadBike.model_validate(arguments)
        return {'output': {'genui.source': read_source(args.year, args.profile)}}
    if operation == 'verify':
        source = VerifyArguments.model_validate(arguments).source
        verify_source(source)  # Recompute against the versioned local snapshot.
        return {'output': {'genui.verified_source': deepcopy(source), 'genui.source_verified': True}}
    raise ValueError('Onbekende GenUI-capability.')


def register():
    from src.acre.developer_platform.contracts import ExecutorResource, PlatformCapability
    from src.acre.developer_platform.registry import CAPABILITIES, EXECUTORS
    with _registration_lock:
        if not EXECUTORS.get(EXECUTOR):
            EXECUTORS.register(ExecutorResource(EXECUTOR, 'LOCAL_FUNCTION'), execute)
        for id, operation, schema, description in [
            (READ, 'read', ReadBike.model_json_schema(), 'Read a declared UCI Bike Sharing year and aggregation profile.'),
            (VERIFY, 'verify', VerifyArguments.model_json_schema(), 'Verify UCI source values, metadata, version and hash against the frozen snapshot.'),
        ]:
            if not CAPABILITIES.get(id):
                CAPABILITIES.register(PlatformCapability(id, description, domain='genui', argument_schema=schema,
                    executor_id=EXECUTOR, operation=operation, side_effect='READ_ONLY', discovery_enabled=False,
                    authoritative_for=['genui.source'] if id == READ else ['genui.source_verified']))


def requirements(prompt, inherited, previous=()):
    """Rules compile declared scope; no scenario IDs/labels or model prose used."""
    text = prompt.lower()
    # A short answer to our missing-year question retains the original request.
    pending = previous[-1].get('acre', {}).get('requirements', {}) if previous else {}
    if pending.get('missing') in {'year', 'unsupported_year'} and re.fullmatch(r'\s*(?:in |jaar )?20\d{2}[.!]?\s*', text):
        text = re.sub(r'\b20\d{2}\b', '', pending['request'].lower()) + ' ' + text
    denied = bool(re.search(r'\b(omzet|revenue|winst|kosten|bevolking|profit|sales)\b', text))
    domain = bool(re.search(r'fiets|bike|casual|registered|temperatuur|temperature', text))
    profile = requested_profile(text)
    named_profiles = {requested_profile(part) for part in re.split(r'\ben\b|\band\b|[,;]', text)} - {None}
    view = bool(re.search(r'grafiek|chart|graph|tabel|table|dashboard|kerncijfers|kpi|samenvatt|summary|maandcijfers|totalen|exacte waarden', text))
    acknowledgement = bool(re.fullmatch(r'\s*(?:bedankt|dank je|thanks|thank you)[,.! ]*(?:dat was alles[.! ]*)?', text))
    knowledge = bool(re.match(r'\s*(?:wat is|what is|leg .*uit)\b', text)) and not view and not re.search(r'\b20\d{2}\b', text)
    scoped = (domain or profile or (view and inherited.get('available'))) and not acknowledgement and not knowledge
    result = {'request': text, 'adapter': 'bounded_uci_rules_v1', 'data_required': scoped or denied,
              'profile': profile or (inherited.get('profile', 'monthly') if inherited.get('available') else 'monthly')}
    target = re.search(r'\b(?:van|of)\s+(?:(?:mijn|my|de|the|het)\s+)?(\w+)', text)
    if view and not domain and not profile and target and target[1] not in {'dezelfde', 'die', 'dit', 'deze', 'data', 'gegevens', 'cijfers', 'waarden', 'same', 'these', 'those', 'it', 'them'}:
        return {**result, 'data_required': True, 'missing': 'source', 'question': 'Welke databron hoort bij deze nieuwe meetwaarde? De gekoppelde bron bevat alleen UCI-fietsverhuur en weergegevens.'}
    if denied:
        return {**result, 'missing': 'source', 'question': 'Welke omzetbron wil je gebruiken? De gekoppelde UCI-bron bevat alleen fietsverhuur en weergegevens.'}
    if not scoped:
        if view and not acknowledgement and not knowledge:
            return {**result, 'data_required': True, 'missing': 'source', 'question': 'Welke databron wil je gebruiken? Hier is alleen de UCI-fietsverhuurbron gekoppeld.'}
        return result
    if len(named_profiles) > 1:
        return {**result, 'missing': 'profile', 'question': 'Je vraagt meerdere bronprofielen tegelijk. Welk profiel wil je eerst bekijken?'}
    if re.search(r'\b(per (?:dag|week|kwartaal)|daily|weekly|quarterly)\b', text):
        return {**result, 'missing': 'granularity', 'question': 'Deze werkbank ondersteunt maandcijfers, seizoensgroepen en werkdagtypen. Wil je een van die weergaven?'}
    years = set(int(y) for y in re.findall(r'\b20\d{2}\b', text))
    if not years and inherited.get('available'):
        years = {inherited['year']}
    if len(years) != 1:
        return {**result, 'missing': 'year', 'question': 'Welk jaar wil je bekijken: 2011 of 2012? Kies één jaar per weergave.'}
    year = years.pop()
    if year not in (2011, 2012):
        return {**result, 'missing': 'unsupported_year', 'question': 'De gekoppelde UCI-bron bevat alleen 2011 en 2012. Welk van die jaren wil je bekijken?'}
    return {**result, 'year': year}


def acquire(prompt, inherited, previous=(), runtime=None):
    register()
    if runtime is None:
        from src.acre.developer_platform.runtime import DEVELOPER_PLATFORM
        runtime = DEVELOPER_PLATFORM
    required = requirements(prompt, inherited, previous)
    if not required['data_required']:
        return neutralize(), {'requirements': required, 'status': 'NO_DATA_REQUIRED', 'model_calls': 0}, None
    context = {'plan': [READ, VERIFY], 'argument_bindings': {VERIFY: {'source': 'genui.source'}},
               'capability_arguments': {READ: {k: required[k] for k in ('year', 'profile') if k in required}}}
    reuse = (not required.get('missing') and inherited.get('available')
             and inherited.get('year') == required['year'] and inherited.get('profile', 'monthly') == required['profile'])
    if reuse:
        context.update(plan=[VERIFY], observed_state={'genui.source': deepcopy(inherited)})
    if required.get('missing'):
        context['semantic'] = {'question': required['question'], 'candidates': []}
    run = runtime.create_run(prompt, 'MANAGED', [READ, VERIFY], context=context, semantic_policy='NO_MODEL',
        policy={'max_model_calls': 0, 'max_steps': 4, 'allow_repair': False}, origin='GENUI_LIVE_TRIAL', response_mode='RAW')
    snapshot = asdict(run)
    state = run.context.get('observed_state', {})
    source = state.get('genui.verified_source', neutralize()) if run.status == 'VERIFIED_SUCCESS' and state.get('genui.source_verified') else neutralize()
    return source, {'run_id': run.run_id, 'status': run.status, 'requirements': required, 'reused_source': reuse,
                    'model_calls': run.usage['model_calls'], 'verification_scope': 'local_snapshot_recomputation',
                    'snapshot': snapshot}, (run.question or {}).get('question')
