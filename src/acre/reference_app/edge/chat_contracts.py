"""Contracts for the local streaming chat laboratory; no client-supplied tools."""
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from .contracts import Contract


Hook = Literal['input', 'output', 'tools', 'hybrid', 'final']


class ChatMessage(Contract):
    role: Literal['user', 'assistant']
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(Contract):
    prompt: str = Field(min_length=1, max_length=2000)
    history: list[ChatMessage] = Field(default_factory=list, max_length=8)
    hook: Hook = 'hybrid'
    routing: Literal['gemma', 'rules'] = 'gemma'
    max_tokens: int = Field(default=384, ge=64, le=768)

    @model_validator(mode='after')
    def bounded_context(self):
        if not self.prompt.strip() or sum(len(m.content) for m in self.history) + len(self.prompt) > 7000:
            raise ValueError('Gebruik een niet-lege vraag en maximaal 7.000 tekens gesprekscontext.')
        return self


class ReplayRequest(Contract):
    case_id: str | None = Field(default=None, max_length=80)
    turn_id: UUID | None = Field(default=None, strict=False)
    routing: Literal['gemma', 'rules'] = 'rules'

    @model_validator(mode='after')
    def one_source(self):
        if (self.case_id is None) == (self.turn_id is None):
            raise ValueError('Kies één voorbeeld of één opgeslagen beurt.')
        return self


class ChatAction(Contract):
    action_id: UUID = Field(strict=False)
    expected_revision: int = Field(ge=0)
    answer: str = Field(min_length=1, max_length=400)

    @model_validator(mode='after')
    def nonblank(self):
        if not self.answer.strip():
            raise ValueError('Vul een antwoord in.')
        return self
