"""Real chat streaming with separately projected UI and recorded source events."""
import asyncio
from datetime import datetime, timezone
import json
import time
from uuid import uuid4

from .chat_policy import InteractionPolicy, TOOLS, execute_tool
from .chat_provider import LocalChatProvider, ChatProviderError
from .chat_store import ChatStore


SYSTEM = '''Je bent de Nederlandse ACRE-assistent. Antwoord beknopt en gebruik gewone tekst voor uitleg en kennisvragen.
Gebruik get_bike_rentals voor echte fietsverhuur per maand in 2011 of 2012, als de gebruiker deze gegevens wil zien.
Gebruik request_data voor één gerichte vraag als noodzakelijke gegevens ontbreken. Vraag geen gegevens die al in het gesprek staan.
Verzin nooit cijfers, omzet of toolresultaten. Een grafiek of tabel krijgt zijn waarden uitsluitend van de tool.
Bespreek geen interne reasoning. Geef na een toolresultaat een korte toelichting. Je voert geen externe wijzigingen uit.'''


class ChatService:
    def __init__(self, store=None, provider=None, manager=None, runtime=None, decisions=None):
        self.store = store or ChatStore()
        self.provider = provider or LocalChatProvider()
        self.manager = manager
        if runtime is None:
            from src.acre.developer_platform.runtime import DEVELOPER_PLATFORM
            runtime = DEVELOPER_PLATFORM
        self.runtime, self.decisions = runtime, decisions
        self.cancelled = set()

    def checkpoint(self, doc):
        run = self.runtime.restore_workflow(doc['_run'], publish=False)
        run.usage['model_calls'] = doc.get('model_calls', 0)
        run.context['chat_measurements'] = {key: doc.get(key) for key in ('elapsed_ms', 'first_model_event_at_ms', 'first_text_at_ms')}
        run.context['chat_measurements']['first_ui_at_ms'] = doc.get('diagnostics', {}).get('first_ui_at_ms')
        question = {'kind': 'genui_chat', 'text': doc['ui']['question']} if doc['status'] == 'waiting_for_user' else None
        self.runtime.workflow_checkpoint(run, revision=doc['revision'], question=question,
            result={'turn_id': doc['id'], 'ui_mode': doc.get('ui', {}).get('mode') if doc.get('ui') else 'text',
                    'scope': 'chat_presentation_not_source_truth', 'status': doc['status']},
            finalized=doc['status'] in {'completed', 'answered'}, cancelled=doc['status'] == 'cancelled')
        if doc['status'] == 'error':
            run.status = 'VERIFIED_FAILURE'
        doc['_run'] = self.runtime.workflow_snapshot(run)
        doc['run_id'] = run.run_id

    def publish(self, doc):
        run = self.runtime.restore_workflow(doc['_run'])
        self.runtime.register_workflow_owner(run.run_id, lambda: self.cancel(doc['id']))

    def restore(self):
        for doc in self.store.snapshots():
            if doc['status'] == 'running':
                doc.update(status='cancelled', revision=doc['revision'] + 1, error='De server is herstart tijdens deze generatie. Start een nieuwe beurt.')
                self.checkpoint(doc)
                self.store.put(doc)
            self.publish(doc)

    def cancel(self, id):
        with self.store.lock:
            doc = self.store.get(id)
            if doc['status'] not in {'running', 'waiting_for_user'}:
                return public_turn(doc)
            self.cancelled.add(str(id))
            doc.update(status='cancelled', revision=doc['revision'] + 1)
            self.checkpoint(doc)
            self.store.put(doc)
            self.publish(doc)
        return public_turn(doc)

    def answer(self, id, command):
        result = self.store.answer(id, command, self.checkpoint)
        self.publish(result['turn'])
        result['turn'] = public_turn(result['turn'])
        return result

    async def stream(self, request):
        started = time.perf_counter()
        id = str(uuid4())
        history = [m.model_dump() for m in request.history]
        policy = InteractionPolicy(request.prompt, history, hook=request.hook, routing=request.routing, manager=self.manager, decisions=self.decisions)
        run = self.runtime.start_workflow(request.prompt, ['initialize_interaction'], workflow_id=id, origin='GENUI_CHAT')
        self.runtime.workflow_step(run, 'initialize_interaction', lambda: None)
        run.policy['max_model_calls'] = 2
        doc = {'id': id, 'revision': 0, 'created_at': datetime.now(timezone.utc).isoformat(), 'prompt': request.prompt, 'history': history,
               'model': self.provider.model, 'hook': request.hook, 'routing': request.routing, 'status': 'running', 'text': '',
               'ui': None, 'events': [], 'model_calls': 0, '_run': self.runtime.workflow_snapshot(run), 'run_id': run.run_id}
        self.store.put(doc)
        self.runtime.register_workflow_owner(run.run_id, lambda: self.cancel(id))

        def event(kind, **data):
            value = {'type': kind, 'at_ms': round((time.perf_counter() - started) * 1000, 2), **data}
            doc['events'].append(value)
            return value

        ui_emitted = False
        async def project(value):
            nonlocal ui_emitted
            update = await asyncio.to_thread(policy.consume, value)
            if update:
                update['trigger_at_ms'] = update['at_ms']
                update['at_ms'] = round((time.perf_counter() - started) * 1000, 2)
                if not ui_emitted:
                    policy.first_ui_at_ms = update['at_ms']
                    ui_emitted = True
            return update

        try:
            yield {'type': 'start', 'id': id, 'run_id': run.run_id, 'protocol': 'acre.chat/1', 'model': self.provider.model}
            update = await project(event('input', text=request.prompt))
            yield {'type': 'policy', 'diagnostics': policy.diagnostics()}
            if update:
                yield update
            messages = [{'role': 'system', 'content': SYSTEM}, *history, {'role': 'user', 'content': request.prompt}]
            output_blocks = 0
            for round_index in range(2):
                calls, round_text, pending_block, finish = {}, '', '', None
                doc['model_calls'] += 1
                async for delta in self.provider.stream(messages, TOOLS, request.max_tokens):
                    if id in self.cancelled:
                        raise asyncio.CancelledError()
                    if delta['kind'] in {'text', 'tool_delta'} and 'first_model_event_at_ms' not in doc:
                        doc['first_model_event_at_ms'] = round((time.perf_counter() - started) * 1000, 2)
                    if delta['kind'] == 'text':
                        if 'first_text_at_ms' not in doc:
                            doc['first_text_at_ms'] = round((time.perf_counter() - started) * 1000, 2)
                        text = delta['text']
                        if len(doc['text']) + len(text) > 12000:
                            raise ChatProviderError('Antwoord overschrijdt de ingestelde tekstgrens.')
                        round_text += text
                        doc['text'] += text
                        pending_block += text
                        yield event('text.delta', text=text)
                        if output_blocks < 3 and (reached_boundary(pending_block) or len(pending_block) >= 1000):
                            update = await project(event('text.block', text=pending_block))
                            pending_block = ''
                            output_blocks += 1
                            if update:
                                yield update
                    elif delta['kind'] == 'tool_delta':
                        index = delta.get('index', 0)
                        if index not in range(4):
                            raise ChatProviderError('Te veel toolaanroepen.')
                        call = calls.setdefault(index, {'id': '', 'type': 'function', 'function': {'name': '', 'arguments': ''}})
                        call['id'] += delta.get('id', '')
                        function = delta.get('function', {})
                        call['function']['name'] += function.get('name', '')
                        call['function']['arguments'] += function.get('arguments', '')
                        if len(call['function']['arguments']) > 8192:
                            raise ChatProviderError('Toolargumenten zijn te groot.')
                    elif delta['kind'] == 'finish':
                        finish = delta['reason']
                if finish not in {'stop', 'tool_calls'}:
                    raise ChatProviderError('Het antwoord of de toolaanroep is afgekapt; er wordt geen onvolledige actie uitgevoerd.')
                if pending_block and output_blocks < 4:
                    update = await project(event('text.block', text=pending_block))
                    output_blocks += 1
                    if update:
                        yield update
                if not calls:
                    break
                if finish != 'tool_calls' or round_index != 0:
                    raise ChatProviderError('Onverwachte of te lange toolcyclus.')
                ordered = [calls[key] for key in sorted(calls)]
                if len(ordered) > 1:
                    raise ChatProviderError('Deze proef ondersteunt één tool per beurt.')
                messages.append({'role': 'assistant', 'content': round_text or None, 'tool_calls': ordered})
                for call in ordered:
                    if not call['id']:
                        raise ChatProviderError('Tool-ID ontbreekt.')
                    name = call['function']['name']
                    try:
                        arguments = json.loads(call['function']['arguments'])
                        result = await asyncio.to_thread(execute_tool, name, arguments)
                    except (ValueError, TypeError) as exc:
                        raise ChatProviderError('De toolnaam of argumenten zijn niet geldig; niets uitgevoerd.') from exc
                    yield event('tool.call', name=name, arguments=arguments, call_id=call['id'])
                    source = event('tool.result', result=result, call_id=call['id'])
                    yield source
                    update = await project(source)
                    if update:
                        yield update
                    messages.append({'role': 'tool', 'tool_call_id': call['id'], 'content': json.dumps(result, ensure_ascii=False)})
                    if name == 'request_data':
                        question = result['question']
                        separator = '\n' if doc['text'] else ''
                        doc['text'] += separator + question
                        yield event('text.delta', text=separator + question, origin='model_tool_question')
                        update = await project(event('text.block', text=question, origin='model_tool_question'))
                        if update:
                            yield update
                        # The question is the next turn; no extra LLM call is needed to repeat it.
                        break
                if ordered[0]['function']['name'] == 'request_data':
                    break
            final = event('model.end', text=doc['text'])
            update = await project(final)
            if update:
                yield update
            doc.update(ui=policy.ui, diagnostics=policy.diagnostics(), status='waiting_for_user' if policy.ui and policy.ui['kind'] == 'clarify' else 'completed')
        except asyncio.CancelledError:
            doc['status'] = 'cancelled'
            raise
        except Exception as exc:
            doc.update(status='error', error=str(exc) if isinstance(exc, ChatProviderError) else f'Chatpipeline mislukt ({type(exc).__name__}).')
            yield {'type': 'error', 'message': doc['error']}
        finally:
            if doc['status'] == 'running':
                doc['status'] = 'cancelled'
            doc.update(ui=policy.ui, diagnostics=policy.diagnostics(), elapsed_ms=round((time.perf_counter() - started) * 1000, 2))
            with self.store.lock:
                stored = self.store.get(id)
                if stored['status'] == 'cancelled':
                    doc.update(status='cancelled', revision=stored['revision'], _run=stored['_run'])
                else:
                    self.checkpoint(doc)
                self.store.put(doc)
                self.publish(doc)
            self.cancelled.discard(id)
        yield {'type': 'done', 'turn': public_turn(doc)}


def reached_boundary(text):
    return len(text.strip()) >= 60 and text.rstrip().endswith(('.', '?', '!', '\n'))


def public_turn(doc):
    return {key: value for key, value in doc.items() if not key.startswith('_')}
