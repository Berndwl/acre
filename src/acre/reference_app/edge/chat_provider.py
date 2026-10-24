"""Bounded OpenAI-compatible SSE adapter for a server-configured local endpoint."""
import json
import os
from urllib.parse import urlsplit

import httpx


class ChatProviderError(RuntimeError):
    pass


class LocalChatProvider:
    def __init__(self, base_url=None, model=None, transport=None):
        self.base_url = (base_url or os.getenv('ACRE_GENUI_CHAT_URL', 'http://127.0.0.1:1237/v1')).rstrip('/')
        parsed = urlsplit(self.base_url)
        if parsed.scheme != 'http' or parsed.hostname not in {'127.0.0.1', 'localhost', '::1'} or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError('De chatlab-provider moet een lokaal HTTP-endpoint zijn.')
        self.model = model or os.getenv('ACRE_GENUI_CHAT_MODEL', 'genui-gemma-e4b')
        self.transport = transport

    def client(self):
        return httpx.AsyncClient(timeout=httpx.Timeout(90, connect=3), trust_env=False, transport=self.transport)

    async def status(self):
        try:
            async with self.client() as client:
                response = await client.get(self.base_url + '/models')
                response.raise_for_status()
                models = [item['id'] for item in response.json().get('data', [])]
            return {'available': self.model in models, 'models': models, 'model': self.model, 'endpoint': self.base_url,
                    'hidden_states': False, 'hidden_states_reason': 'De standaard chat/completions-API exposeert geen interne lagen.'}
        except (httpx.HTTPError, ValueError, KeyError):
            return {'available': False, 'models': [], 'model': self.model, 'endpoint': self.base_url,
                    'hidden_states': False, 'error': 'Lokale modelserver niet bereikbaar; start scripts/start_genui_chat.ps1.'}

    async def stream(self, messages, tools, max_tokens, *, tool_choice='auto', include_usage=False, response_format=None):
        payload = {'model': self.model, 'messages': messages, 'stream': True, 'temperature': 0,
                   'max_tokens': max_tokens, 'tools': tools, 'tool_choice': tool_choice}
        if include_usage:
            payload['stream_options'] = {'include_usage': True}
        if response_format is not None:
            payload['response_format'] = response_format
        try:
            async with self.client() as client:
                async with client.stream('POST', self.base_url + '/chat/completions', json=payload) as response:
                    if response.status_code != 200:
                        raise ChatProviderError(f'Lokale modelserver geeft HTTP {response.status_code}. Controleer model en contextlengte.')
                    total = 0
                    async for line in response.aiter_lines():
                        total += len(line)
                        if total > 1_000_000 or len(line) > 65_536:
                            raise ChatProviderError('De modelstream overschrijdt de ingestelde grens.')
                        if not line.startswith('data:'):
                            continue
                        raw = line[5:].strip()
                        if raw == '[DONE]':
                            yield {'kind': 'end'}
                            return
                        try:
                            value = json.loads(raw)
                        except ValueError as exc:
                            raise ChatProviderError('Ongeldige JSON in de modelstream.') from exc
                        if value.get('error'):
                            raise ChatProviderError('De lokale modelserver heeft de generatie afgebroken.')
                        if include_usage and value.get('usage'):
                            yield {'kind': 'usage', 'usage': value['usage']}
                        for choice in value.get('choices', []):
                            if choice.get('index', 0) != 0:
                                continue
                            delta = choice.get('delta', {})
                            if delta.get('content'):
                                yield {'kind': 'text', 'text': delta['content']}
                            # reasoning_content is deliberately not treated as user-facing output.
                            for call in delta.get('tool_calls', []):
                                yield {'kind': 'tool_delta', **call}
                            if choice.get('finish_reason'):
                                yield {'kind': 'finish', 'reason': choice['finish_reason']}
                    raise ChatProviderError('De modelstream eindigde zonder [DONE].')
        except httpx.HTTPError as exc:
            raise ChatProviderError('Verbinding met de lokale modelserver mislukt of verlopen.') from exc
