"""Real end-to-end E4B trials: explicit view, bounded observer, selective fallback."""
import asyncio
from copy import deepcopy
import hashlib
import json
import time

from .chat_provider import LocalChatProvider, ChatProviderError
from .chat_service import reached_boundary
from .live_observer import AskData, ReadBike, ReadBikeWithView, PresentData, observe, tools_for, usable_source, text_preference
from .live_trial_store import LiveTrialStore
from .ui_experiments import InvalidPresentation
from .live_presentations import intent, mode_of, project, select_llm
from .live_sources import read_source


SYSTEM = '''Je bent een beknopte Nederlandse data-assistent met echte UCI-data in 2011 of 2012.
Bronprofielen: monthly=maandverhuur; users=casual en registered per maand; seasons=verhuur per seizoencode; temperature=gemiddelde genormaliseerde temperatuur per maand (geen graden Celsius); workdays=gemiddelde verhuur per werkdagtype.
Kies het juiste profile bij get_bike_rentals. Een ander profiel of jaar vereist opnieuw ophalen. Vraag om het jaar als dat ontbreekt. Een direct dataverzoek is al toestemming voor de read-only datatool; vraag geen extra bevestiging.
Je werkt in een app met een aparte renderer die interactieve grafieken en tabellen kan tonen. Zeg niet dat grafieken onmogelijk zijn: haal de onderliggende brondata op als de gebruiker die wil zien. De app verzorgt de weergave, ook zonder presentatieparameter in de datatool.
Gebruik get_bike_rentals als deze cijfers nodig zijn en nog niet voor het gevraagde jaar en profiel beschikbaar zijn. Hergebruik aanwezige brondata alleen bij hetzelfde jaar en profiel.
Vraag met request_data om de ontbrekende bron of het jaar als het verzoek niet uitvoerbaar is. Verzin geen cijfers of bronnen. Gebruik geen fietsverhuur voor omzet of andere meetgegevens.
Beantwoord kennisvragen, bedankjes en verzoeken om alleen tekst gewoon in tekst. Geef na een dataresultaat een korte uitleg, geen Markdown-tabel of volledige cijferlijst. Roep maximaal één tool per modelronde aan. Geen code, interne reasoning of externe wijzigingen.'''
EXPLICIT = '''Kies zelf of een interface nuttig is. view: text, chart (staaf), line (lijn), table, both (grafiek+tabel), metrics (kerncijfers), summary (samenvattingskaart), dashboard (kerncijfers+grafiek+tabel).
Geef view op bij get_bike_rentals. Voor een nieuwe weergave van aanwezige brondata moet je present_data aanroepen. Alleen zeggen dat je iets toont maakt geen interface. Gebruik line voor meerdere temporele reeksen, chart voor één meetwaarde of categorieën. Geen presentatietool bij bedankjes, kennisvragen of alleen tekst.'''

NATIVE_SYSTEM = '''Je bent een beknopte Nederlandse assistent zonder tools. De app verzorgt interfaces en databronnen apart. Beantwoord algemene kennisvragen direct in maximaal twee korte zinnen. Je hebt in deze beurt geen databron; verzin geen cijfers of beschikbaarheid. Als gegevens nodig zijn, leg kort uit welke bron ontbreekt. Geen code of Markdown-tabel.'''


def history_for(turns):
    messages = []
    for turn in turns:
        if turn['status'] == 'ok':
            messages.extend([{'role': 'user', 'content': turn['prompt']}, {'role': 'assistant', 'content': turn['text'][:1800] or 'Antwoord afgerond.'}])
    # Actual neutral source context is supplied separately by the server.
    messages = messages[-6:]
    while sum(len(m['content']) for m in messages) > 3600:
        messages.pop(0)
    return messages


class LiveTrialService:
    def __init__(self, store=None, provider=None, manager=None, decisions=None, runtime=None):
        self.store = store or LiveTrialStore()
        self.provider = provider or LocalChatProvider()
        self.manager, self.decisions = manager, decisions
        self.runtime = runtime

    async def stream(self, doc, repeated=False):
        try:
            yield {'type': 'start', 'trial': doc, 'repeated_action': repeated}
            if repeated:
                yield {'type': 'done', 'trial': doc}
                return
            for route in doc['order']:
                result = next(r for r in doc['results'] if r['variant'] == route)
                iterator = self.turn(doc, result)
                try:
                    async for event in iterator:
                        yield event
                finally:
                    await iterator.aclose()
            doc['status'] = 'completed'
        finally:
            if not repeated:
                if doc['status'] == 'running':
                    doc['status'] = 'cancelled'
                    for result in doc['results']:
                        turn = result['turns'][-1]
                        if turn['status'] in {'pending', 'running'}:
                            turn['status'] = 'cancelled'
                            result['status'] = 'cancelled'
                self.store.finish(doc)
        if not repeated:
            yield {'type': 'done', 'trial': doc}

    async def turn(self, doc, result):
        if result['variant'] == 'acre':
            async for update in self.native_turn(doc, result):
                yield update
            return
        started = time.perf_counter()
        route, turn = result['variant'], result['turns'][-1]
        previous = result['turns'][:-1]
        inherited = next((t['source'] for t in reversed(previous) if t['status'] == 'ok' and t.get('source', {}).get('available')), None)
        source = usable_source(turn['prompt'], inherited)
        history = history_for(previous)
        turn.update(status='running', model=self.provider.model, history=history, initial_source_id=source['source_id'],
                    source=source, first_ui_at_ms=None, first_text_at_ms=None, first_model_event_at_ms=None,
                    observer_compute_ms=0.0, source_compute_ms=0.0, validation_compute_ms=0.0, ui_mode='text', trigger=None,
                    text_provenance='MODEL_OUTPUT_NOT_FACT_VERIFIED')
        signature = 'null'
        last_observation = None
        output_blocks = 0
        question = None

        def event(kind, **data):
            value = {'type': kind, 'variant': route, 'turn_index': turn['index'], 'at_ms': round((time.perf_counter() - started) * 1000, 2), **data}
            turn['events'].append(value)
            return value

        def emit_presentation(proposal, trigger, details):
            nonlocal signature
            tick = time.perf_counter()
            # An explicit request for text is a shared product constraint.
            if text_preference(turn['prompt']):
                proposal = intent('text')
                details = {**details, 'text_preference_guard': True}
            try:
                ui, validation = project(proposal, source, turn['prompt'], details, self.decisions)
            except ValueError as exc:
                turn.setdefault('rejections', []).append({'trigger': trigger, 'reason': str(exc), 'proposal': proposal.model_dump()})
                return event('ui.rejected', reason=str(exc))
            finally:
                turn['validation_compute_ms'] += (time.perf_counter() - tick) * 1000
            turn['validation'] = validation
            value = json.dumps(ui, sort_keys=True)
            turn['ui_mode'] = mode_of(proposal)
            if value == signature:
                return None
            signature = value
            turn.update(ui=ui, trigger=trigger, ui_updates=turn['ui_updates'] + 1)
            if ui and turn['first_ui_at_ms'] is None:
                turn['first_ui_at_ms'] = round((time.perf_counter() - started) * 1000, 2)
            return event('ui.upsert', ui=ui, ui_mode=turn['ui_mode'], trigger=trigger, source=source)

        async def observer(trigger):
            nonlocal last_observation
            if route == 'explicit':
                return None
            tick = time.perf_counter()
            try:
                proposal, details = await asyncio.to_thread(observe, turn['prompt'], history, source, turn['text'], question,
                    backend=doc['observer_backend'], manager=self.manager)
            finally:
                turn['observer_compute_ms'] += (time.perf_counter() - tick) * 1000
            last_observation = proposal
            turn['checks'].append({'trigger': trigger, 'at_ms': round((time.perf_counter() - started) * 1000, 2),
                'source_id': source['source_id'], 'output_chars': len(turn['text']), 'proposal': proposal.model_dump() if proposal else None, **details})
            # Once a valid UI exists, ambiguous later prose alone does not flicker it away.
            return emit_presentation(proposal, trigger, details) if proposal else None

        try:
            yield event('route.start', source=source)
            update = await observer('input')
            if update:
                yield update
            known = {'available': source['available'], 'rows': source['rows'], 'columns': source['columns'],
                     'dataset': source.get('title', 'UCI fietsverhuur') if source['available'] else None,
                     'profile': source.get('profile'), 'year': source.get('year'),
                     'unit': source['binding']['unit'] if source['available'] else None}
            system = SYSTEM + ('\n' + EXPLICIT if route == 'explicit' else '') + '\nServerbron voor deze beurt:\n' + json.dumps(known, ensure_ascii=False)
            messages = [{'role': 'system', 'content': system}, *history, {'role': 'user', 'content': turn['prompt']}]
            tools = tools_for(route)
            turn['protocol_fingerprint'] = hashlib.sha256(json.dumps({'system': SYSTEM, 'explicit': EXPLICIT if route == 'explicit' else None, 'tools': tools}, sort_keys=True).encode()).hexdigest()
            for round_index in range(2):
                calls, round_text, pending, finish = {}, '', '', None
                turn['model_calls'] += 1
                yield event('model.start', model_calls=turn['model_calls'], extra_model_calls=turn['extra_model_calls'])
                async for delta in self.provider.stream(messages, tools, doc['request']['max_tokens'], include_usage=True):
                    if delta['kind'] in {'text', 'tool_delta'} and turn['first_model_event_at_ms'] is None:
                        turn['first_model_event_at_ms'] = round((time.perf_counter() - started) * 1000, 2)
                    if delta['kind'] == 'usage':
                        turn['usage'].append({'purpose': 'chat', 'round': round_index, **delta['usage']})
                    elif delta['kind'] == 'text':
                        if turn['first_text_at_ms'] is None:
                            turn['first_text_at_ms'] = round((time.perf_counter() - started) * 1000, 2)
                        text = delta['text']
                        if len(turn['text']) + len(text) > 12000:
                            raise ChatProviderError('Antwoord overschrijdt de tekstgrens.')
                        turn['text'] += text
                        round_text += text
                        pending += text
                        yield event('text.delta', text=text)
                        # Evaluate only complete fragments; never parse partial JSON or tokens as tools.
                        if output_blocks < 3 and reached_boundary(pending):
                            yield event('text.block', text=pending)
                            pending = ''
                            output_blocks += 1
                            update = await observer('text.block')
                            if update:
                                yield update
                    elif delta['kind'] == 'tool_delta':
                        index = delta.get('index', 0)
                        if index != 0:
                            raise ChatProviderError('Deze proef staat één tool per modelronde toe.')
                        call = calls.setdefault(index, {'id': '', 'type': 'function', 'function': {'name': '', 'arguments': ''}})
                        call['id'] += delta.get('id', '')
                        call['function']['name'] += delta.get('function', {}).get('name', '')
                        call['function']['arguments'] += delta.get('function', {}).get('arguments', '')
                        if len(call['function']['arguments']) > 8192:
                            raise ChatProviderError('Toolargumenten zijn te groot.')
                    elif delta['kind'] == 'finish':
                        finish = delta['reason']
                if finish not in {'stop', 'tool_calls'}:
                    raise ChatProviderError('Afgekapt modelantwoord; geen gedeeltelijke tool uitgevoerd.')
                if pending:
                    yield event('text.block', text=pending)
                    update = await observer('text.block.final')
                    if update:
                        yield update
                if not calls:
                    if finish == 'tool_calls':
                        raise ChatProviderError('Toolfinish zonder complete toolcall.')
                    break
                if round_index != 0 or finish != 'tool_calls':
                    raise ChatProviderError('Onverwachte extra toolcyclus.')
                call = calls[0]
                if not call['id']:
                    raise ChatProviderError('Tool-ID ontbreekt.')
                name = call['function']['name']
                try:
                    arguments = json.loads(call['function']['arguments'])
                    if name == 'get_bike_rentals':
                        args = (ReadBikeWithView if route == 'explicit' else ReadBike).model_validate(arguments)
                        tick = time.perf_counter()
                        source = await asyncio.to_thread(read_source, args.year, args.profile)
                        turn['source_compute_ms'] += (time.perf_counter() - tick) * 1000
                        source = usable_source(turn['prompt'], source)
                        turn['source'] = source
                        tool_result = source
                        proposal = intent(args.view, source) if route == 'explicit' else None
                    elif name == 'present_data' and route == 'explicit':
                        args = PresentData.model_validate(arguments)
                        proposal = intent(args.view, source)
                        tool_result = {'source_available': source['available'], 'source_id': source['source_id']}
                    elif name == 'request_data':
                        args = AskData.model_validate(arguments)
                        if not args.question.strip():
                            raise ValueError('Lege vraag.')
                        question = args.question
                        tool_result = {'question': question, 'provenance': 'MODEL_PROPOSAL_NOT_SOURCE_DATA'}
                        proposal = intent('clarify') if route == 'explicit' else None
                        if proposal:
                            proposal.question = question
                    else:
                        raise ValueError('Niet-geregistreerde tool.')
                except (ValueError, TypeError) as exc:
                    raise ChatProviderError('Ongeldige tool of argumenten; geen ongevalideerde actie uitgevoerd.') from exc
                yield event('tool.call', name=name, arguments=arguments)
                yield event('tool.result', name=name, result=tool_result)
                if proposal:
                    update = emit_presentation(proposal, 'explicit.tool', {'backend': 'e4b_toolcalling'})
                else:
                    update = await observer('tool.result')
                if update:
                    yield update
                messages.extend([{'role': 'assistant', 'content': round_text or None, 'tool_calls': [call]},
                                 {'role': 'tool', 'tool_call_id': call['id'], 'content': json.dumps(tool_result, ensure_ascii=False)}])
                if question:
                    separator = '\n' if turn['text'] else ''
                    turn['text'] += separator + question
                    if turn['first_text_at_ms'] is None:
                        turn['first_text_at_ms'] = round((time.perf_counter() - started) * 1000, 2)
                    yield event('text.delta', text=separator + question, origin='model_question')
                    break
            yield event('model.end', text=turn['text'])
            update = await observer('model.end')
            if update:
                yield update
            if route == 'adaptive' and last_observation is None and turn['ui'] is None:
                turn['extra_model_calls'] += 1
                turn['model_calls'] += 1
                yield event('fallback.start', reason='observer_abstained_not_a_probability', model_calls=turn['model_calls'], extra_model_calls=turn['extra_model_calls'])
                bundle = {'prompt': turn['prompt'], 'history': [*history, {'role': 'assistant', 'content': turn['text'][-1200:]}], 'neutral': source}
                try:
                    proposal, details = await select_llm(bundle, self.provider)
                    turn['fallback'] = details
                    if details.get('token_usage'):
                        turn['usage'].append({'purpose': 'presentation_fallback', **details['token_usage']})
                    update = emit_presentation(proposal, 'fallback.after_model.end', details)
                    if update:
                        yield update
                except InvalidPresentation as exc:
                    turn['fallback'] = exc.details
                    if exc.details.get('token_usage'):
                        turn['usage'].append({'purpose': 'presentation_fallback', **exc.details['token_usage']})
                    raise
            turn['status'] = 'ok'
        except asyncio.CancelledError:
            turn['status'] = 'cancelled'
            raise
        except Exception as exc:
            turn.update(status='error', error=str(exc) if isinstance(exc, (ChatProviderError, ValueError)) else f'Live route mislukt ({type(exc).__name__}).')
            yield event('route.error', message=turn['error'])
        finally:
            if turn['status'] == 'running':
                turn['status'] = 'cancelled'
            turn['elapsed_ms'] = round((time.perf_counter() - started) * 1000, 2)
            for key in ('observer_compute_ms', 'source_compute_ms', 'validation_compute_ms'):
                turn[key] = round(turn[key], 2)
            turn['observer_abstained'] = route != 'explicit' and last_observation is None
            turn['token_usage_available'] = len(turn['usage']) == turn['model_calls']
            turn['tokens'] = {key: sum(u.get(key, 0) for u in turn['usage']) for key in ('prompt_tokens', 'completion_tokens')}
            result['status'] = turn['status']
            result['ui'] = deepcopy(turn['ui'])
        yield event('turn.done', turn=deepcopy(turn))

    async def native_turn(self, doc, result):
        """Native managed data execution; chat has no tool/execution authority."""
        from .live_acre import acquire
        from .ui_experiments import neutralize
        started = time.perf_counter()
        turn, previous = result['turns'][-1], result['turns'][:-1]
        inherited = next((t['source'] for t in reversed(previous) if t.get('acre', {}).get('status') == 'VERIFIED_SUCCESS' and t.get('source', {}).get('available')), neutralize())
        # Keep source context through plain-text turns, but validate it on reuse.
        turn.update(status='running', model=self.provider.model, history=history_for(previous),
                    initial_source_id=inherited['source_id'], source=neutralize(), ui_mode='text',
                    first_ui_at_ms=None, first_text_at_ms=None, first_model_event_at_ms=None,
                    source_compute_ms=0.0, validation_compute_ms=0.0, observer_compute_ms=0.0,
                    observer_abstained=False, text_provenance='MODEL_OUTPUT_NOT_FACT_VERIFIED')

        def event(kind, **data):
            value = {'type': kind, 'variant': 'acre', 'turn_index': turn['index'],
                     'at_ms': round((time.perf_counter() - started) * 1000, 2), **data}
            turn['events'].append(value)
            return value

        try:
            yield event('route.start', source=turn['source'])
            yield event('acre.start')
            tick = time.perf_counter()
            source, control, question = await asyncio.to_thread(acquire, turn['prompt'], inherited, previous, self.runtime)
            turn['source_compute_ms'] = (time.perf_counter() - tick) * 1000
            turn.update(source=source, acre=control, data_status=control['status'])
            yield event('acre.completed', run_id=control.get('run_id'), status=control['status'],
                        reused_source=control.get('reused_source', False))
            if control['status'] not in {'VERIFIED_SUCCESS', 'WAITING_FOR_USER', 'NO_DATA_REQUIRED'}:
                raise ValueError('ACRE kon de bron niet controleren; er wordt geen data-interface getoond.')
            tick = time.perf_counter()
            proposal, details = await asyncio.to_thread(observe, control['requirements']['request'], turn['history'], source,
                question=question, backend=doc['observer_backend'], manager=self.manager)
            # This route needs a usable default for open data requests. Ranking
            # abstention is recorded; no extra LLM selector is introduced.
            if proposal is None and source['available']:
                proposal = intent('table', source)
                details = {**details, 'presentation_default': 'table_on_verified_source'}
            turn['observer_compute_ms'] = (time.perf_counter() - tick) * 1000
            turn['checks'].append({'trigger': 'acre.result', 'proposal': proposal.model_dump() if proposal else None, **details})
            if proposal:
                tick = time.perf_counter()
                try:
                    ui, validation = project(proposal, source, turn['prompt'], details, self.decisions)
                except ValueError as exc:
                    # Reject incompatible chart requests; ask rather than silently
                    # substituting a chart with different semantics.
                    turn.setdefault('rejections', []).append({'trigger': 'acre.result', 'reason': str(exc)})
                    yield event('ui.rejected', reason=str(exc))
                    proposal = intent('clarify')
                    proposal.question = 'Deze grafiek past niet bij de bronvorm. Wil je een tabel of een passende staaf- of lijngrafiek?'
                    ui, validation = project(proposal, source, turn['prompt'], details, self.decisions)
                    question = proposal.question
                turn['validation_compute_ms'] = (time.perf_counter() - tick) * 1000
                turn.update(ui=ui, validation=validation, ui_mode=mode_of(proposal), trigger='acre.result', ui_updates=1)
                if ui:
                    turn['first_ui_at_ms'] = round((time.perf_counter() - started) * 1000, 2)
                yield event('ui.upsert', ui=ui, ui_mode=turn['ui_mode'], source=source, trigger='acre.result')
            if question:
                turn.update(text=question, text_provenance='ACRE_REQUIREMENT_QUESTION', first_text_at_ms=round((time.perf_counter() - started) * 1000, 2))
                yield event('text.delta', text=question, origin='acre.question')
            else:
                from . import live_narrative
                bound = source['available']
                system = live_narrative.SYSTEM if bound else NATIVE_SYSTEM
                messages = [{'role': 'system', 'content': system}, *([] if bound else turn['history']), {'role': 'user', 'content': turn['prompt']}]
                turn['model_calls'] = 1
                yield event('model.start', model_calls=1, extra_model_calls=0)
                finish = None
                generated = ''
                kwargs = {'response_format': live_narrative.FORMAT} if bound else {}
                async for delta in self.provider.stream(messages, [], min(96, doc['request']['max_tokens']) if bound else doc['request']['max_tokens'], include_usage=True, tool_choice='none', **kwargs):
                    if delta['kind'] == 'usage':
                        turn['usage'].append({'purpose': 'chat', 'round': 0, **delta['usage']})
                    elif delta['kind'] == 'text':
                        generated += delta['text']
                        if len(generated) > 12000:
                            raise ChatProviderError('Antwoord overschrijdt de tekstgrens.')
                        if turn['first_model_event_at_ms'] is None:
                            turn['first_model_event_at_ms'] = round((time.perf_counter() - started) * 1000, 2)
                        if bound:
                            continue  # A partial selector is never chat text or source evidence.
                        if turn['first_text_at_ms'] is None:
                            turn['first_text_at_ms'] = round((time.perf_counter() - started) * 1000, 2)
                        turn['text'] += delta['text']
                        yield event('text.delta', text=delta['text'])
                    elif delta['kind'] == 'tool_delta':
                        raise ChatProviderError('Chat heeft geen uitvoeringsbevoegdheid in de ACRE-route.')
                    elif delta['kind'] == 'finish':
                        finish = delta['reason']
                if finish != 'stop':
                    turn['model_output'] = generated
                    raise ChatProviderError('Afgekapt modelantwoord in de ACRE-route.')
                if bound:
                    try:
                        choice = live_narrative.NarrativeChoice.model_validate(json.loads(generated))
                        selection = {'style': choice.style, 'accepted': True}
                    except (ValueError, TypeError):
                        choice = live_narrative.NarrativeChoice(style='overview')
                        selection = {'style': 'overview', 'accepted': False, 'reason': 'invalid_model_selection'}
                    turn.update(model_output=generated, narrative_selection=selection,
                                text=live_narrative.render(choice.style, source, self.decisions), text_provenance='SOURCE_BOUND_NARRATIVE',
                                first_text_at_ms=round((time.perf_counter() - started) * 1000, 2))
                    yield event('text.delta', text=turn['text'], origin='source_bound_narrative')
                yield event('model.end', text=turn['text'])
            turn['status'] = 'ok'
        except asyncio.CancelledError:
            turn['status'] = 'cancelled'
            raise
        except Exception as exc:
            turn.update(status='error', error=str(exc) if isinstance(exc, (ValueError, ChatProviderError)) else f'ACRE-route mislukt ({type(exc).__name__}).')
            yield event('route.error', message=turn['error'])
        finally:
            if turn['status'] == 'running':
                turn['status'] = 'cancelled'
            turn['elapsed_ms'] = round((time.perf_counter() - started) * 1000, 2)
            turn['token_usage_available'] = len(turn['usage']) == turn['model_calls']
            turn['tokens'] = {key: sum(u.get(key, 0) for u in turn['usage']) for key in ('prompt_tokens', 'completion_tokens')}
            result.update(status=turn['status'], ui=deepcopy(turn['ui']))
        yield event('turn.done', turn=deepcopy(turn))
